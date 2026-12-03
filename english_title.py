"""Last guard of the TruFact daily Short: the YouTube title must be ENGLISH with exactly one emoji.

Owner's rule (2026-12-03): titles in English with an emoji, never Hindi / Devanagari.
run_daily.py calls fix() once the script is written and edited. It never raises: if Gemini is
unavailable the title is simply left as it is.
"""
import json, re

DEV = re.compile(r"[\u0900-\u097F]")
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
# generate.py adds a Hindi "(\u092d\u093e\u0917 2)" suffix to mini-series titles: keep the part number as "(Part 2)"
PART = re.compile(r"\(\s*\u092d\u093e\u0917\s*(\d+)\s*\)")


def _ok(t):
    return bool(t) and not DEV.search(t) and bool(EMOJI.search(t)) and len(t) <= 95


def fix(s, generate, log):
    title = s.get("title", "")
    if _ok(title):
        return s
    m = PART.search(title)
    suffix = " (Part %s)" % m.group(1) if m else ""
    prompt = ("Write ONE YouTube Shorts title in ENGLISH for this Hindi history story. Rules: max 70 characters, "
              "exactly ONE emoji, curiosity-driven (a number, a shocking claim or a question), it must not reveal the ending, "
              "no hashtags, no Hindi or Devanagari letters, names in English spelling, use only facts that appear in the story. "
              "Make it read like a viral history Short, not like a textbook.\n"
              "STORY BEATS (English): " + json.dumps([b.get("english", "") for b in s.get("beats", [])], ensure_ascii=False) +
              "\nOLD TITLE: " + title + "\nReturn JSON: {\"title\": \"...\"}")
    try:
        raw = generate.text_of(generate.gemini_text({"contents": [{"parts": [{"text": prompt}]}],
                                                     "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6}}))
        new = json.loads(re.sub(r"^```json|```$", "", raw.strip(), flags=re.M).strip()).get("title", "").strip()
    except Exception as e:
        log("  english title guard unavailable:", e)
        return s
    new = PART.sub("", new).strip()
    if new and not DEV.search(new) and EMOJI.search(new) and len(new) <= 80 and len(new + suffix) <= 95:
        s["title"] = new + suffix
        log("TITLE made English:", s["title"])
    else:
        log("  english title guard: the answer did not comply, title left as it is:", new[:80])
    return s
