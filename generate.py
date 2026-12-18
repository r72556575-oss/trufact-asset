#!/usr/bin/env python3
"""TruFact daily Short generator.

Hindi boy voice (Gemini TTS) + English captions + the "Documentary" 2D style (TechCM engine: evidence board with pinned cards, red marks,
sepia silent-film insert, synthesized sound score), ~60 s vertical video, scheduled on YouTube for 16:30 IST (4:30 PM).
Runs on GitHub Actions (see .github/workflows/daily.yml). Nothing needs to be typed by a human.
"""
import os, sys, json, math, base64, time, random, wave, subprocess, datetime, re, asyncio
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps
import photo_video as atlas            # Photo-documentary engine (owner's reference style 2026-12-08): 9:16 B&W photos, glowing keyword text, zoom, red tint

# ----------------------------------------------------------------------------- config
SR = 24000
W, H, FPS = 1080, 1920, 30
OFFLINE = os.environ.get("OFFLINE_TEST") == "1"          # local test mode: no network
OUT = os.environ.get("OUT_DIR", "out")
HIST = "history.json"
GKEY = os.environ.get("GEMINI_API_KEY", "")
TEXT_MODELS = [os.environ.get("GEMINI_TEXT_MODEL", "gemini-flash-latest"), "gemini-3-flash-preview", "gemini-flash-lite-latest", "gemini-2.5-flash"]
TTS_MODELS = [os.environ.get("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview"), "gemini-2.5-flash-preview-tts"]
IMG_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
VOICE = os.environ.get("GEMINI_VOICE", "Puck")           # boy voice
TARGET_SEC = float(os.environ.get("TARGET_SEC", "60"))
CHANNEL_ID = "UCHAPwr7m6QRmqvf7sngCPbg"; PIN_COMMENT = ""   # PIN_COMMENT is filled from script["pin_comment"] in publish()
PUBLISH_HOUR_IST, PUBLISH_MIN_IST = 8, 30           # video goes public at 08:30 IST (owner rule 2026-12-18, replaces 07:00); the workflow still builds and uploads at 03:00 IST
CHANNEL = "TruFact"
if os.environ.get("GITHUB_EVENT_NAME") == "schedule":   # PAUSED 2026-12-19: no old-style video until the 3D-Tech engine is ready (owner decision); manual runs still work
    print("Scheduled run skipped: waiting for the 3D-Tech engine.", flush=True); sys.exit(0)
# The owner's channel plan (2026-11-29): niche "Untold India & Turning Points".
NICHE = ("Untold India & Turning Points, PHOTO-BIOGRAPHY format (owner's reference video 2026-12-08, a Nelson Mandela short): the life story and turning points of ONE iconic person, "
         "told as childhood or beginning -> the injustice or problem -> the turning point -> the struggle -> the result. Choose iconic freedom fighters, leaders, reformers and scientists, India FIRST "
         "(for example Bhagat Singh, Netaji Subhas Chandra Bose, Dr B. R. Ambedkar, Mahatma Gandhi, Chandrashekhar Azad, Rani Lakshmibai, Sardar Patel, Lal Bahadur Shastri, Vikram Sarabhai, A. P. J. Abdul Kalam), "
         "and only now and then a world leader (Nelson Mandela, Martin Luther King, ...). Also fine: one defining struggle against injustice. "
         "Format: 30-35 second high-retention Shorts with a clear hook, a new image every 2-3 seconds and a strong ending loop. Consistency: ONLY this niche (no random lists of cars or gadgets).")
# OWNER NICHE 2026-12-12: everyday life in old times (how people lived, what they ate, wore, worked and did). Replaces the biography niche above.
NICHE = ("Daily life in old times: how ordinary people lived in ancient and medieval history (India first, also Rome, Egypt, Mughal era, Indus Valley, Vedic era, medieval Europe, ...). "
         "Each video answers one curious question such as: what did people do from morning to night, what did they eat, how did they tell time, wash, travel, study, work or play without modern things. "
         "Format: 30-40 second high-retention Shorts with a clear hook, a new picture every 2-3 seconds and a strong ending loop. ONLY this niche.")
NICHE_OVERRIDE = ('3D-Tech (owner order 2026-12-19): viral India engineering and machines (dams, bridges, tunnels, metro, railways, canals, ports, rockets, temple engineering) explained as a semi-realistic 3D build-up with the Build It Up script. ONE physical structure or machine per video, no people stories. 40-second Shorts.')
TREND_DAYS = (2, 5)  # owner rule 2026-12-03: weekly mix = 5 of 7 videos from the Untold India niche queue, 2 of 7 (Wed, Sat) trend/date-linked history
TREND_RULE = ("WEEKLY MIX (owner rule): TODAY IS A TREND/DATE DAY. Pick a story with a real history angle that connects to something in the news right now, or to an anniversary or special day around today's date. Stay inside India / geopolitics history and keep a big, shocking hook (impossible odds, a secret, a reversal, a surprising number). ")
QUEUE_FILE = "topics_queue.json"          # the first topics, in order; when they are used up Gemini picks new ones in the same niche
FONT_CANDS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
FONT_PATH = next((p for p in FONT_CANDS if os.path.exists(p)), None)
INK = (22, 16, 15)

def log(*a): print(*a, flush=True)
def font(n): return ImageFont.truetype(FONT_PATH, int(n)) if FONT_PATH else ImageFont.load_default()
def ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

