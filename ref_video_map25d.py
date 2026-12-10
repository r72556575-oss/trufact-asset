"""Unseen Tech Historical Animation Skill, Style 1 (owner order 2026-12-10): physical 2.5D relief map,
chibi peg-doll sprites and props cut out of green-screen AI pictures, smooth never-stopping camera,
word-synced pop-in labels, lower-third captions, no neon route lines. 9:16, 1080x1920, 30 fps.
Loaded from photo_video.py (falls back to ref_video_paper3d if this import or install() fails).
Replaces pv.attach, pv.make_story and pv.render_video (the story prompt in generate.py gives the 12-shot arc below)."""
import os, io, math, subprocess, time, json, base64, urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import photo_video as pv

W, H, FPS = 1080, 1920, 30
OVS = 1.25
PW, PH = int(W * OVS), int(H * OVS)           # map plate is drawn bigger than the screen so the camera can travel over it

# fixed 12-shot arc (index = shot number - 1); generate.py tells Gemini what each shot must contain
KINDS = ["plate_day", "sprite", "sprite", "prop", "sprite", "prop", "plate_night", "prop", "sprite", "prop", "sprite", "prop"]
# where each shot's sprite/prop stands on the plate (plate pixels)
SLOTS = [(675, 1250), (450, 1350), (930, 1150), (880, 1700), (430, 1100), (700, 1500),
         (675, 1250), (450, 1650), (920, 1350), (760, 1100), (440, 1750), (675, 1400)]
SPRITE_H, PROP_H, MAXW = 520, 400, 560

PLATE_DAY = ("Vertical 9:16 top-down 3D shaded topographic relief map of {p}, in the style of a clean historical strategy map "
             "background plate. High-detail 3D mountain ridges, valleys and coastlines with warm parchment-tan and olive-green terrain, "
             "snow-capped peaks and slate-teal ocean and river waters. Strictly an empty environment background plate only: NO characters, "
             "NO people, NO soldiers, NO animals, NO ships, NO text, NO labels, NO UI, NO watermarks, NO route lines, NO arrows.")
PLATE_NIGHT = ("Vertical 9:16 top-down 3D shaded topographic relief map of {p} at night under cool silver-blue moonlight, in the style of a clean "
               "historical strategy map background plate. High-detail 3D terrain with moonlit dark-parchment land, deep navy-teal river and ocean "
               "waters and dramatic shaded cliffs. Strictly an empty environment background plate only: NO characters, NO people, NO soldiers, "
               "NO animals, NO ships, NO text, NO labels, NO UI, NO watermarks, NO route lines, NO arrows.")
SPRITE = ("1:1 square isolated 2D vector cartoon character sprite on a solid, flat, uniform pure neon green (#00FF00) chroma-key background. "
          "Cute 2D chibi peg-doll historical character with a bell-shaped legless pawn body (smooth flat-bottomed pawn base, NO legs or feet), "
          "large round head, two solid black dot eyes, no nose, simple clean line mouth, bold dark ink outlines and soft cel-shading: {d}. "
          "Centered full-body cutout, NO drop shadow on the background, NO text, NO green on the character costume.")
PROP = ("1:1 square isolated 2D vector cartoon sprite on a solid, flat, uniform pure neon green (#00FF00) background. 2D cel-shaded {d} "
        "in side-3/4 view with bold black ink outlines. Centered, NO water waves attached, NO shadow, NO text, NO green on the object.")


# ------------------------------------------------------------------------------------------------------------- easing
def clamp01(x): return max(0.0, min(1.0, x))
def lerp(a, b, t): return a + (b - a) * t
def ease_io(t):
    t = clamp01(t); return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
def ease_back(t, s=1.3):
    t = clamp01(t); c3 = s + 1; return 1 + c3 * (t - 1) ** 3 + s * (t - 1) ** 2
def smooth(t):
    t = clamp01(t); return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------------------------------------- images
