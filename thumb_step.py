"""TruFact thumbnail step (added 2026-12-02).

Imported by run_daily.py right after the upload function is set. It wraps generate.zapier_upload: after a video is uploaded it
makes a vertical 9:16 thumbnail (big Hindi headline, number/conflict style) with the Creatomate code action
`render_thumbnail_jpg` and sets it on the video with the YouTube thumbnail action. Both run through the owner's Zapier MCP server.
If anything here fails, the upload itself is never affected (errors are only logged).
"""
import os, re, json, asyncio
import generate

log = generate.log
DEV = re.compile(r"[\u0900-\u097F]")
PALETTE = [("#0b1d3a", "#7a1230"), ("#1a0a00", "#8a2a00"), ("#0b2a1d", "#14532d"), ("#1a0b2e", "#4a1d6b"),
           ("#002a3a", "#005f7a"), ("#2a0b0b", "#7a1230"), ("#0b2a2a", "#145a5a"), ("#2a1f0b", "#6b4a10")]


def _client():
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    tr = StreamableHttpTransport("https://mcp.zapier.com/api/v1/connect", headers={"Authorization": "Bearer " + os.environ["ZAPIER_MCP_TOKEN"]})
    return Client(tr)


def _txt(res):
    return " ".join(getattr(x, "text", "") or "" for x in res.content)


def _json_of(txt):
    return json.loads(re.sub(r"^```json|```$", "", txt.strip(), flags=re.M).strip())


def _texts(args):
    """headline + subline for the thumbnail, only from the title/description of the video; never raises"""
    title = args.get("title", "")
    desc = (args.get("description", "") or "")[:600]
    clean = re.sub(r"[^\u0900-\u097F0-9A-Za-z\s,.'+\-]", "", title).strip()
    head, sub = clean[:60] or "TruFact", "TruFact \u2022 \u0905\u0928\u0938\u0941\u0928\u0940 \u0915\u0939\u093e\u0928\u0940"
    prompt = ("You make thumbnails for the Hindi history Shorts channel TruFact. Use ONLY facts that appear in the title or description below.\n"
              "TITLE: " + title + "\nDESCRIPTION: " + desc + "\n\n"
              "Return JSON {\"headline\": \"...\", \"sub\": \"...\"}. headline: Devanagari Hindi, 3 to 6 words, max 34 characters, a big curiosity hook; "
              "if the story has a striking number or a clash (for example '120 \u092c\u0928\u093e\u092e 1000+', '13 \u091c\u0939\u093e\u095b \u092c\u0928\u093e\u092e 133!') use it; no emoji, no question mark, never reveal the trick. "
              "sub: Devanagari Hindi, 2 to 5 words, the place, event or year (max 30 characters).")
    try:
        d = _json_of(generate.text_of(generate.gemini_text({"contents": [{"parts": [{"text": prompt}]}],
                                                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}})))
        h, s = (d.get("headline") or "").strip(), (d.get("sub") or "").strip()
        if DEV.search(h) and 3 <= len(h) <= 44 and "?" not in h:
            head = h
        if DEV.search(s) and 3 <= len(s) <= 40:
            sub = s
    except Exception as e:
        log("  thumbnail text writer unavailable, using the title:", e)
    c1, c2 = PALETTE[sum(ord(ch) for ch in title) % len(PALETTE)]
    return head, sub, c1, c2


async def _thumb(vid, head, sub, c1, c2):
    async with _client() as c:
        r = await c.call_tool("execute_zapier_write_action", {
            "action": "code_action_creatomatecliapi__render_thumbnail_jpg", "selected_api": "CreatomateCLIAPI",
            "params": {"headline": head, "subtext": sub, "color1": c1, "color2": c2, "tag": "TruFact"}})
        t = _txt(r)
        m = re.search(r'https://[^"\s\\]+\.jpg', t)
        if getattr(r, "is_error", False) or not m:
            raise RuntimeError("thumbnail render failed: " + t[:300])
        url = m.group(0)
        r2 = await c.call_tool("execute_zapier_write_action", {
            "action": "upload_video_thumbnail", "selected_api": "YouTubeV4CLIAPI",
            "params": {"video_id": vid, "thumbnail": url}})
        t2 = _txt(r2)
        if getattr(r2, "is_error", False) or 'isError":true' in t2:
            raise RuntimeError("thumbnail upload failed: " + t2[:300])
        log("  thumbnail set on", vid, "|", head, "|", url)


_orig_upload = generate.zapier_upload


async def upload_with_thumbnail(args, pub=None):
    txt = await _orig_upload(args, pub)
    try:
        if not os.environ.get("ZAPIER_MCP_TOKEN") or generate.OFFLINE:
            return txt
        m = re.search(r'"(?:id|videoId)"\s*:\s*"([A-Za-z0-9_-]{11})"', txt or "")
        if not m:
            log("  thumbnail step skipped: no video id")
            return txt
        head, sub, c1, c2 = _texts(args)
        for i in range(3):
            try:
                await _thumb(m.group(1), head, sub, c1, c2)
                break
            except Exception as e:
                log("  thumbnail try %d failed: %s" % (i + 1, e))
                if i < 2:
                    await asyncio.sleep(60)
    except Exception as e:
        log("  thumbnail step failed (video is uploaded):", e)
    return txt


generate.zapier_upload = upload_with_thumbnail