# ----------------------------------------------------------------------------- Gemini REST helpers
def gemini(model, body, tries=5):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    wait = 15
    for k in range(tries):
        try:
            r = requests.post(url, headers={"x-goog-api-key": GKEY, "Content-Type": "application/json"}, json=body, timeout=120)
        except requests.RequestException as e:
            log(f"  [{model}] network error: {e}"); r = None
        if r is not None and r.status_code == 200:
            return r.json()
        if r is not None:
            log(f"  [{model}] HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code in (400, 401, 403, 404): break          # not retryable
            if r.status_code == 429 and 'PerDay' in r.text: break    # daily quota is gone: retrying is pointless
        time.sleep(wait); wait = min(wait * 2, 120)
    raise RuntimeError(f"Gemini call failed: {model}")

def gemini_text(body):
    """try several text models in turn (503 'high demand' on one model is common)"""
    last = None
    for m in TEXT_MODELS:
        try: return gemini(m, body, tries=3)
        except Exception as e: last = e; log(f"  text model {m} unavailable, trying next")
    raise RuntimeError(f"all text models failed: {last}")

def parts_of(resp):
    try: return resp["candidates"][0]["content"]["parts"]
    except Exception: return []

def text_of(resp): return "".join(p.get("text", "") for p in parts_of(resp))

def inline_of(resp):
    for p in parts_of(resp):
        d = p.get("inlineData") or p.get("inline_data")
        if d and d.get("data"): return base64.b64decode(d["data"]), (d.get("mimeType") or d.get("mime_type") or "")
    return None, ""


# ----------------------------------------------------------------------------- 0. channel analysis (through the owner's Zapier/YouTube connection)
def _first_json(txt):
    i = txt.find("{")
    if i < 0: return None
    try: return json.JSONDecoder().raw_decode(txt[i:])[0]
    except Exception: return None

async def _yt_get(c, url, qs):
    r = await c.call_tool("execute_zapier_read_action", {"action": "_zap_raw_request", "selected_api": "YouTubeV4CLIAPI",
        "params": {"fail_on_errors": "true", "method": "GET", "querystring": qs, "url": url}})
    for x in r.content:
        o = _first_json(getattr(x, "text", "") or "")
        if o and "results" in o: return o["results"][0].get("body", {})
    raise RuntimeError("no body from YouTube request")

async def _channel_data():
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    tr = StreamableHttpTransport("https://mcp.zapier.com/api/v1/connect", headers={"Authorization": f"Bearer {os.environ['ZAPIER_MCP_TOKEN']}"})
    base = "https://www.googleapis.com/youtube/v3"
    async with Client(tr) as c:
        ch = await _yt_get(c, f"{base}/channels", {"mine": "true", "part": "snippet,statistics,contentDetails,brandingSettings"})
        item = ch["items"][0]; up = item["contentDetails"]["relatedPlaylists"]["uploads"]
        pl = await _yt_get(c, f"{base}/playlistItems", {"playlistId": up, "part": "contentDetails", "maxResults": "50"})
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        vids = []
        if ids: vids = (await _yt_get(c, f"{base}/videos", {"id": ",".join(ids), "part": "snippet,statistics,status,contentDetails"})).get("items", [])
        skill = ""
        try:
            sr = await c.call_tool("get_zapier_skill", {"name": "upload to youtube"})
            skill = " ".join(getattr(x, "text", "") for x in sr.content)[:3500]
        except Exception as e: log("  owner notes (skill) not read:", e)
    return item, vids, skill

def _secs(iso):
    m = re.match(r"PT(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return (int(m.group(1) or 0) * 60 + int(m.group(2) or 0)) if m else 0

def channel_profile():
    """what the channel is about and which videos worked -> (text, rows) or None"""
    if OFFLINE or not os.environ.get("ZAPIER_MCP_TOKEN"): return None
    try: item, vids, skill = asyncio.run(_channel_data())
    except Exception as e:
        log("  channel analysis unavailable:", e); return None
    sn, st = item.get("snippet", {}), item.get("statistics", {}); bd = item.get("brandingSettings", {}).get("channel", {})
    now = datetime.datetime.now(datetime.timezone.utc); rows = []
    for v in vids:
        s_, t_ = v["snippet"], v.get("statistics", {})
        pub = datetime.datetime.fromisoformat(s_["publishedAt"].replace("Z", "+00:00")); age = max(0.3, (now - pub).total_seconds() / 86400)
        views, likes = int(t_.get("viewCount", 0)), int(t_.get("likeCount", 0))
        rows.append(dict(id=v["id"], title=s_["title"], published=s_["publishedAt"][:10], hour_ist=(pub + datetime.timedelta(hours=5, minutes=30)).hour, age_days=round(age, 1),
                         views=views, views_per_day=round(views / age, 1), likes=likes, like_pct=round(100 * likes / views, 1) if views else 0, comments=int(t_.get("commentCount", 0)),
                         seconds=_secs(v.get("contentDetails", {}).get("duration")), privacy=v.get("status", {}).get("privacyStatus"),
                         title_language="hindi" if re.search(r"[\u0900-\u097F]", s_["title"]) else "english", has_emoji=bool(re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", s_["title"])),
                         has_custom_thumbnail=bool(v.get("contentDetails", {}).get("hasCustomThumbnail")), description_chars=len(s_.get("description", "")), tags=len(s_.get("tags") or [])))
    public = sorted([r for r in rows if r["privacy"] == "public" and r["age_days"] >= 1.0], key=lambda r: -r["views"])
    text = (f"CHANNEL: {sn.get('title')} | {sn.get('description', '')[:400]} | keywords: {bd.get('keywords', '')} | subscribers: {st.get('subscriberCount')} "
            f"| total views: {st.get('viewCount')} | video count: {st.get('videoCount')}\nPUBLIC VIDEOS (older than 1 day), BEST FIRST: {json.dumps(public[:40], ensure_ascii=False)}\n"
            f"ALL UPLOADED TITLES (never repeat): {json.dumps([r['title'] for r in rows], ensure_ascii=False)}")
    if skill: text += f"\nOWNER NOTES ABOUT THE CHANNEL IDEA:\n{skill}"
    log("CHANNEL PROFILE:", text[:2500].replace("\n", " | "))
    return text, public

COACH_FILE = "playbook.json"
JOURNAL_FILE, REPORT_FILE = "analysis_log.json", "analysis_latest.md"
LEARN = ""
CHANGES_LOG = ("2026-11-29: new niche 'Untold India & Turning Points' (before: war-jugaad and route-map stories), new Documentary evidence-board animation style (before: map / low-poly / cartoon styles), "
               "60-second videos in 9:16. 2026-12-03: videos go public at 16:30 IST (4:30 PM) (before: 15:00 IST). Titles: short, curiosity-driven ENGLISH with one emoji; at most 2 hashtags. "
                "2026-12-04 (channel analysis): topics lean to India-vs-world / India's power angle; videos 30-35 s; every title names India (or an Indian place/event) and asks a question; NO custom thumbnails (owner rule: do not make or set thumbnails, and never recommend them). "
               "2026-12-08 (owner target): every video must aim for 10k+ views: pick the most viral, widely-shared India topic (national pride, India vs world, shocking untold fact), a shock or question hook in the first second, fast pacing, and a comment-question ending. "
               "2026-12-08 (big-channel formula, Dhruv Rathee / Nitish Rajput style, ideas only, never copy their content): (1) curiosity-gap hook = a shocking number or a claim that sounds wrong, then promise the answer; (2) one big question the whole video answers (why did India / how did India / what happened to); (3) 3 quick proof points with a number, date or place each, simplest words; (4) one twist near the end that changes how the viewer sees the story; (5) last line is a debate question for comments; (6) only facts that can be verified from a real source, uncertain facts worded as kaha jata hai, no personal attacks or unproven claims. "
               "2026-12-08 (owner rule): use very few video clips (only royalty-free, public-domain, CC or AI-generated, never other YouTubers' videos); build the video mostly from a small set of strong images with top-class documentary editing (zoom, parallax, cutouts, camera shake, text highlights, fast cuts, suspense sound). "
               "2026-12-08 (owner rule, repeated, must follow): every scene = AI-generated image of the subject with its BACKGROUND REMOVED (PNG cutout via cutout_fx.py) placed on a separate background, with LOTS of animation on every scene (parallax layers, zoom in/out, camera shake, dust, flash on cuts, text pop-ins); video clips only a very few; never a plain still photo with only a slow zoom. "
               "2026-12-09 LOCKED STYLE (owner order, never change, never add other styles, not one garbage video): copy the Klickpin reference video exactly. 9:16 full screen, about 26-40 s, a cut every ~2 s. Scenes alternate between (a) AI-made old-time black-and-white or sepia illustrations and (b) plain off-white paper background with AI-made background-removed cutout objects (hands, notes, phone, cards, props) that move in. Short serif English caption lines (a few words, like At first / He wants to buy something). A film-scanline and grain layer over the whole video. Quiet suspense music plus soft SFX. Story told as a curiosity chain with one twist at the end and a comment question as the last line.")

def load_journal():
    try: return json.load(open(JOURNAL_FILE))
    except Exception: return []

def save_journal(journal, j, median, n_videos):
    """keeps the daily analysis: analysis_log.json (last 60 days) and analysis_latest.md (readable Hindi report)"""
    entry = {"date": str(datetime.date.today()), "videos_analysed": n_videos, "median_views": median, **{k: j.get(k) for k in ("observation", "why_views_low", "fixes_for_next_video", "last_fix_worked", "check_next_time")}}
    try: json.dump(([e_ for e_ in journal if e_.get("date") != entry["date"]] + [entry])[-60:], open(JOURNAL_FILE, "w"), indent=1, ensure_ascii=False)
    except Exception as e: log("  journal not saved:", e)
    md = [f"# चैनल का रोज़ का विश्लेषण: {entry['date']}", "", f"देखे गए वीडियो: {n_videos} | बीच का (median) व्यू: {median}", "", "## आज की स्थिति", str(j.get("observation") or ""), "", "## व्यू क्यों नहीं आ रहे"]
    md += [f"- {x}" for x in (j.get("why_views_low") or [])]
    md += ["", "## अगले वीडियो में ये सुधार होंगे"] + [f"- {x}" for x in (j.get("fixes_for_next_video") or [])]
    md += ["", "## पिछला सुधार काम आया?", str(j.get("last_fix_worked") or ""), "", "## कल क्या देखना है", str(j.get("check_next_time") or "")]
    try: open(REPORT_FILE, "w", encoding="utf-8").write("\n".join(md) + "\n")
    except Exception as e: log("  report not saved:", e)
    log("DAILY ANALYSIS:", json.dumps(entry, ensure_ascii=False)[:1500])

def performance_coach(rows, hist):
    """Reads every public video's numbers (and our own past scripts) and writes a playbook of concrete fixes for the next video."""
    if not rows: return ""
    ours = {t.get("video_id"): t for t in hist.get("topics", []) if t.get("video_id")}
    data = []
    for r in rows:
        d = dict(r)
        if r["id"] in ours: d["our_script"] = {"hook": ours[r["id"]].get("hook"), "beats": ours[r["id"]].get("beats"), "style": ours[r["id"]].get("style"), "series": ours[r["id"]].get("series")}
        data.append(d)
    med = sorted(r["views"] for r in rows)[len(rows) // 2]
    ask = (f"You are a YouTube Shorts growth coach for the Hindi channel {CHANNEL}. Below is the real data of every public video (views, views_per_day, likes, like_pct, duration in seconds, "
           f"title language, emoji in title, custom thumbnail, hour published in IST). The channel median is {med} views. The owner wants to know which videos did NOT perform (for example under 50-100 views), "
           "WHY, and what to improve in the next video: a stronger HOOK, a better suspense/story BUILD-UP, better VISUALS, better title and topic.\n"
           "OWNER GOAL (2026-12-05): the channel must qualify for YouTube monetization within 90 days (500 subscribers + 3M Shorts views first, then 1000 subscribers + 8000 watch hours). Judge every video by whether it brings VIEWS and NEW SUBSCRIBERS; put subscriber-gaining patterns (India-vs-world, power/shock stories, series parts) first and never suggest fake views, bought subscribers or policy-breaking tricks.\n"
           f"DATA: {json.dumps(data, ensure_ascii=False)}\n\n"
           "Compare the best and the worst videos honestly. Only state a pattern if the numbers support it; say when the data is too small. Note that retention (drop-off) data is NOT available, so judge the hook only from titles, topics, likes and length. "
           "Return JSON: {\"weak_videos\": [{\"title\": \"\", \"views\": 0, \"likely_reasons\": [\"\"]}], \"what_works\": [\"\"], \"diagnosis\": {\"hook\": \"\", \"buildup\": \"\", \"visuals\": \"\", \"titles_topics\": \"\", \"other\": \"\"}, "
           "\"playbook\": {\"hook_rules\": [\"5 concrete rules\"], \"buildup_rules\": [\"4 concrete rules\"], \"visual_rules\": [\"4 concrete rules\"], \"title_rules\": [\"4 concrete rules\"], \"topic_rules\": [\"3 concrete rules\"], \"avoid\": [\"\"]}}")
    journal = load_journal()
    ask += (f"\n\nTODAY: {datetime.date.today()}. You are the channel's daily human-like manager: look at the numbers the way an experienced YouTube manager would, find WHY views are not coming, and decide what to fix in the next video. "
            f"CHANNEL CHANGES LOG: {CHANGES_LOG} Judge videos before and after each change separately, and treat videos younger than 2 days as too early to judge. "
            f"YOUR PREVIOUS JOURNAL ENTRIES (oldest first, check whether your earlier fixes helped): {json.dumps(journal[-4:], ensure_ascii=False)}\n"
            "ADDITIONAL REQUIRED KEY in the same JSON object: \"journal\": {\"observation\": \"<Hindi in Devanagari, 2-3 plain sentences: what the numbers say today>\", "
            "\"why_views_low\": [\"<up to 4 concrete reasons in Hindi, most likely first, each tied to the data>\"], "
            "\"fixes_for_next_video\": [\"<3-5 concrete changes in Hindi for the NEXT video: hook, story, visuals, title, description, topic>\"], "
            "\"last_fix_worked\": \"<Hindi: yes / no / too early, with the numbers>\", \"check_next_time\": \"<Hindi: what to look at tomorrow>\"}.")
    try:
        txt = text_of(gemini_text({"contents": [{"parts": [{"text": ask}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}}))
        pb = json.loads(re.sub(r"^```json|```$", "", txt.strip(), flags=re.M).strip())
    except Exception as e:
        log("  coach analysis unavailable:", e); return ""
    try: json.dump({"date": str(datetime.date.today()), **pb}, open(COACH_FILE, "w"), indent=1, ensure_ascii=False)
    except Exception: pass
    log("COACH DIAGNOSIS:", json.dumps(pb.get("diagnosis"), ensure_ascii=False)[:1500]); log("COACH WEAK:", json.dumps(pb.get("weak_videos"), ensure_ascii=False)[:900])
    p = pb.get("playbook") or {}
    lines = [f"{k.replace('_', ' ').upper()}: " + " | ".join(map(str, v)) for k, v in p.items() if isinstance(v, list) and v]
    j = pb.get("journal") if isinstance(pb.get("journal"), dict) else None
    if j:
        save_journal(journal, j, med, len(rows))
        fixes = [str(x) for x in (j.get("fixes_for_next_video") or []) if x]
        if fixes: lines.append("FIXES FOR THIS VIDEO (from the daily channel analysis, apply all): " + " | ".join(fixes))
    return "\n".join(lines)

# ----------------------------------------------------------------------------- 1. topic + script
def load_history():
    try: return json.load(open(HIST))
    except Exception: return {"topics": []}

def wiki_extract(title):
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "plain",
                         "redirects": 1, "titles": title, "format": "json"}, headers={"User-Agent": "TruFactBot/1.0 (educational shorts)"}, timeout=30)
        pg = list(r.json()["query"]["pages"].values())[0]; ex = pg.get("extract", "") or ""
        if "may refer to" in ex[:400]: return None, None
        return pg.get("title", title), ex
    except Exception as e:
        log("  wiki error:", e); return None, None

def queue_candidates(hist):
    """topics from topics_queue.json that are not uploaded yet, in order"""
    return []  # owner niche 2026-12-12: the old biography queue is retired
    try: q = json.load(open(QUEUE_FILE))
    except Exception: return []
    done = {t.get("qid") for t in hist.get("topics", []) if t.get("qid")}
    return [x for x in q if x.get("id") not in done]

def make_script(hist):
    today = datetime.date.today()
    used = [t["title"] for t in hist["topics"][-80:]] + [t["wiki"] for t in hist["topics"][-80:] if t.get("wiki")]
    if OFFLINE: return offline_script()
    # step A: pick a topic that has a real Wikipedia article, then ground the script on that article only
    title, extract = None, None
    global LEARN
    prof = channel_profile(); profile, rows = (prof if prof else (None, []))
    learn = performance_coach(rows, hist) if rows else ""
    LEARN = learn
    queued = None
    for q_ in ([] if datetime.date.today().weekday() in TREND_DAYS else queue_candidates(hist)):
        for w_ in [q_["wiki"]] + list(q_.get("alt", [])):
            tt_, ee_ = wiki_extract(w_)
            log(f"  queue topic {q_['id']} {w_!r} -> {tt_!r}, {len(ee_ or '')} chars")
            if ee_ and len(ee_) >= 1500: queued, title, extract = q_, tt_, ee_; break
        if queued: break
    recent = [(t.get("title"), t.get("series")) for t in hist["topics"][-6:]]
    if not queued:
        ctx = (f"CHANNEL DATA (for tone and audience only):\n{profile}\n\n") if profile else ""
        ask = (f"You choose the next 60-second YouTube Shorts story for the Hindi channel {CHANNEL}.\n{ctx}"
               f"CHANNEL NICHE (mandatory, stay inside it): {NICHE}\n"
               f"{(TREND_RULE + 'Today is ' + str(datetime.date.today()) + '. ') if datetime.date.today().weekday() in TREND_DAYS else ''}"
               + (f"LEARNINGS FROM THE CHANNEL'S REAL NUMBERS (follow them when choosing): {learn}\n" if learn else "")
               + f"RECENT VIDEOS (title, series): {recent}. When it fits naturally, continue or complement one of these as a mini-series (3-4 linked videos, e.g. a war series or a freedom-struggle series).\n"
               "Suggest 10 English Wikipedia article titles for stories of this niche. Each must: "
               "be a real, well-sourced event, person, discovery or decision that the article describes in detail (dates, numbers, places, people); be NEW (not in this used list: " + str(used) + "); "
               "be exciting or surprising for Hindi-speaking youth, with a strong hook (impossible odds, a secret, a reversal, a surprising number); contain no graphic gore; "
               "avoid religion-versus-religion conflict and current party politics. "
               "NEVER pick a story that is already uploaded, even under a different name: compare against ALL UPLOADED TITLES above. "
               "Return JSON: {\"niche\": \"...\", \"audience\": \"...\", \"why\": \"...\", \"wikipedia_titles\": [\"exact Wikipedia article title\", ...]} with the best story first.")
        cj = text_of(gemini_text({"contents": [{"parts": [{"text": ask}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}}))
        log("candidate reply:", cj[:300].replace("\n", " "))
        try: cands = json.loads(re.sub(r"^```json|```$", "", cj.strip(), flags=re.M).strip())
        except Exception as e: log("  candidate JSON error:", e); cands = []
        if isinstance(cands, dict):
            log("  strategist says: niche=", cands.get("niche"), "| audience=", cands.get("audience"), "| why=", cands.get("why"))
            cands = cands.get("wikipedia_titles") or next((v for v in cands.values() if isinstance(v, list)), [])
        for t in cands:
            t = t if isinstance(t, str) else (t.get("title") if isinstance(t, dict) else str(t))
            title, extract = wiki_extract(str(t))
            log(f"  candidate {t!r} -> {title!r}, {len(extract or '')} chars")
            if extract and len(extract) >= 2500: break
            title, extract = None, None
        if not extract: raise RuntimeError("no usable Wikipedia topic found")
    research = f"Wikipedia article '{title}':\n{extract[:7500]}"
    log("topic:", title, "| extract chars:", len(extract))
    angle_line = (f"SUGGESTED ANGLE FOR THIS VIDEO (from the channel owner; keep every fact true to the source): {queued['angle']}\n" if queued else "")
    series_line = (f"This video belongs to the mini-series: {queued['series']}. Put exactly that text in \"series\".\n" if queued and queued.get("series") else "")
    prompt = f"""You write a 60-second YouTube Short for the channel {CHANNEL}, niche: Untold India & Turning Points. It is the gripping TRUE life-and-turning-points story of ONE iconic freedom fighter, leader, reformer or scientist (or one defining struggle against injustice). It is shown as a PHOTO DOCUMENTARY (owner's reference style, the Nelson Mandela short): a fast sequence of full-frame cinematic documentary photographs (mostly black-and-white, dramatic close-ups of faces, crowds, streets, statues, raised fists), a NEW image every 2-3 seconds with a slow zoom, and on each image one big glowing keyword of 1-3 words (a name, a place, a year or a concept, e.g. 'Nelson Mandela', 'Racial Segregation', '1944 Co-founded'). Story shape: childhood or beginning -> place and year -> the injustice or problem -> the turning point -> the struggle -> the result. Use real dates, names and numbers from the source only (say 'about' for estimates); never invent numbers, quotes or documents.\n{angle_line}{series_line}OWNER NICHE OVERRIDE (2026-12-12, this replaces the niche and story shape described above): {NICHE_OVERRIDE} Tell it as a vivid day-in-the-life story of ordinary people of that time (not the biography of one famous person): hook question, morning to night routine or the one surprising habit, the problem they solved, the surprising detail, then compare with today and end with a comment question.
Use ONLY facts that are stated in this source text (do not add outside facts). The only exception: approximate latitude and longitude of real places you name, from general geographic knowledge:
{research}

LEARNINGS FROM THIS CHANNEL'S REAL VIEW NUMBERS (apply them):
{LEARN or 'none yet'}

Return JSON with this exact shape:
{{"title": "<HINGLISH title (owner rule 2026-12-06: Hindi written in Roman/English letters, e.g. 'Sirf 120 jawan 40 tanks se kaise bhide?', never Devanagari letters, not pure English), max 70 chars, short and curiosity-driven, exactly ONE emoji: a direct question or a shock with a number or the impossible odds; do not reveal the answer; no @handle, no hashtags, no clickbait lies>",
  "description": "<2-3 Hindi sentences that tease the story and END WITH A QUESTION asking viewers to comment, then at most 2 hashtags (never an @handle)>",
  "pin_comment": "<the BEST pin comment for this video, in Hinglish (Roman script) with 1-2 emojis: one short engaging question about the story that makes viewers answer in the comments (e.g. Haan ya Na, or choose between two options), max 200 chars, no links, no @handle, does not reveal the ending>",
  "tags": ["<10 short tags, mix of Hindi and English>"],
  "series": "<short Hindi series name if the story belongs to a mini-series with the recent videos, else an empty string>",
  "shots": [ <EXACTLY 12 shot objects in the FIXED SHOT ARC order given below; their beat numbers are 1,1,2,3,3,4,4,5,5,6,6,7> ],
  "beats": [ {{"hindi": "...", "english": "..."}} ]}}

Shot objects (all text is plain English, short, no emojis):
{{"beat": <1-7>, "text": "<the glowing keyword, 1-3 words, max 18 chars: a name, place, year or concept from the story, e.g. Nelson Mandela / Racial Segregation / 1944 Co-founded>", "color": "<yellow, or red for injustice, conflict and struggle moments>", "tense": <true on injustice, conflict or struggle shots, else false>, "real": <true when the image must show the real named person, place or monument, false for generic scenes such as a child, a crowd, a street, raised fists>, "query": "<Wikimedia Commons search words for a REAL portrait-orientation photo of that person or place, e.g. 'Nelson Mandela portrait'; empty when real is false>", "prompt": "<ONE sentence for an AI image generator: a vintage sepia editorial paper-cutout illustration (what each shot shows is fixed by the FIXED SHOT ARC below), vertical portrait composition, subject, place, era, light, emotion. No text in the image. Never describe a named real person's face: write 'a young man in a 1940s suit' instead>"}}
The first shot (beat 1) must be the strongest, most emotional picture of the story and carry the keyword of the hook. Set real to false and query to an empty string on EVERY shot (all pictures are generated).
FIXED SHOT ARC (owner skill Editorial 3D Paper-Cutout Shorts, 2026-12-10, 12 shots, in exactly this order; every picture is a vintage sepia editorial paper-cutout illustration that will sit on cream cardstock on a kraft desk, so keep one clear subject and wide empty margins; all text plain English, no emojis):
1 CHARACTER (beat 1): the main person in his real historical setting, shown from the knees up, facing the camera. prompt = the person, place, era. text = place or year keyword, max 22 chars.
2 CARD (beat 1): prompt = empty string. text = a short paper-card line that states the conflict, for example But there was a problem (max 5 words).
3 PROP (beat 2): prompt = ONE close-up object that shows the problem (broken, stuck, in danger). text = short caption, max 22 chars.
4 CARD (beat 3): prompt = empty string. text = a curiosity line, for example He wondered... (max 3 words).
5 CHARACTER (beat 3): the SAME main person, thinking, in a new pose or place. prompt = the person thinking. text = the idea in max 4 words.
6 CARD (beat 4): prompt = empty string. text = the doubt, for example Impossible? (max 2 words).
7 CHARACTER (beat 4): a DIFFERENT person, a stern sceptic with crossed arms, who doubts the idea. prompt = that sceptic. text = what the sceptic says, as a question, max 8 words.
8 CARD (beat 5): prompt = empty string. text = for example Slowly (max 2 words).
9, 10, 11 PROP (beats 5, 6, 6): three objects that show the solution growing step by step, first rough, then better, then final. prompt = ONE object each. text = a year or short caption, max 22 chars.
12 PROP (beat 7): the modern payoff, a hand holding a modern smartphone or device that shows the result or legacy of the story. prompt = that hand with the device. text = for example Today (max 22 chars).

Rules:
- RETENTION RULE (owner data: 64.5% of viewers swiped away, only 35.5% stayed): the first SECOND must hold the viewer. Beat 1 must be the single most shocking result or impossible-odds line with a number, e.g. a tiny force against a huge one, or a direct question, in at most 9 Hindi words, and it must tease the outcome without revealing how it ends. Every beat must change the visual and raise a new question, with nothing slow or static. The last beat must loop back to the hook so the viewer replays, and end with a comment question. Total target is about 33 seconds (best retention on this channel came from 29-37 s videos; longer ones lost viewers).\n- TITLE RULE: the title must name the iconic person (or India / an Indian place or event) and be a direct question or a shock; do not reveal the answer.\n- HOOK (beat 1, the first two seconds): open with the most shocking fact, the impossible odds, or a direct question, in at most 12 Hindi words. Never a greeting, never background first. Style example: तेरह नावें... और सामने एक सौ तैंतीस! फिर भी जीत किसकी हुई?
- SUSPENSE BUILD-UP: beats 2 and 3 raise the stakes and the question 'how can this possibly end well?'; beat 3 ends on a mini-cliffhanger; beat 4 is the turning point; beat 5 is the dramatic moment (describe the action, no gore); beat 6 is the result and says the key number out loud; beat 7 calls back to the hook and closes the story. Every beat ends on something that makes the viewer need the next sentence.
- Exactly 7 beats = 7 short sentences, told as a gripping story: 1 hook, 2 who/where/when, 3 the danger or problem, 4 the turning point, 5 the key moment, 6 the result with the number, 7 a punchy closing line. Name the people and the place. If a detail is only legend, say 'कहा जाता है'. Be neutral and respectful to every community and country, no hatred, no gore.
- "hindi": natural spoken Hindi in Devanagari for a young storyteller. Write ALL numbers and years as Hindi words (दो हज़ार, तेईस...). English technical words must be written in Devanagari. 9-14 words per beat; total 70-90 Hindi words in all (the narration must fill about 33 seconds). No emojis.
- "english": a faithful, natural English translation of that beat for captions, max 22 words, numbers as digits.
- Be accurate. Never invent facts that are not in the source text.

STYLE 1 OVERRIDE (owner order 2026-12-10, skill Unseen Tech Historical Animation Style 1). HIGHEST PRIORITY: it replaces the FIXED SHOT ARC above, the paper-cutout picture style, and every earlier length and picture-style rule.
- The video is 60 seconds long: write 140-160 Hindi words in all (20-24 words per beat), still exactly 7 beats. The RETENTION RULE hook and the comment-question ending stay. Beat 1 opens with the most shocking twist or impossible number of the story, then ONE short rewind line such as 'रुकिए, शुरू से समझते हैं।' (use new wording every video) before the story continues in order.
- TOPIC: pick a story where the weaker side wins by a clever trick that can be shown with physical objects on a map (ships, iron chains, wooden bridges, barrels, baskets, fire, walls, a trap). Never show neon route lines or arrows.
- The 12 shots keep the beat numbers 1,1,2,3,3,4,4,5,5,6,6,7 but now mean:
1 PLATE_DAY (beat 1): prompt = the geographic region of the story (for example the Bosphorus and Constantinople), used as the top-down relief map. text = place or year, max 22 chars.
2 SPRITE (beat 1): the underdog hero as a chibi peg doll. prompt = his costume, helmet and one prop in hand. text = his name or a year.
3 SPRITE (beat 2): the commander of the big enemy power. prompt = costume and helmet. text = name or army size.
4 PROP (beat 3): ONE object that shows the problem (a huge iron chain, a fortress wall, a fleet). text = short caption.
5 SPRITE (beat 3): the hero's clever helper, or the hero thinking. text = the idea in max 4 words.
6 PROP (beat 4): the first object of the trick (planks, barrels, a basket). text = short caption.
7 PLATE_NIGHT (beat 4): prompt = the same region as shot 1. text = a time hint such as Night.
8 PROP (beat 5): the key-moment object (fire boat, flames, a hidden army). text = short caption.
9 SPRITE (beat 5): the enemy commander shocked. text = what he thinks, max 4 words.
10 PROP (beat 6): the result object (broken chain, captured gate, flag). text = a number or year.
11 SPRITE (beat 6): the hero victorious. text = short caption.
12 PROP (beat 7): the object that calls back to the hook. text = short caption.
For SPRITE and PROP shots write the prompt as a plain English description of ONLY that character or object (no background, no map, no text). Every picture is generated as a flat cartoon on a green screen or as a map, so never ask for photos. Set real to false and query to an empty string on every shot.

STYLE 3 OVERRIDE (owner order 2026-12-19, skill 3D-Tech: Semi-realistic PBR 3D Explainer Shorts, format Build It Up). HIGHEST PRIORITY: it replaces STYLE 1, the FIXED SHOT ARC and every earlier niche, length, topic and picture-style rule.
- TOPIC: ONE real machine, structure or engineering system of India or about India (dam, bridge, tunnel, metro, railway, canal, temple engineering, rocket, port) that is viral, a source of national pride or a shocking fact: a physical thing that can be built up step by step in 3D. No biography, no daily-life story, no characters.
- Total 40 seconds: write 120-135 Hindi words in all, still exactly 7 beats, told in second person (आप), present tense, short spoken sentences; every sentence describes something visible and physical.
- SCRIPT FORMAT Build It Up: beat 1 = hook like 'अगर आपको [goal] चाहिए, तो आप बस [naive try] कर लेंगे...' that the viewer can picture in 2 seconds, with a shocking number or scale; beats 2-6 = a chain of 'लेकिन [visible problem]. तो आप [one physical fix]. अब [result].' with the biggest 'लेकिन' twist at about 75 percent; beat 7 = the payoff 'आपने अभी एक [thing] बना लिया।' that loops back to the hook and ends with a comment question.
- The 12 shots keep the beat numbers 1,1,2,3,3,4,4,5,5,6,6,7. Each shot is ONE semi-realistic PBR 3D scene or part (real-scale textured machine or structure, HDR sky, soft shadows, reflective water; no people, no cartoon, no text in the picture) that builds up in that order, from the bare problem (shot 1) to the finished structure doing its job (shot 12). prompt = a plain English description of that 3D scene or part only. text = short English caption, max 22 chars (a number, a year or a part name). Set real to false and query to an empty string on every shot."""
    last = None
    for attempt in range(3):
        resp = gemini_text({"contents": [{"parts": [{"text": prompt}]}],
                                   "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8}})
        try:
            s = json.loads(re.sub(r"^```json|```$", "", text_of(resp).strip(), flags=re.M).strip())
            assert len(s["beats"]) == 7 and all(b["hindi"] and b["english"] for b in s["beats"])
            sh_ = s.get("shots"); assert isinstance(sh_, list) and 10 <= len(sh_) <= 16 and all(isinstance(x_, dict) for x_ in sh_), "need 10-16 shots"
            for x_ in sh_:
                x_["beat"] = int(float(x_.get("beat", 1))); x_["text"] = " ".join(str(x_.get("text") or "").split())[:22]; x_["tense"] = bool(x_.get("tense")); x_["real"] = bool(x_.get("real"))
                x_["color"] = x_.get("color") if x_.get("color") in ("yellow", "red") else "yellow"
                assert 1 <= x_["beat"] <= 7 and x_["text"] and (x_.get("prompt") or x_.get("query")), "bad shot"
            assert {x_["beat"] for x_ in sh_} == set(range(1, 8)), "every beat 1-7 needs a shot"
            sh_.sort(key=lambda x_: x_["beat"])
            assert re.search(r"[\u0900-\u097F]", s["beats"][0]["hindi"])
            s.setdefault("series", "")
            s["seed"] = today.toordinal() % 1000
            if queued:
                s["qid"] = queued["id"]; s["series"] = queued.get("series") or s.get("series") or ""
            if s.get("series"):
                part = 1 + sum(1 for t_ in hist["topics"] if t_.get("series") == s["series"]); s["part"] = part
                if "Part" not in s["title"] and "भाग" not in s["title"] and len(s["title"]) + 9 <= 95: s["title"] = f'{s["title"]} (Part {part})'
            s["wiki"] = title
            return s
        except Exception as e:
            last = e; log("  script invalid, retrying:", e)
    raise RuntimeError(f"script generation failed: {last}")

def offline_script():
    H7 = ["एक सौ बीस भारतीय जवान, माइनस तीस डिग्री की ठंड, और सामने एक हज़ार से ज़्यादा दुश्मन! फिर भी रेज़ांग ला पर क्या हुआ?",
          "अठारह नवंबर उन्नीस सौ बासठ की सुबह, लद्दाख में पाँच हज़ार मीटर की ऊँचाई पर तेरह कुमाऊँ की चार्ली कंपनी चुशूल की रक्षा कर रही थी।",
          "सामने से बड़ी फ़ौज आ रही थी, गोला-बारूद कम था, और मदद पहुँचने का कोई रास्ता नहीं था। क्या वे पीछे हट जाएँगे?",
          "मेजर शैतान सिंह ने साफ़ कहा कि यहीं डटे रहना है। और फिर उस बर्फ़ीली सुबह कुछ ऐसा हुआ जो इतिहास बन गया।",
          "हर चौकी पर जवान आख़िरी गोली तक लड़े, और दुश्मन की लहर पर लहर टकराती रही, कहा जाता है कि कोई पीछे नहीं हटा।",
          "इस लड़ाई में एक सौ चौदह जवानों ने बलिदान दिया, लेकिन चुशूल हवाई पट्टी भारत के पास ही रही।",
          "लोग इसे हारी हुई लड़ाई कहते थे, पर सच यह है कि इसी हिम्मत ने चुशूल को बचा लिया।"]
    E7 = ["120 Indian soldiers, minus 30 degrees of cold, and over 1,000 enemies ahead! What happened at Rezang La?",
          "On the morning of 18 November 1962, at 5,000 metres in Ladakh, Charlie Company of 13 Kumaon was defending Chushul.",
          "A bigger force was coming, ammunition was low, and no help could reach them. Would they fall back?",
          "Major Shaitan Singh said they would hold the post. And that icy morning, something happened that became history.",
          "At every post the soldiers fought to the last bullet, wave after wave hit them, and legend says no one stepped back.",
          "In this battle 114 soldiers gave their lives, yet the Chushul airstrip stayed with India.",
          "People called it a lost battle, but the truth is this courage saved Chushul."]
    shots = [{"beat": i + 1, "text": t, "color": c, "tense": tn, "real": False, "query": "", "prompt": "black-and-white documentary photograph of soldiers in the snow"}
             for i, (t, c, tn) in enumerate([("120 Soldiers", "yellow", False), ("Ladakh 1962", "yellow", False), ("1,000 Enemies", "red", True), ("Hold The Post", "red", True),
                                             ("Last Bullet", "red", True), ("114 Heroes", "yellow", False), ("Chushul Saved", "yellow", False)])]
    shots.insert(1, dict(shots[0], text="Rezang La", beat=1)); shots.insert(5, dict(shots[4], text="No Retreat", beat=5))
    return {"title": "Rezang La: 120 jawan, hazaar dushman? \U0001F3D4\ufe0f", "description": "रेज़ांग ला की अनसुनी कहानी। आपको क्या लगता है, कमेंट करें। #TruFact #Shorts",
            "pin_comment": "Aapko kya lagta hai, ye jeet thi ya haar? \U0001F914", "tags": ["rezang la", "1962", "ladakh", "india history"], "series": "",
            "shots": shots, "beats": [{"hindi": h, "english": e} for h, e in zip(H7, E7)], "wiki": "Battle of Rezang La", "seed": 1, "qid": 1}

def read_wav(path):
    with wave.open(path) as w:
        sr = w.getframerate(); assert w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32), sr

def write_wav(path, x, sr=SR):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.clip(x, -32768, 32767).astype(np.int16).tobytes())

def tts(text):
    """returns float32 mono @24 kHz"""
    if OFFLINE: return offline_tts(text)
    prompt = ("Read the following Hindi text exactly as written, nothing added. Young male voice, energetic, curious, "
              "punchy storyteller for a YouTube Short, brisk pace, a short natural pause between sentences:\n\n" + text)
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    for model in TTS_MODELS:
        try:
            raw, mime = inline_of(gemini(model, body))
            if raw:
                m = re.search(r"rate=(\d+)", mime); sr = int(m.group(1)) if m else 24000
                x = np.frombuffer(raw, np.int16).astype(np.float32)
                if sr != SR: x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x)
                return x
        except Exception as e:
            log(f"  TTS model {model} failed: {e}")
    raise RuntimeError("TTS failed on all models")

def offline_tts(text):
    from piper import PiperVoice
    d = "/home/claude/tts/vits-piper-hi_IN-pratham-medium"
    v = PiperVoice.load(f"{d}/hi_IN-pratham-medium.onnx", config_path=f"{d}/hi_IN-pratham-medium.onnx.json")
    tmp = os.path.join(OUT, "_tts.wav")
    with wave.open(tmp, "wb") as w: v.synthesize_wav(text, w)
    x, sr = read_wav(tmp)
    return np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x)

def trim(x, lead=0.03, tail=0.08):
    idx = np.where(np.abs(x) > 0.02 * 32768)[0]
    if len(idx) == 0: return x
    return x[max(idx[0] - int(lead * SR), 0): idx[-1] + int(tail * SR)]

def split_two(x):
    """split a 2-sentence recording at its longest silence (middle 30-70%). None if no clear gap."""
    win = int(0.01 * SR); n = len(x) // win
    rms = np.sqrt(np.mean(x[:n * win].reshape(n, win) ** 2, axis=1)); quiet = rms < 0.018 * 32768
    best, cur = (0, None), None
    for i in range(int(0.25 * n), int(0.75 * n)):
        if quiet[i]:
            cur = (cur[0], i) if cur else (i, i)
            if cur[1] - cur[0] + 1 > best[0]: best = (cur[1] - cur[0] + 1, cur)
        else: cur = None
    if best[0] < 12 or best[1] is None: return None            # < 120 ms gap
    mid = (best[1][0] + best[1][1]) // 2 * win
    return x[:mid], x[mid:]

def build_voice(beats):
    """beats: list of 8 dicts (7 story + CTA). TTS 2 beats per call (4 calls/day) and split at the pause."""
    segs = []
    for i in range(0, len(beats), 2):
        a, b = beats[i], beats[i + 1]
        x = trim(tts(a["hindi"] + " " + b["hindi"]))
        parts = split_two(x)
        if parts is None:
            log(f"  no clean split for beats {i+1}-{i+2}; speaking them separately")
            parts = (trim(tts(a["hindi"])), trim(tts(b["hindi"])))
        segs += [trim(parts[0]), trim(parts[1])]
    return segs

# ----------------------------------------------------------------------------- 3. pictures
def next_publish_utc():
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    now = datetime.datetime.now(ist)
    ov = os.environ.get("PUBLISH_AT_IST", "").strip()           # e.g. 2026-11-15T09:00 (catch-up run)
    if ov:
        try:
            tgt = datetime.datetime.fromisoformat(ov).replace(tzinfo=ist)
            if tgt < now + datetime.timedelta(minutes=12): tgt = now + datetime.timedelta(minutes=12)
            return tgt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception as e: log("  bad PUBLISH_AT_IST:", e)
    tgt = now.replace(hour=PUBLISH_HOUR_IST, minute=PUBLISH_MIN_IST, second=0, microsecond=0)
    if tgt <= now + datetime.timedelta(minutes=45): tgt += datetime.timedelta(days=1)
    return tgt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def host_video(path):
    """Publish the mp4 as a GitHub release asset (public URL, no repo bloat). Falls back to committing it."""
    repo = os.environ["GITHUB_REPOSITORY"]; tag = "daily-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M")
    subprocess.run(["gh", "release", "create", tag, path, "--title", tag, "--notes", "auto-generated short"], check=True)
    # delete releases older than 3 days
    try:
        out = subprocess.run(["gh", "release", "list", "--limit", "50", "--json", "tagName,createdAt"], capture_output=True, text=True, check=True).stdout
        for r in json.loads(out):
            if r["tagName"].startswith("daily-") and r["tagName"] != tag:
                age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
                if age > datetime.timedelta(days=3):
                    subprocess.run(["gh", "release", "delete", r["tagName"], "--cleanup-tag", "-y"], check=False)
    except Exception as e: log("  release cleanup skipped:", e)
    return f"https://github.com/{repo}/releases/download/{tag}/{os.path.basename(path)}"

async def zapier_upload(args, pub=None):
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    tok = os.environ["ZAPIER_MCP_TOKEN"]
    tr = StreamableHttpTransport("https://mcp.zapier.com/api/v1/connect", headers={"Authorization": f"Bearer {tok}"})
    async with Client(tr) as c:
        tools = [t.name for t in await c.list_tools()]; log("  zapier tools:", tools[:6], "...")
        res = await c.call_tool("execute_zapier_write_action", {"action": "upload_video", "params": args, "selected_api": "YouTubeV4CLIAPI"})
        txt = " ".join(getattr(x, "text", "") for x in res.content); log("  zapier result:", txt[:1800])
        if getattr(res, "is_error", False) or "isError\":true" in txt: raise RuntimeError("Zapier upload failed: " + txt[:300])
        # Extra settings the upload action does not offer: hide extended public statistics (the like-count toggle itself is not in the API)
        m = re.search(r'"(?:id|videoId)"\s*:\s*"([A-Za-z0-9_-]{11})"', txt)
        if m:
            vid = m.group(1); log("  video id:", vid, "| https://www.youtube.com/watch?v=" + vid)
            try:
                status = {"privacyStatus": "private", "license": "youtube", "embeddable": True, "publicStatsViewable": False, "selfDeclaredMadeForKids": False}
                if pub: status["publishAt"] = pub
                r2 = await c.call_tool("execute_zapier_write_action", {"action": "_zap_raw_request", "selected_api": "YouTubeV4CLIAPI", "params": {
                    "fail_on_errors": "true", "method": "PUT", "querystring": {"part": "status"},
                    "url": "https://www.googleapis.com/youtube/v3/videos", "body": json.dumps({"id": vid, "status": status})}})
                log("  hide-stats update:", " ".join(getattr(x, "text", "") for x in r2.content)[:400])
            except Exception as e: log("  hide-stats update failed (video is still uploaded):", e)
            # owner rule 2026-12-06: post the best pin comment on every upload (the API cannot pin; the owner pins it in Studio)
            pc = (PIN_COMMENT or "").strip()
            if pc:
                try:
                    r3 = await c.call_tool("execute_zapier_write_action", {"action": "_zap_raw_request", "selected_api": "YouTubeV4CLIAPI", "params": {
                        "fail_on_errors": "true", "method": "POST", "querystring": {"part": "snippet"},
                        "url": "https://www.googleapis.com/youtube/v3/commentThreads",
                        "body": json.dumps({"snippet": {"channelId": CHANNEL_ID, "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": pc[:300]}}}})}})
                    log("  pin comment posted:", " ".join(getattr(x, "text", "") for x in r3.content)[:300])
                except Exception as e: log("  pin comment failed (video is still uploaded):", e)
        else: log("  could not read the video id from the answer")
        return txt

def publish(path, script):
    global PIN_COMMENT
    PIN_COMMENT = script.get("pin_comment") or "Aapko kya lagta hai? Apna jawab comment mein zaroor likho 👇"
    url = host_video(path); pub = next_publish_utc(); log("video url:", url, "| publishAt", pub)
    args = {"title": script["title"][:95], "description": script["description"] + f"\n\nHindi narration, English captions.\n#Shorts",
            "tags": script.get("tags", [])[:12] + ["Shorts"], "privacy_status": "private", "publish_at": pub,
            "made_for_kids": False, "notify_subscribers": True, "default_audio_language": "hi", "video": url}
    if os.environ.get("PRIVATE_ONLY") == "1":                  # test mode: stay private, never auto-publish, no notification
        args.pop("publish_at", None); args["notify_subscribers"] = False
    for attempt in range(3):
        try: return asyncio.run(zapier_upload(args, args.get('publish_at')))
        except Exception as e:
            log(f"  upload attempt {attempt+1} failed: {e}"); time.sleep(30)
    raise RuntimeError("YouTube upload failed after 3 tries")

# ----------------------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    hist = load_history(); script = make_script(hist)
    log("TITLE:", script["title"])
    if os.environ.get("ANALYZE_ONLY") == "1":
        log("BEATS:", json.dumps([b["english"] for b in script["beats"]], ensure_ascii=False)); log("analysis only: stopping before the video"); return
    # owner rule 2026-12-05: never end with 'follow TruFact'; the last beat asks viewers to comment (engine needs 8 beats)
    cta = {"hindi": "आपको क्या लगता है? अपना जवाब कमेंट में ज़रूर बताइए।", "english": "What do you think? Tell us your answer in the comments!"}
    beats = script["beats"] + [cta]
    segs = build_voice(beats)
    speech_sec = [len(s) / SR for s in segs]
    pad = 0.30
    total_speech = sum(speech_sec) + pad * len(segs)
    if total_speech > TARGET_SEC + 3:                          # too long -> speed up the voice a little (pitch preserved)
        f = min(1.18, total_speech / (TARGET_SEC + 0.5)); log(f"  voice too long ({total_speech:.1f}s) -> atempo {f:.2f}")
        for i, s in enumerate(segs):
            write_wav(os.path.join(OUT, "_a.wav"), s)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(OUT, "_a.wav"), "-filter:a", f"atempo={f:.3f}", "-ar", str(SR), os.path.join(OUT, "_b.wav")], check=True)
            segs[i], _ = read_wav(os.path.join(OUT, "_b.wav"))
        speech_sec = [len(s) / SR for s in segs]; total_speech = sum(speech_sec) + pad * len(segs)
    tail = max(0.8, min(3.5, TARGET_SEC - total_speech))        # hold the brand card so the video lands near 60 s
    starts, durs, t = [], [], 0.0
    for i, sp in enumerate(speech_sec):
        d = sp + pad + (tail if i == len(segs) - 1 else 0.0); starts.append(t); durs.append(d); t += d
        beats[i]["speech"] = sp
    total = t
    log(f"  speech {sum(speech_sec):.1f}s, total video {total:.1f}s")
    # voice-only track: the Low-Poly Atlas sound score (drums, pad, quill, steps, ticks, horn) is rendered in the browser and mixed under it
    nvo = int(total * SR); voice = np.zeros(nvo, np.float32)
    for st, sp in zip(starts, segs):
        i0 = int(st * SR); seg = sp[: max(0, nvo - i0)]; voice[i0: i0 + len(seg)] += seg / 32768
    write_wav(os.path.join(OUT, "voice.wav"), np.clip(voice, -1, 1) * 32767)
    story = atlas.make_story(script, starts, speech_sec, total, brand=CHANNEL)
    json.dump(story, open(os.path.join(OUT, "story.json"), "w"), ensure_ascii=False)
    atlas.render_video(story, os.environ.get("ATLAS_WEB", "atlas_node/web"), os.path.join(OUT, "work"), os.path.join(OUT, "voice.wav"), os.path.join(OUT, "short.mp4"),
                       procs=int(os.environ.get("KIT_PROCS", "4")), log=log)
    log("rendered", os.path.join(OUT, "short.mp4"))
    if OFFLINE or os.environ.get("SKIP_UPLOAD") == "1": log("upload skipped"); return
    res = publish(os.path.join(OUT, "short.mp4"), script)
    mv = re.search(r'"(?:id|videoId)"\s*:\s*"([A-Za-z0-9_-]{11})"', res or "")
    hist["topics"].append({"date": str(datetime.date.today()), "title": script["title"], "wiki": script.get("wiki"), "video_id": mv.group(1) if mv else None, "hook": beats[0]["english"],
                           "beats": [b["english"] for b in script["beats"]], "style": "photo-documentary", "qid": script.get("qid"), "series": script.get("series") or None, "part": script.get("part"),
                           "places": [c_["place"]["name"] for c_ in script.get("cards", []) if isinstance(c_.get("place"), dict) and c_["place"].get("name")]}); hist["topics"] = hist["topics"][-300:]
    json.dump(hist, open(HIST, "w"), indent=1, ensure_ascii=False)
    log("done")

if __name__ == "__main__":
    main()