def _gen_gemini(generate, prompt, ratio, log):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": ratio}}}
    for model in dict.fromkeys([getattr(generate, "IMG_MODEL", "gemini-2.5-flash-image"), "gemini-2.5-flash-image"]):
        try:
            data, _ = generate.inline_of(generate.gemini(model, body, tries=2))
            if data:
                return Image.open(io.BytesIO(data)).convert("RGB")
            log("    map25d: empty image from", model)
        except Exception as e:
            log("    map25d: image failed on", model, ":", str(e)[:300]); time.sleep(12)
    return None


SHORT = {
    "plate_day": "top-down 3D shaded topographic relief map of {p}, parchment tan and olive green terrain, teal water, clean historical strategy map background, empty landscape, no text, no people, no ships",
    "plate_night": "top-down 3D shaded topographic relief map of {p} at night, moonlit dark blue and grey terrain, deep navy water, clean historical strategy map background, empty landscape, no text, no people",
    "sprite": "cute 2D chibi peg doll cartoon character, bell shaped pawn body without legs, big round head, black dot eyes, bold ink outline, cel shading, {p}, full body, isolated on a solid flat pure green background, no shadow, no text",
    "prop": "2D cartoon cel shaded {p}, bold black ink outline, isolated on a solid flat pure green background, no shadow, no text",
}
_GEM_OK = [True]


def _pollinations(prompt, ratio, log, seed):
    import urllib.parse
    w, h = (720, 1280) if ratio == "9:16" else (1024, 1024)
    url = "https://image.pollinations.ai/prompt/%s?width=%d&height=%d&model=flux&nologo=true&enhance=false&seed=%d" % (urllib.parse.quote(prompt[:900]), w, h, seed)
    for k in range(3):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            if im.width >= 256:
                return im
        except Exception as e:
            log("    map25d: pollinations try %d failed: %s" % (k + 1, str(e)[:160])); time.sleep(10 * (k + 1))
    return None


def _gen(generate, prompt, ratio, log, seed=0, short=None):
    if generate is not None and _GEM_OK[0]:
        im = _gen_gemini(generate, prompt, ratio, log)
        if im is not None:
            return im
        _GEM_OK[0] = False
        log("    map25d: Gemini pictures failed, using Pollinations (FLUX) for the rest of this run")
    return _pollinations(short or prompt, ratio, log, seed)


def key_green(im, maxdim=900):
    """#00FF00 chroma key (HSV mask + spill suppression) -> RGBA sprite cropped to its bounding box, or None"""
    hsv = np.asarray(im.convert("HSV")).astype(np.int16)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    fg = ~((h >= 45) & (h <= 128) & (s >= 70) & (v >= 60))
    fg[:6, :] = fg[-6:, :] = False; fg[:, :6] = fg[:, -6:] = False
    frac = float(fg.mean())
    if frac < 0.02 or frac > 0.85:
        return None
    a = Image.fromarray((fg * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    spill = np.maximum(0.0, rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2]))
    rgb[..., 1] -= spill * 0.8
    rgba = Image.fromarray(np.dstack([rgb.clip(0, 255).astype(np.uint8), np.asarray(a)]), "RGBA")
    bb = rgba.getchannel("A").point(lambda x: 255 if x > 20 else 0).getbbox()
    if not bb:
        return None
    rgba = rgba.crop((max(0, bb[0] - 4), max(0, bb[1] - 4), min(rgba.width, bb[2] + 4), min(rgba.height, bb[3] + 4)))
    if max(rgba.size) > maxdim:
        k = maxdim / float(max(rgba.size)); rgba = rgba.resize((max(8, int(rgba.width * k)), max(8, int(rgba.height * k))), Image.LANCZOS)
    return rgba


