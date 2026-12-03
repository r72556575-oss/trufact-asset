"""Real photos for the TruFact Shorts (owner's rule, 2026-12-03: use real images in the video).

attach(script, out_dir, log) downloads real, freely licensed photos / paintings that the story's Wikipedia article uses
(Wikimedia Commons: public domain, CC0, CC BY, CC BY-SA), puts them on the photo cards of the evidence board and adds the
image credits to the video description. make_draw(path) is the card painter used by doc_video.build_film.
Nothing here ever raises into the daily run: with no usable photo the board keeps its drawn figures.
"""
import io, os, re, html

API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "TruFactBot/1.0 (educational history shorts; YouTube channel TruFactIndia)"}
BAD = re.compile(r"icon|logo|flag|symbol|seal|coat[_ ]of|emblem|signature|\bmap\b|locator|location|blank|stub|commons-|wiki|button|"
                 r"diagram|chart|graph|banner|ribbon|medal|badge|portal|\.svg|\.gif|\.webm|\.ogg|\.pdf|\.tif|"
                 r"corpse|\bdead\b|bodies|massacre|execution|victim|atrocit|skull|torture|hanging|lynch|gore|wounded|bloody", re.I)
OK_LIC = re.compile(r"public domain|\bpd\b|cc0|cc[- ]by|attribution|gfdl", re.I)
NO_LIC = re.compile(r"[- ]nc\b|[- ]nd\b|noncommercial|non-commercial|fair use|all rights reserved", re.I)
_CACHE = {}


def _surface(path):
    if path in _CACHE:
        return _CACHE[path]
    import cairo
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((1100, 1500))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    surf = cairo.ImageSurface.create_from_png(buf)
    _CACHE[path] = surf
    return surf


def make_draw(path):
    """card painter draw(ctx, w, h): the real photo, scaled to cover the card and cropped from the centre."""
    def draw(ctx, w, h):
        surf = _surface(path)
        iw, ih = surf.get_width(), surf.get_height()
        k = max(w / iw, h / ih)
        ctx.save()
        ctx.rectangle(0, 0, w, h)
        ctx.clip()
        ctx.translate((w - iw * k) / 2, (h - ih * k) / 2)
        ctx.scale(k, k)
        ctx.set_source_surface(surf, 0, 0)
        ctx.paint()
        ctx.restore()
    return draw


def _clean(v, n):
    v = re.sub(r"<[^>]+>", "", html.unescape(v or ""))
    return " ".join(v.split())[:n]


def fetch(wiki_title, out_dir, n, log):
    import requests
    from PIL import Image
    try:
        r = requests.get(API, params={"action": "query", "format": "json", "titles": wiki_title, "generator": "images", "gimlimit": "80",
                                      "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1100", "redirects": 1},
                         headers=UA, timeout=30)
        pages = list((r.json().get("query") or {}).get("pages", {}).values())
    except Exception as e:
        log("  real photos: the Wikipedia image list is unavailable:", e)
        return []
    pages.sort(key=lambda p: p.get("index", 999))
    got, seen = [], set()
    for pg in pages:
        if len(got) >= n:
            break
        name = pg.get("title", "")
        ii = (pg.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png") or BAD.search(name) or name in seen:
            continue
        if ii.get("width", 0) < 500 or ii.get("height", 0) < 400 or not ii.get("thumburl"):
            continue
        em = ii.get("extmetadata") or {}
        lic = _clean((em.get("LicenseShortName") or {}).get("value"), 40)
        if not lic or not OK_LIC.search(lic) or NO_LIC.search(lic):
            continue
        try:
            data = requests.get(ii["thumburl"], headers=UA, timeout=40).content
            im = Image.open(io.BytesIO(data)).convert("RGB")
            if im.size[0] < 400:
                continue
            path = os.path.join(out_dir, "photo%d.jpg" % len(got))
            im.save(path, "JPEG", quality=92)
        except Exception as e:
            log("  real photos: could not load", name, ":", e)
            continue
        seen.add(name)
        artist = _clean((em.get("Artist") or {}).get("value"), 50)
        got.append({"path": path, "credit": "%s - %s (%s)" % (re.sub(r"^File:", "", name)[:50], artist or "unknown author", lic)})
    return got


def attach(s, out_dir, log=print):
    try:
        if not s.get("wiki") or not isinstance(s.get("cards"), list) or not s["cards"]:
            return s
        photos = fetch(s["wiki"], out_dir, 6, log)
        if not photos:
            log("real photos: none usable for", s.get("wiki"), "- the board keeps its drawn figures")
            return s
        cards = s["cards"]
        need = min(len(photos), 4)
        slots = [i for i, c in enumerate(cards) if isinstance(c, dict) and c.get("kind") in ("photo", "polaroid")]
        for i, c in enumerate(cards):          # too few photo cards: turn text cards into polaroids so real images carry the video
            if len(slots) >= need:
                break
            if isinstance(c, dict) and i not in slots:
                c["kind"] = "polaroid"
                c["caption"] = (c.get("tag") or "")[:24]
                slots.append(i)
        slots.sort()
        used = []
        for i, p in zip(slots, photos):
            cards[i]["img"] = p["path"]
            used.append(p["credit"])
        if used:
            s["description"] = (s.get("description", "") + "\n\nImages (Wikimedia Commons): " + "; ".join(used))[:3800]
        log("real photos: %d photos on the board:" % len(used), used)
    except Exception as e:
        log("real photos: step failed (ignored):", e)
    return s