def _pawn(seed=0, prop=False):
    """last resort when no sprite could be made: a plain peg-doll pawn (or crate) so the video still has a subject"""
    rng = np.random.default_rng(seed)
    col = tuple(int(c) for c in rng.integers(70, 210, 3))
    im = Image.new("RGBA", (400, 500), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if prop:
        d.rectangle([70, 200, 330, 450], fill=col + (255,), outline=(30, 20, 10, 255), width=8)
        d.line([70, 325, 330, 325], fill=(30, 20, 10, 255), width=6); d.line([200, 200, 200, 450], fill=(30, 20, 10, 255), width=6)
    else:
        d.polygon([(200, 190), (310, 450), (90, 450)], fill=col + (255,), outline=(30, 20, 10, 255))
        d.ellipse([110, 20, 290, 200], fill=(245, 215, 175, 255), outline=(30, 20, 10, 255), width=7)
        d.ellipse([160, 90, 180, 112], fill=(0, 0, 0, 255)); d.ellipse([220, 90, 240, 112], fill=(0, 0, 0, 255))
        d.arc([170, 125, 230, 165], 20, 160, fill=(30, 20, 10, 255), width=5)
    return im


def _plate_fallback(night, seed=0):
    rng = np.random.default_rng(seed)
    land = np.array((60, 64, 82) if night else (181, 159, 120), np.float32)
    noise = Image.fromarray((rng.random((30, 17)) * 255).astype(np.uint8), "L").resize((PW, PH), Image.BICUBIC)
    n = np.asarray(noise).astype(np.float32)[..., None] / 255.0
    return Image.fromarray((land * (0.82 + 0.3 * n)).clip(0, 255).astype(np.uint8), "RGB")


def _cover(im):
    k = max(PW / im.width, PH / im.height)
    im = im.resize((max(PW, int(im.width * k + 0.5)), max(PH, int(im.height * k + 0.5))), Image.BICUBIC)
    l, t = (im.width - PW) // 2, (im.height - PH) // 2
    return im.crop((l, t, l + PW, t + PH)).convert("RGB")


def _kind(i, sh):
    k = sh.get("kind")
    if k in ("plate_day", "plate_night", "sprite", "prop"):
        return k
    return KINDS[i] if 0 <= i < len(KINDS) else "prop"


def _sheet(shots):
    """contact sheet of the generated pictures, so the owner can see them in the repo"""
    tiles = []
    for sh in shots[:12]:
        p = sh.get("img")
        if p and os.path.exists(p):
            im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, (150, 150, 150, 255)); bg.alpha_composite(im)
            bg = bg.convert("RGB"); bg.thumbnail((240, 320))
            t = Image.new("RGB", (240, 320), (40, 40, 40)); t.paste(bg, ((240 - bg.width) // 2, (320 - bg.height) // 2)); tiles.append(t)
    cols = 6; rows = max(1, (len(tiles) + cols - 1) // cols)
    sheet = Image.new("RGB", (240 * cols, 320 * rows), (0, 0, 0))
    for i, t in enumerate(tiles): sheet.paste(t, ((i % cols) * 240, (i // cols) * 320))
    b = io.BytesIO(); sheet.save(b, "JPEG", quality=80); return b.getvalue()


def _push(path, text, log):
    """write a small diagnostics file into the repo (the workflow's own log step can fail), best effort"""
    try:
        tok, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not tok or not repo: return
        url = "https://api.github.com/repos/%s/contents/%s" % (repo, path)
        hd = {"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json", "User-Agent": "trufact-bot"}
        sha = None
        try: sha = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=hd), timeout=30))["sha"]
        except Exception: pass
        body = {"message": "map25d diagnostics", "content": base64.b64encode(text if isinstance(text, bytes) else text.encode("utf-8")).decode()}
        if sha: body["sha"] = sha
        urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers=hd, method="PUT"), timeout=60)
    except Exception as e:
        log("  map25d: diagnostics push failed:", str(e)[:150])


def attach(s, out_dir, log=pv._log):
    """one picture per shot: day map plate, night map plate, green-screen sprites and props (keyed to RGBA png)"""
    _l, lines = log, []
    def log(*a):
        lines.append(" ".join(str(x) for x in a)); _l(*a)
    log("map25d engine ACTIVE (Unseen Tech Style 1)")
    try:
        shots = s.get("shots")
        if not isinstance(shots, list) or not shots:
            return s
        try:
            import generate
        except Exception as e:
            generate = None; log("  map25d: generate.py not importable:", e)
        os.makedirs(out_dir, exist_ok=True)
        region = str((shots[0] or {}).get("prompt") or s.get("title") or "an ancient historical region")[:400]
        ngen = 0
        for i, sh in enumerate(shots):
            kind = _kind(i, sh); sh["kind"] = kind
            plate = kind.startswith("plate")
            path = os.path.join(out_dir, "shot%02d.%s" % (i, "jpg" if plate else "png"))
            if os.path.exists(path) and sh.get("img") == path:
                continue                                                  # resumed run
            p = str(sh.get("prompt") or "")[:500]
            if kind == "plate_night": p = region                          # same land as the day map
            im = None
            if generate:
                tpl = {"plate_day": PLATE_DAY, "plate_night": PLATE_NIGHT, "sprite": SPRITE, "prop": PROP}[kind]
                raw = _gen(generate, tpl.format(p=p, d=p), "9:16" if plate else "1:1", log, i, SHORT[kind].format(p=p[:300]))
                if raw is not None:
                    if plate:
                        im = _cover(raw)
                    else:
                        im = key_green(raw)
                        if im is None: log("    map25d: green key failed on shot", i)
            if im is None:
                im = _plate_fallback(kind == "plate_night", i) if plate else _pawn(i, kind == "prop")
                sh["src"] = "fallback"
            else:
                sh["src"] = "ai"; ngen += 1
            if plate: im.convert("RGB").save(path, "JPEG", quality=92)
            else: im.save(path, "PNG")
            sh["img"] = path
            log("  shot %d (%s, %s): %s" % (i, kind, sh.get("text"), sh["src"]))
        if ngen:
            s["description"] = (s.get("description", "") + "\n\nSome images are AI-generated illustrations.")[:3800]
        log("map25d: %d AI pictures of %d shots" % (ngen, len(shots)))
    except Exception as e:
        log("map25d attach failed (ignored):", e)
    try:
        _push("map25d_images.jpg", _sheet(s.get("shots") or []), _l)
    except Exception as e:
        _l("  map25d: contact sheet failed:", str(e)[:120])
    _push("map25d_last.log", "\n".join(lines), _l)
    sh_all = s.get("shots") if isinstance(s, dict) else None
    if isinstance(sh_all, list) and sh_all:
        n_ai = sum(1 for x in sh_all if isinstance(x, dict) and x.get("src") == "ai")
        if n_ai < max(1, int(len(sh_all) * 0.75)):
            raise RuntimeError("map25d: Gemini (Nano Banana) did not generate the pictures (%d of %d). Stopping so that no bad video is uploaded." % (n_ai, len(sh_all)))
    return s


# ------------------------------------------------------------------------------------------------------------ story
def make_story(script, starts, speech, total, brand="TruFact"):
    n = len(starts)
    shots_in = script.get("shots") or []
    by = {}
    for i, sh in enumerate(shots_in):
        try: b = int(sh.get("beat", 1)) - 1
        except Exception: b = 0
        by.setdefault(min(max(b, 0), max(n - 2, 0)), []).append((i, sh))
    tl = []
    for b in range(n):
        t0 = starts[b]; t1 = starts[b + 1] if b + 1 < n else total
        group = [(-1, {"kind": "cta", "text": "Your Answer?", "color": "yellow"})] if b == n - 1 else (by.get(b) or [(-2, {"kind": "none", "text": ""})])
        step = (t1 - t0) / len(group)
        for j, (i, sh) in enumerate(group):
            kind = "cta" if i == -1 else ("none" if i == -2 else _kind(i, sh))
            tl.append({"t0": t0 + j * step, "t1": t0 + (j + 1) * step, "kind": kind, "img": sh.get("img"), "beat": b,
                       "slot": i if 0 <= i < len(SLOTS) else None, "text": str(sh.get("text") or "").strip()[:22],
                       "color": "red" if sh.get("color") == "red" else "yellow", "tense": bool(sh.get("tense"))})
    tl[0]["t0"] = 0.0; tl[-1]["t1"] = total
    beats = []
    for b, bt in enumerate(script.get("beats") or []):
        if b < n:
            beats.append({"t0": starts[b], "t1": starts[b + 1] if b + 1 < n else total, "text": str(bt.get("english") or "")})
    plates = {}
    for sh in tl:
        if sh["kind"] == "plate_day" and sh["img"] and "day" not in plates: plates["day"] = sh["img"]
        if sh["kind"] == "plate_night" and sh["img"] and "night" not in plates: plates["night"] = sh["img"]
    return {"D": float(total), "shots": tl, "beats": beats, "plates": plates, "brand": brand, "fps": FPS, "style": "map25d"}


# ----------------------------------------------------------------------------------------------------------- render
def _comp(canvas, sprite, x, y):
    cw, ch = canvas.size; sw, sh = sprite.size
    l, t = max(0, -x), max(0, -y); r, b = min(sw, cw - x), min(sh, ch - y)
    if r > l and b > t:
        canvas.alpha_composite(sprite.crop((l, t, r, b)), (x + l, y + t))


def _pill(canvas, text, cx, cy, loc, life, color, font):
    if not text or loc < -0.05 or loc > life: return
    s = ease_back((loc + 0.05) / 0.30); a = clamp01((life - loc) / 0.35)
    if s <= 0.02 or a <= 0: return
    bb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    lab = Image.new("RGBA", (tw + 64, th + 48), (0, 0, 0, 0)); d = ImageDraw.Draw(lab)
    d.rounded_rectangle([4, 4, lab.width - 4, lab.height - 4], radius=24, fill=(25, 30, 45, 228),
                        outline=(255, 90, 60, 255) if color == "red" else (255, 205, 60, 255), width=4)
    d.text((32 - bb[0], 24 - bb[1]), text, font=font, fill=(255, 255, 255, 255))
    w, h = max(2, int(lab.width * s)), max(2, int(lab.height * s))
    lab = lab.resize((w, h), Image.BICUBIC)
    if a < 1.0: lab.putalpha(lab.getchannel("A").point(lambda v: int(v * a)))
    x = int(min(max(cx - w / 2, 14), W - 14 - w)); y = int(max(cy - h / 2 + 5 * math.sin(loc * 2.4), 120))
    _comp(canvas, lab, x, y)


def _caption(canvas, text, font_path):
    from PIL import ImageFont
    size = 74
    while size > 44:
        f = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
        if ImageDraw.Draw(canvas).textlength(text, font=f) <= W - 110: break
        size -= 4
    d = ImageDraw.Draw(canvas)
    d.text((W // 2, int(H * 0.815)), text, font=f, fill=(255, 255, 255, 255), anchor="mm", stroke_width=7, stroke_fill=(0, 0, 0, 255))


def _caption_at(beats, t):
    for b in beats:
        if b["t0"] <= t < b["t1"]:
            words = b["text"].split()
            if not words: return ""
            k = 3 if len(words) <= 18 else 4
            chunks = [" ".join(words[i:i + k]) for i in range(0, len(words), k)]
            idx = min(len(chunks) - 1, int((t - b["t0"]) / max(1e-3, b["t1"] - b["t0"]) * len(chunks)))
            return chunks[idx]
    return ""


def _item_image(path, kind):
    im = Image.open(path).convert("RGBA")
    k = min((SPRITE_H if kind == "sprite" else PROP_H) / im.height, MAXW / im.width)
    return im.resize((max(8, int(im.width * k)), max(8, int(im.height * k))), Image.LANCZOS)


def _keys(shots):
    keys = []
    zs = (1.02, 1.12, 0.98)
    for i, s in enumerate(shots):
        dur = max(0.2, s["t1"] - s["t0"])
        if s["slot"] is not None and s["kind"] in ("sprite", "prop"):
            wx, wy = SLOTS[s["slot"]]; tx, ty = wx, wy - 250; z = zs[i % 3]
        elif s["kind"] in ("plate_day", "plate_night"):
            tx, ty, z = PW / 2, PH / 2 - 100, 0.86
        elif s["kind"] == "cta":
            tx, ty, z = PW / 2, PH / 2, 0.82
        else:
            tx, ty, z = (keys[-1][2], keys[-1][3], keys[-1][1]) if keys else (PW / 2, PH / 2, 1.0)
            keys.append((s["t0"], z, tx, ty)); keys.append((s["t0"] + 0.72 * dur, z + 0.12, tx, ty)); continue
        keys.append((s["t0"], z, tx, ty))
        if dur > 0.8: keys.append((s["t0"] + 0.72 * dur, z + 0.22, tx, ty))      # push-in while the shot plays, then travel on
    out, last = [], -1.0
    for k in sorted(keys):
        if k[0] > last + 0.05: out.append(k); last = k[0]
    return out


def _cam(keys, t):
    a = b = keys[0]; u = 0.0
    if t >= keys[-1][0]: a = b = keys[-1]
    elif t > keys[0][0]:
        for i in range(len(keys) - 1):
            if keys[i][0] <= t <= keys[i + 1][0]:
                a, b = keys[i], keys[i + 1]; u = ease_io((t - a[0]) / max(1e-4, b[0] - a[0])); break
    z, cx, cy = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u)
    return z * (1 + 0.012 * math.sin(t * 0.35)), cx + 7 * math.sin(t * 0.27), cy + 7 * math.cos(t * 0.21)


def _view(plate, z, cx, cy):
    z = max(W / PW, z); cw, ch = W / z, H / z
    cx = min(max(cx, cw / 2), PW - cw / 2); cy = min(max(cy, ch / 2), PH - ch / 2)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return plate.transform((W, H), Image.Transform.EXTENT, box, resample=Image.Resampling.BICUBIC), box, z


def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=pv._log):
    os.makedirs(work, exist_ok=True)
    D = story["D"]; shots = story["shots"]; nfr = int(round(D * FPS)); beats = story.get("beats") or []
    bed = pv._bed(D, [s["t0"] for s in shots[1:]], os.path.join(work, "bed.wav"))
    pl = story.get("plates") or {}
    day = _cover(Image.open(pl["day"])) if pl.get("day") and os.path.exists(pl["day"]) else _plate_fallback(False)
    night = _cover(Image.open(pl["night"])) if pl.get("night") and os.path.exists(pl["night"]) else None
    n_a = n_b = None
    if night is not None:
        ns = [s for s in shots if s["kind"] == "plate_night"]
        n_a = ns[0]["t0"] if ns else None
        nb = [s for s in shots if s["beat"] >= 5 and s["t0"] > (n_a or 0)]
        n_b = nb[0]["t0"] if nb else D
        if n_a is None: night = None
    items = []
    for i, s in enumerate(shots):
        if s["kind"] in ("sprite", "prop") and s.get("img") and os.path.exists(s["img"]) and s["slot"] is not None:
            nxt = shots[min(i + 2, len(shots) - 1)]
            items.append({"s": s, "im": _item_image(s["img"], s["kind"]), "t0": s["t0"], "tend": max(nxt["t1"], s["t1"] + 0.5) if i + 2 < len(shots) else D})
    keys = _keys(shots); font = pv._font(56); vig = pv._vignette()
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"]
    if voice_wav:
        cmd += ["-i", str(voice_wav), "-i", bed, "-filter_complex",
                "[1:a]aresample=44100[v];[2:a]volume=0.62[b];[v][b]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-i", bed, "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", "%.3f" % D, "-movflags", "+faststart", out_mp4]
    log("  map 2.5D style 1: %d frames, %d shots, %d items, %.1f s" % (nfr, len(shots), len(items), D))
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cur = 0
    try:
        for fi in range(nfr):
            t = fi / FPS
            while cur + 1 < len(shots) and t >= shots[cur + 1]["t0"] - 1e-6: cur += 1
            sh = shots[cur]; loc = t - sh["t0"]
            z, cx, cy = _cam(keys, t)
            if sh["tense"] and loc < 0.4:                                   # camera punch on conflict shots
                cx += 14 * math.sin(t * 95) * (1 - loc / 0.4); cy += 10 * math.cos(t * 83) * (1 - loc / 0.4)
            fr, box, zz = _view(day, z, cx, cy)
            if night is not None:
                w = smooth((t - n_a) / 0.6) * smooth((n_b - t) / 0.6)
                if w > 0.01: fr = Image.blend(fr, _view(night, z, cx, cy)[0], w)
            canvas = fr.convert("RGBA")
            for it in items:
                if t < it["t0"] or t > it["tend"]: continue
                l = t - it["t0"]; s = it["s"]; sid = s["slot"]
                pop = ease_back(l / 0.32); fade = clamp01((it["tend"] - t) / 0.3)
                if pop <= 0.02 or fade <= 0: continue
                dx, dy = 1.5 * math.sin(t * 1.1 + sid * 1.7), 3.0 * math.sin(t * 2.2 + sid * 1.7)
                rot = 1.2 * math.sin(t * 1.6 + sid * 0.85); sc = 1.0 + 0.015 * math.sin(t * 2.2 + sid * 1.7 + 0.8)
                hop = 70 * math.sin(math.pi * clamp01(l / 0.5)) if s["kind"] == "sprite" else 0.0
                im = it["im"]; k = zz * pop * sc
                w_, h_ = max(2, int(im.width * k)), max(2, int(im.height * k))
                spr = im.resize((w_, h_), Image.BILINEAR)
                if abs(rot) > 0.05: spr = spr.rotate(rot, resample=Image.BICUBIC, expand=True)
                if fade < 1.0: spr.putalpha(spr.getchannel("A").point(lambda v: int(v * fade)))
                wx, wy = SLOTS[sid]; sx = (wx - box[0]) * zz + dx * zz; sy = (wy - box[1]) * zz + dy * zz - hop
                sh_ = Image.new("RGBA", (int(w_ * 1.1), max(8, int(h_ * 0.14))), (0, 0, 0, 0))
                ImageDraw.Draw(sh_).ellipse([0, 0, sh_.width - 1, sh_.height - 1], fill=(0, 0, 0, int(70 * fade)))
                _comp(canvas, sh_, int(sx - sh_.width / 2), int(wy * 0 + (wy - box[1]) * zz - sh_.height / 2))
                _comp(canvas, spr, int(sx - spr.width / 2), int(sy - spr.height))
                _pill(canvas, s["text"], sx, sy - spr.height - 46, l, min(2.4, it["tend"] - it["t0"]), s["color"], font)
            if sh["kind"] in ("plate_day", "plate_night", "cta"):
                _pill(canvas, sh["text"], W / 2, H * 0.30, loc, max(0.6, sh["t1"] - sh["t0"]) + 0.2, sh["color"], font)
            cap = _caption_at(beats, t)
            if cap: _caption(canvas, cap, pv.FONT_PATH)
            fr = ImageChops.multiply(canvas.convert("RGB"), vig)
            p.stdin.write(fr.tobytes())
        p.stdin.close(); rc = p.wait()
    except BrokenPipeError:
        rc = p.wait()
    if rc != 0 or not os.path.exists(out_mp4):
        raise RuntimeError("ffmpeg failed while encoding the map 2.5D video (code %s)" % rc)
    return out_mp4


def install():
    pv.attach = attach
    pv.make_story = make_story
    pv.render_video = render_video
