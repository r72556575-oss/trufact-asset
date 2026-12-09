"""Vintage 3D collage explainer engine for TruFact (owner's order 2026-12-09: use the uploaded skill
VINTAGE_3D_COLLAGE_SKILL.md for every video; the Klickpin reference look is the base).

Skill pipeline implemented here:
  * 12 shots in a fixed arc: character setting / paper card / prop with warning marker / paper card / character with a thought box /
    paper card / skeptic character with a speech bubble / paper card / 3 evolution props / modern payoff with glowing UI cards
  * character shots are TRUE 3D layers: an empty background plate (person removed by the image model), the character cut out on a
    green screen (cream paper-cutout border + drop shadow that shifts with the camera), floating dust between them; the
    character zooms 1.00 -> 1.27 while the plate zooms only 1.00 -> 1.05 with a light blur, with counter-drift parallax
  * kinetic serif paper cards (word by word) on newsprint / lined paper, CRT scanlines (every 3rd row -11 %), vignette, grain
Plugs into photo_video.py (same entry points); photo_video loads this module at its end.
"""
import os, re, io, math, json, base64, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import photo_video as pv
import cutout_fx as fx

W, H, FPS = pv.W, pv.H, pv.FPS

SCENE_STYLE = ("Vintage black-and-white or sepia illustration, old photograph look, painterly, vertical 9:16 portrait composition, "
               "soft film grain, moody light, no text, no captions, no watermark, no logo. The main person is the clear centre of the "
               "picture, shown from the knees up, facing the camera at a slight angle. ")
OBJ_STYLE = ("ONE single main object (or a pair of hands holding it) in the centre of the picture, realistic, soft studio light, "
             "isolated on a perfectly plain flat off-white paper background, nothing else in the picture, wide empty margins around it, "
             "vertical 9:16, no text, no watermark, no logo. ")
PLATE_PROMPT = ("Edit this picture: remove every person completely and fill the empty space with the natural continuation of the "
                "background (same place, same light, same old-time look). The result must contain NO human figure at all, not even a "
                "faint silhouette or shadow of one. Keep the vertical 9:16 framing. No text.")
CUT_PROMPT = ("Keep ONLY the main foreground person of this picture: exactly the same face, clothes, pose and proportions, the whole "
              "figure from head to the bottom edge of the picture. Remove everything else and put the person on a PERFECTLY FLAT SOLID "
              "PURE GREEN (#00FF00) background, no ground, no shadow, no text. Vertical 9:16.")

# the fixed 12-shot arc (the story writer in generate.py is told the same order)
ARC = ["char", "card", "prop", "card", "char", "card", "char", "card", "prop", "prop", "prop", "prop"]
ARC_BEATS = [1, 1, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7]
SAME_FACE = {0, 4}                       # shots that show the main character (the skeptic, shot 6, is a different person)

SERIF_CANDS = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
               "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"]
SERIF = next((p for p in SERIF_CANDS if os.path.exists(p)), None)


def _font(n):
    return ImageFont.truetype(SERIF, int(n)) if SERIF else ImageFont.load_default()


def kind_of(i):
    return ARC[i] if 0 <= i < len(ARC) else ("prop" if i % 2 else "char")


def _num(path):
    m = re.search(r"(?:shot|cut|plate)(\d+)", os.path.basename(str(path or "")))
    return int(m.group(1)) if m else 0


# ---------------------------------------------------------------------------------------------------- image makers
def _gen(generate, body, log, tag):
    for model in dict.fromkeys([getattr(generate, "IMG_MODEL", "gemini-2.5-flash-image"), "gemini-2.5-flash-image"]):
        try:
            data, _ = generate.inline_of(generate.gemini(model, body, tries=2))
            if data:
                return data
            log("    %s: empty answer from %s" % (tag, model))
        except Exception as e:
            log("    %s failed on %s: %s" % (tag, model, str(e)[:110]))
    return None


def _ai_image_ref(generate, prompt, path, log):
    i = _num(path); k = kind_of(i)
    if k == "card":
        return False
    if k == "prop":
        parts = [{"text": OBJ_STYLE + prompt}]
    elif i in SAME_FACE:
        parts = fx.parts_with_ref(SCENE_STYLE + prompt)
    else:
        parts = [{"text": SCENE_STYLE + "A different person from the main character. " + prompt}]
    body = {"contents": [{"parts": parts}], "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    data = _gen(generate, body, log, "AI image %d" % i)
    return bool(data and pv._save_portrait(Image.open(io.BytesIO(data)), path))


_orig_commons = pv._commons_image


def _commons_ref(query, path, used, log):
    return None                          # owner rule: every picture is generated


def _b64_of(path, side=900):
    im = Image.open(path).convert("RGB"); k = side / max(im.size)
    if k < 1:
        im = im.resize((int(im.size[0] * k), int(im.size[1] * k)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode()


def make_layers(generate, shots, out_dir, log):
    """3D layer separation for every character shot: empty background plate + green-screen cutout of the character"""
    n = 0
    for sh in shots:
        if sh.get("kind") != "char" or not sh.get("img") or not generate:
            continue
        i = _num(sh["img"])
        pp = os.path.join(out_dir, "plate%02d.jpg" % i); cp = os.path.join(out_dir, "cut%02d.png" % i)
        if os.path.exists(pp) and os.path.exists(cp):
            sh["plate"], sh["cut"] = pp, cp; n += 1; continue
        try:
            b64 = _b64_of(sh["img"])
            img_part = {"inline_data": {"mime_type": "image/jpeg", "data": b64}}
            cfg = {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}
            d1 = _gen(generate, {"contents": [{"parts": [{"text": PLATE_PROMPT}, img_part]}], "generationConfig": cfg}, log, "plate %d" % i)
            d2 = _gen(generate, {"contents": [{"parts": [{"text": CUT_PROMPT}, img_part]}], "generationConfig": cfg}, log, "cutout %d" % i)
            cut = fx.key_out_green(Image.open(io.BytesIO(d2))) if d2 else None
            if d1 and cut is not None and pv._save_portrait(Image.open(io.BytesIO(d1)), pp):
                cut.save(cp, "PNG"); sh["plate"], sh["cut"] = pp, cp; n += 1
                log("    3D layers %d ok (empty plate + character cutout)" % i)
            else:
                log("    3D layers %d incomplete, this shot stays a single picture" % i)
        except Exception as e:
            log("    3D layers %d failed (ignored): %s" % (i, str(e)[:100]))
    return n


_orig_attach = pv.attach


def attach(s, out_dir, log=pv._log):
    for i, sh in enumerate(s.get("shots") or []):
        sh["idx"] = i; sh["kind"] = kind_of(i); sh["beat"] = ARC_BEATS[i] if i < len(ARC_BEATS) else sh.get("beat", 7)
        sh["real"] = False; sh["query"] = ""
        if sh["kind"] == "card":
            sh["prompt"] = ""
    return _orig_attach(s, out_dir, log)


# --------------------------------------------------------------------------------------------------- picture helpers
def _cover(path):
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        im = Image.new("RGB", (W, H), (30, 26, 22))
    iw, ih = im.size; k = max(W / iw, H / ih)
    return im.resize((max(W, math.ceil(iw * k)), max(H, math.ceil(ih * k))), Image.LANCZOS)


def _grade(im):
    a = np.asarray(im).astype(np.float32)
    g = (a[..., 0] * 0.30 + a[..., 1] * 0.59 + a[..., 2] * 0.11)
    g = np.clip((g - 128) * 1.08 + 128 + 4, 0, 255)
    sep = np.stack([g * 1.06, g * 0.97, g * 0.82], -1)
    return Image.fromarray(np.clip(sep * 0.88 + a * 0.108, 0, 255).astype(np.uint8), "RGB")


def _paper(kind="news", seed=3):
    rng = np.random.default_rng(seed + (7 if kind == "lined" else 0))
    low = rng.normal(0, 1, (H // 48 + 2, W // 48 + 2)).astype(np.float32)
    low = np.asarray(Image.fromarray(((low * 20) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) - 128
    fine = rng.normal(0, 1, (H, W)).astype(np.float32)
    base = np.array([240, 232, 214] if kind == "news" else [214, 214, 211], np.float32)
    a = base[None, None, :] + (low * 0.14 + fine * 2.4)[..., None]
    if kind == "lined":
        for y in range(220, H, 78):
            a[y:y + 2, :, :] -= np.array([34, 30, 20], np.float32)
        a[:, 150:153, :] -= np.array([10, 40, 60], np.float32)       # margin line
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")


def key_object(path):
    """object on a plain off-white background -> RGBA cutout (frame-sized) or None"""
    try:
        from scipy import ndimage as ndi
        im = Image.open(path).convert("RGB")
        a = np.asarray(im).astype(np.float32); h, w, _ = a.shape
        border = np.concatenate([a[:14].reshape(-1, 3), a[-14:].reshape(-1, 3), a[:, :14].reshape(-1, 3), a[:, -14:].reshape(-1, 3)])
        bg = np.median(border, 0)
        if border.std(0).max() > 26 or bg.mean() < 140:
            return None
        d = np.sqrt(((a - bg) ** 2).sum(2)); m = d > 30
        lab, n = ndi.label(m)
        if n == 0:
            return None
        sizes = ndi.sum(m, lab, range(1, n + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s > 0.003 * h * w]
        if not keep:
            return None
        m2 = ndi.binary_fill_holes(np.isin(lab, keep))
        if m2.mean() < 0.02 or m2.mean() > 0.75:
            return None
        m2 = ndi.binary_erosion(m2, iterations=2)
        al = ndi.gaussian_filter(m2.astype(np.float32), 1.3)
        out = Image.fromarray(np.dstack([a, al * 255]).clip(0, 255).astype(np.uint8), "RGBA")
        bb = out.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        if not bb:
            return None
        out = out.crop(bb); k = min(0.58 * H / out.size[1], 0.82 * W / out.size[0])
        return out.resize((max(8, int(out.size[0] * k)), max(8, int(out.size[1] * k))), Image.LANCZOS)
    except Exception as e:
        print("key_object failed:", str(e)[:120], flush=True)
        return None


def _soft_shadow(obj, blur=22, strength=0.42):
    al = obj.getchannel("A"); pad = 60
    sh = Image.new("L", (obj.size[0] + 2 * pad, obj.size[1] + 2 * pad), 0); sh.paste(al, (pad, pad))
    return sh.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * strength))


def char_sprite(cut_path):
    """character cutout with a 4 px cream paper-cutout border -> (RGBA sprite, shadow mask) sized for the frame"""
    cut = Image.open(cut_path).convert("RGBA")
    k = min(0.80 * H / cut.size[1], 0.96 * W / cut.size[0])
    cut = cut.resize((max(8, int(cut.size[0] * k)), max(8, int(cut.size[1] * k))), Image.LANCZOS)
    pad = 14; cv = (cut.size[0] + 2 * pad, cut.size[1] + 2 * pad)
    al = Image.new("L", cv, 0); al.paste(cut.getchannel("A"), (pad, pad))
    border = al.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(0.8))
    lay = Image.new("RGBA", cv, (244, 236, 214, 0)); lay.putalpha(border)
    body = Image.new("RGBA", cv, (0, 0, 0, 0)); body.paste(cut, (pad, pad), cut)
    sprite = Image.alpha_composite(lay, body)
    return sprite, sprite.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.55))


# ---------------------------------------------------------------------------------------------------------- text
def _wrap(text, size, maxw):
    f = _font(size); d = ImageDraw.Draw(Image.new("L", (10, 10)))
    lines, cur = [], ""
    for w_ in text.split():
        t = (cur + " " + w_).strip()
        if cur and d.textlength(t, font=f) > maxw:
            lines.append(cur); cur = w_
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines, f


def _caption(text, dark, size=58, maxw=820):
    text = (text or "").strip()
    if not text:
        return None
    lines, f = _wrap(text, size, maxw); lh = int(size * 1.28); pad = 30
    d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
    cw = int(max(d0.textlength(l, font=f) for l in lines)) + 2 * pad; ch = lh * len(lines) + 2 * pad
    lay = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    col = (38, 34, 32, 255) if dark else (246, 242, 232, 255)
    for i, l in enumerate(lines):
        x = (cw - d.textlength(l, font=f)) / 2; y = pad + i * lh
        if not dark:
            sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((x + 2, y + 3), l, font=f, fill=(0, 0, 0, 200))
            lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(4))); d = ImageDraw.Draw(lay)
        d.text((x, y), l, font=f, fill=col)
    return lay


def _card_words(text):
    """kinetic paper card: one RGBA picture per word + its position on the card"""
    text = (text or "").strip() or "..."
    n = len(text.split()); size = 112 if n <= 2 else (92 if n <= 4 else 76)
    lines, f = _wrap(text, size, 880); lh = int(size * 1.35)
    d0 = ImageDraw.Draw(Image.new("L", (10, 10))); words = []
    y0 = H * 0.46 - lh * len(lines) / 2
    for li, l in enumerate(lines):
        ws = l.split(); sp = d0.textlength(" ", font=f)
        tot = sum(d0.textlength(w_, font=f) for w_ in ws) + sp * (len(ws) - 1); x = W / 2 - tot / 2
        for w_ in ws:
            tw = int(d0.textlength(w_, font=f)) + 24
            lay = Image.new("RGBA", (tw, lh + 20), (0, 0, 0, 0)); ImageDraw.Draw(lay).text((12, 6), w_, font=f, fill=(36, 31, 28, 255))
            words.append((lay, int(x - 12), int(y0 + li * lh))); x += d0.textlength(w_, font=f) + sp
    return words


# ------------------------------------------------------------------------------------------------------- overlays
_SCAN = None; _VIG = None; _PAPERS = {}; _DUST = None


def _init():
    global _SCAN, _VIG, _DUST
    fx._init()
    if _SCAN is None:
        s = np.ones((H, W, 1), np.float32); s[::3] = 0.89                 # skill: every 3rd row darkened ~11 %
        _SCAN = s; _VIG = np.asarray(pv._vignette()).astype(np.float32) / 255.0
        _PAPERS["news"] = _paper("news"); _PAPERS["lined"] = _paper("lined")
        r = np.random.default_rng(11)
        _DUST = [(r.uniform(0, W), r.uniform(0, H), r.uniform(2.5, 7), r.uniform(0.2, 0.9), r.uniform(8, 26), r.uniform(0, 6.28)) for _ in range(46)]


def _post(fr, t, fi, paper):
    a = np.asarray(fr).astype(np.float32)
    g = np.repeat(np.repeat(fx._GRAIN[fi % 6], 2, axis=0), 2, axis=1)[:H, :W]
    flick = 1.0 + 0.012 * math.sin(t * 29.0) + 0.008 * math.sin(t * 13.0 + 2)
    v = (0.58 + 0.42 * _VIG) if not paper else (0.92 + 0.08 * _VIG)
    a = (a * flick * v + g * (0.55 if paper else 0.9)) * _SCAN
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")


def _ease(p):
    p = min(1.0, max(0.0, p)); return p * p * (3 - 2 * p)


def _out(p):
    p = min(1.0, max(0.0, p)); return 1 - (1 - p) ** 3


def _back(q):
    q = min(1.0, max(0.0, q)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2


def _dust(fr, t, dark_bg):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for (x, y, r, a, sp, ph) in _DUST:
        xx = (x + math.sin(t * 0.35 + ph) * 38) % W; yy = (y - t * sp) % H
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(255, 244, 214, int(70 * a)))
    ov = ov.filter(ImageFilter.GaussianBlur(1.6))
    fr.paste(ov.convert("RGB"), (0, 0), ov.getchannel("A"))


FOCI = [(0.5, 0.42), (0.30, 0.58), (0.68, 0.50), (0.50, 0.30)]


def _scene_frame(base, loc, segdur, k, t):
    """single-picture fallback (also used when 3D layers are missing): smooth push-in"""
    p = _ease(loc / max(segdur, 0.2)); z0, z1 = (1.02, 1.18) if k % 2 == 0 else (1.18, 1.03)
    z = z0 + (z1 - z0) * p
    bw, bh = base.size[0] / z, base.size[1] / z; fxp, fyp = FOCI[k % 4]
    x0 = (base.size[0] - bw) * fxp; y0 = (base.size[1] - bh) * fyp
    return base.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))


def _char_frame(plate, sprite, shadow, loc, segdur, k, t):
    """true 3D: slow blurred empty plate, fast character, counter-drift, dust in between"""
    p = _ease(loc / max(segdur, 0.2)); dr = 1 if k % 2 == 0 else -1
    zb = 1.0 + 0.05 * p; zf = 1.0 + 0.27 * p
    bw, bh = plate.size[0] / zb, plate.size[1] / zb
    x0 = (plate.size[0] - bw) / 2 - dr * 14 * p; y0 = (plate.size[1] - bh) / 2
    x0 = max(0.0, min(plate.size[0] - bw, x0))
    fr = plate.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))
    _dust(fr, t, True)
    sw, sh = sprite.size; fxp = W / 2 + dr * 26 * p; fyp = H - sh - 36 + 0.20 * sh          # face point stays fixed while the body grows
    s = zf; nw, nh = int(sw * s), int(sh * s)
    sp = sprite.resize((nw, nh), Image.BICUBIC)
    left = int(fxp - nw / 2); top = int(fyp - 0.20 * nh)
    off = 16 + (zf - 1) * 70                                                              # drop shadow shifts with the camera
    shd = shadow.resize((nw, nh), Image.BILINEAR)
    fr.paste((22, 16, 12), (left + int(off * dr * -0.6), top + int(off)), shd)
    fr.paste(sp.convert("RGB"), (left, top), sp.getchannel("A"))
    return fr, (fxp, fyp)


def _rrect(d, box, r, fill, outline, w=5):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=w)


def _thought_box(fr, icon, loc, anchor, t):
    q = (loc - 0.55) / 0.5
    if q <= 0:
        return
    e = _back(q); s = max(0.05, e)
    bw = 380; box = Image.new("RGBA", (bw + 120, bw + 220), (0, 0, 0, 0)); d = ImageDraw.Draw(box)
    d.ellipse((30, bw + 130, 54, bw + 154), fill=(244, 236, 214, 255), outline=(60, 44, 30, 255), width=4)
    d.ellipse((70, bw + 80, 110, bw + 120), fill=(244, 236, 214, 255), outline=(60, 44, 30, 255), width=4)
    _rrect(d, (50, 10, bw + 50, bw + 10), 38, (244, 236, 214, 255), (60, 44, 30, 255), 7)
    _rrect(d, (68, 28, bw + 32, bw -8), 28, None, (150, 120, 80, 255), 3)
    if icon is not None:
        k = min((bw - 90) / icon.size[0], (bw - 90) / icon.size[1]); ic = icon.resize((max(4, int(icon.size[0] * k)), max(4, int(icon.size[1] * k))), Image.LANCZOS)
        box.paste(ic, (50 + (bw - ic.size[0]) // 2, 10 + (bw - ic.size[1]) // 2), ic)
    else:
        d.text((bw // 2 - 20, bw // 2 - 70), "?", font=_font(190), fill=(60, 44, 30, 255))
    box = box.resize((int(box.size[0] * s), int(box.size[1] * s)), Image.BICUBIC).rotate(math.sin(t * 1.6) * 3, resample=Image.BICUBIC, expand=True)
    box.putalpha(box.getchannel("A").point(lambda v, a_=min(1.0, q * 2): int(v * a_)))
    fr.paste(box.convert("RGB"), (int(W * 0.74 - box.size[0] / 2), int(H * 0.15 - box.size[1] / 2 + 8 * math.sin(t * 1.8))), box.getchannel("A"))


def _speech_bubble(fr, text, loc, t):
    q = (loc - 0.5) / 0.45
    if q <= 0 or not text:
        return
    e = max(0.05, _back(q)); size = 50
    lines, f = _wrap(text, size, 600); lh = int(size * 1.3); d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
    bw = int(max(d0.textlength(l, font=f) for l in lines)) + 90; bh = lh * len(lines) + 70
    box = Image.new("RGBA", (bw + 40, bh + 110), (0, 0, 0, 0)); d = ImageDraw.Draw(box)
    d.polygon([(70, bh + 4), (130, bh + 4), (50, bh + 96)], fill=(250, 246, 236, 255), outline=(40, 32, 26, 255))
    _rrect(d, (10, 10, bw + 10, bh + 10), 34, (250, 246, 236, 255), (40, 32, 26, 255), 6)
    d.rectangle((72, bh + 2, 128, bh + 12), fill=(250, 246, 236, 255))
    for i, l in enumerate(lines):
        d.text((10 + (bw - d0.textlength(l, font=f)) / 2, 35 + i * lh), l, font=f, fill=(34, 28, 24, 255))
    box = box.resize((int(box.size[0] * e), int(box.size[1] * e)), Image.BICUBIC)
    box.putalpha(box.getchannel("A").point(lambda v, a_=min(1.0, q * 2): int(v * a_)))
    fr.paste(box.convert("RGB"), (int(W * 0.30 - box.size[0] / 2), int(H * 0.15 + 6 * math.sin(t * 1.7))), box.getchannel("A"))


def _paper_frame(paper, obj, shadow, loc, segdur, k, t, extra=None):
    fr = paper.copy()
    q = loc / 0.55; e = _back(q) if q < 1 else 1.0
    side = (0, -1, 1)[k % 3]
    s = (0.55 + 0.45 * e) * (1.0 + 0.045 * _ease(loc / max(segdur, 0.2)) + 0.007 * math.sin(t * 2.1))
    rot = (-7 + 7 * min(1.0, e)) * (1 if k % 2 == 0 else -1) + 1.4 * math.sin(t * 1.3)
    sx = side * (1 - min(1.0, e)) * 520 + side * 40; sy = (1 - min(1.0, e)) * 360 + 9 * math.sin(t * 1.9 + k)
    cx = W / 2 + sx; cy = H * 0.56 + sy; al = min(1.0, q * 1.8)
    ob = obj.resize((max(4, int(obj.size[0] * s)), max(4, int(obj.size[1] * s))), Image.BILINEAR)
    shd = shadow.resize((max(4, int(shadow.size[0] * s)), max(4, int(shadow.size[1] * s))), Image.BILINEAR)
    ob = ob.rotate(rot, resample=Image.BICUBIC, expand=True); shd = shd.rotate(rot, resample=Image.BICUBIC, expand=True)
    shd = shd.point(lambda v, a_=al: int(v * a_))
    fr.paste((40, 34, 30), (int(cx - shd.size[0] / 2 + 14), int(cy - shd.size[1] / 2 + 26)), shd)
    oa = ob.getchannel("A").point(lambda v, a_=al: int(v * a_))
    fr.paste(ob.convert("RGB"), (int(cx - ob.size[0] / 2), int(cy - ob.size[1] / 2)), oa)
    if extra == "glow":                                                     # modern payoff: glowing UI cards popping out in front, in Z-space
        _ui_cards(fr, loc, t, cx, cy)
    if extra == "mark" and loc > 0.5:                                       # warning marker on the problem prop
        pul = 0.5 + 0.5 * math.sin(t * 6.0); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        rx, ry = ob.size[0] / 2 * 0.62, ob.size[1] / 2 * 0.62; a_ = int(min(1.0, (loc - 0.5) / 0.25) * (140 + 100 * pul))
        for w_ in (9, 5):
            d.ellipse((cx - rx - 14 * pul, cy - ry - 14 * pul, cx + rx + 14 * pul, cy + ry + 14 * pul), outline=(190, 30, 24, a_), width=w_)
        tx, ty = cx + rx * 0.9, cy - ry * 1.05
        d.polygon([(tx, ty - 64), (tx - 56, ty + 36), (tx + 56, ty + 36)], fill=(214, 40, 30, a_), outline=(80, 10, 8, a_))
        d.text((tx - 12, ty - 22), "!", font=_font(60), fill=(255, 255, 255, a_))
        fr.paste(ov.convert("RGB"), (0, 0), ov.getchannel("A"))
    return fr


def _ui_cards(fr, loc, t, cx, cy):
    specs = [(-250, -420, -9, 340, 170), (270, -60, 8, 320, 160), (-230, 420, 6, 360, 170)]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for i, (dx, dy, rot, cw, ch) in enumerate(specs):
        q = (loc - 0.4 - 0.18 * i) / 0.45
        if q <= 0:
            continue
        e = max(0.05, _back(q)); c = Image.new("RGBA", (cw + 80, ch + 80), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
        d.rounded_rectangle((40, 40, cw + 40, ch + 40), 26, fill=(196, 238, 255, 255), outline=(255, 255, 255, 255), width=5)
        d.rounded_rectangle((70, 72, 70 + cw * 0.5, 96), 10, fill=(40, 120, 180, 255)); d.rounded_rectangle((70, 112, 70 + cw * 0.78, 130), 8, fill=(255, 255, 255, 255))
        glow = c.getchannel("A").filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.9))
        g = Image.new("RGBA", c.size, (90, 200, 255, 0)); g.putalpha(glow); c = Image.alpha_composite(g, c)
        c = c.resize((int(c.size[0] * e), int(c.size[1] * e)), Image.BICUBIC).rotate(rot + 4 * math.sin(t * 1.5 + i), resample=Image.BICUBIC, expand=True)
        ov.paste(c, (int(cx + dx - c.size[0] / 2), int(cy + dy - c.size[1] / 2 + 10 * math.sin(t * 1.8 + i))), c)
    fr.paste(ov.convert("RGB"), (0, 0), ov.getchannel("A"))


def _paste_caption(fr, cap, loc, cy, rise=14):
    if cap is None or loc < 0.12:
        return
    q = min(1.0, (loc - 0.12) / 0.3); e = 1 - (1 - q) ** 3
    L = cap.copy(); L.putalpha(L.getchannel("A").point(lambda v, e_=e: int(v * e_)))
    fr.paste(L.convert("RGB"), (int(W / 2 - L.size[0] / 2), int(cy - L.size[1] / 2 + (1 - e) * rise)), L.getchannel("A"))


def _card_frame(paper, words, loc):
    fr = paper.copy()
    for i, (lay, x, y) in enumerate(words):
        q = (loc - 0.1 - 0.17 * i) / 0.32
        if q <= 0:
            continue
        e = _out(q); L = lay.copy(); L.putalpha(L.getchannel("A").point(lambda v, e_=e: int(v * e_)))
        fr.paste(L.convert("RGB"), (x, int(y + (1 - e) * 26)), L.getchannel("A"))
    return fr


# --------------------------------------------------------------------------------------------------------- story
def make_story(script, starts, speech, total, brand="TruFact"):
    """timeline: every beat of the narration gets its shots (1-2); the last (comment) beat is a text-only paper card"""
    n = len(starts); by = {}; shots_in = script.get("shots") or []
    for sh in shots_in:
        try: b = int(sh.get("beat", 1)) - 1
        except Exception: b = 0
        by.setdefault(min(max(b, 0), max(n - 2, 0)), []).append(sh)
    icon_img = None
    for sh in shots_in:
        if sh.get("kind") == "prop" and sh.get("img") and sh.get("src") == "ai":
            icon_img = sh["img"]; break
    tl, prev = [], None
    for b in range(n):
        t0 = starts[b]; t1 = starts[b + 1] if b + 1 < n else total
        if b == n - 1:
            group = [{"kind": "card", "text": "Your Answer?", "idx": 99}]
        else:
            group = by.get(b) or ([dict(prev, text="")] if prev else [{"kind": "card", "text": "", "idx": 98}])
        step = (t1 - t0) / len(group)
        for j, sh in enumerate(group):
            tl.append({"t0": t0 + j * step, "t1": t0 + (j + 1) * step, "img": sh.get("img"), "plate": sh.get("plate"), "cut": sh.get("cut"),
                       "kind": sh.get("kind", "prop"), "idx": sh.get("idx", 0), "text": str(sh.get("text") or "").strip()[:60], "icon": icon_img})
        prev = group[-1]
    tl[0]["t0"] = 0.0; tl[-1]["t1"] = total
    return {"D": float(total), "shots": tl, "brand": brand, "fps": FPS, "style": "vintage-3d-collage"}


def _segments(shots):
    """cuts: only props (and single-picture fallbacks) are split to keep a cut every ~2 s; characters and cards keep one smooth move"""
    segs = []; k = 0
    for si, sh in enumerate(shots):
        d = sh["t1"] - sh["t0"]
        split = sh.get("kind") == "prop" or (sh.get("kind") == "char" and not (sh.get("plate") and sh.get("cut")))
        n = 1 if (not split or d <= 2.9) else max(2, int(round(d / 2.1)))
        for j in range(n):
            segs.append({"t0": sh["t0"] + d * j / n, "t1": sh["t0"] + d * (j + 1) / n, "si": si, "first": j == 0, "k": k}); k += 1
    segs[0]["t0"] = 0.0; segs[-1]["t1"] = shots[-1]["t1"]
    return segs


# -------------------------------------------------------------------------------------------------------- render
def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=pv._log):
    _init()
    os.makedirs(work, exist_ok=True)
    json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False)
    D = story["D"]; shots = story["shots"]; nfr = int(round(D * FPS))
    segs = _segments(shots); cuts = [s["t0"] for s in segs[1:]]
    bed = pv._bed(D, cuts, os.path.join(work, "bed.wav"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"]
    if voice_wav:
        cmd += ["-i", str(voice_wav), "-i", bed, "-filter_complex",
                "[1:a]aresample=44100[v];[2:a]volume=0.62[b];[v][b]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-i", bed, "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", "%.3f" % D, "-movflags", "+faststart", out_mp4]
    kinds = [s.get("kind") for s in shots]
    log("  3D collage: %d frames, %d shots %s, %d segments, %.1f s" % (nfr, len(shots), kinds, len(segs), D))
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}; cur = -1; seg = None; mode = "scene"; cardn = 0
    ctx = {}
    try:
        for fi in range(nfr):
            t = fi / FPS
            ci = cur
            while ci + 1 < len(segs) and t >= segs[ci + 1]["t0"] - 1e-6 or ci < 0:
                ci += 1
            if ci != cur:
                cur = ci; seg = segs[cur]; sh = shots[seg["si"]]; kind = sh.get("kind", "prop"); mode = "scene"; ctx = {}
                if kind == "card":
                    mode = "card"; cardn += 1
                    ctx["paper"] = _PAPERS["news" if cardn % 2 else "lined"]; ctx["words"] = _card_words(sh.get("text"))
                elif kind == "char" and sh.get("plate") and sh.get("cut") and os.path.exists(sh["plate"]) and os.path.exists(sh["cut"]):
                    key = ("c", sh["plate"], sh["cut"])
                    if key not in cache:
                        pl = _grade(_cover(sh["plate"])).filter(ImageFilter.GaussianBlur(3))
                        spr, shd = char_sprite(sh["cut"]); sprg = _grade(spr.convert("RGB")); sprg = Image.merge("RGBA", (*sprg.split(), spr.getchannel("A")))
                        cache[key] = (pl, sprg, shd)
                    ctx["plate"], ctx["sprite"], ctx["shadow"] = cache[key]; mode = "char"
                    ctx["icon"] = None
                    if sh.get("idx") == 4 and sh.get("icon"):
                        ctx["icon"] = key_object(sh["icon"])
                    ctx["bubble"] = sh.get("text") if sh.get("idx") == 6 else ""
                elif kind in ("prop", "char") and sh.get("img"):
                    o = key_object(sh["img"]) if kind == "prop" else None
                    if o is not None:
                        mode = "prop"; ctx["obj"] = o; ctx["shadow"] = _soft_shadow(o); ctx["paper"] = _PAPERS["news"]
                        ctx["extra"] = "mark" if sh.get("idx") == 2 else ("glow" if sh.get("idx") == 11 else None)
                if mode == "scene":
                    key = ("s", sh.get("img"))
                    if key not in cache:
                        if len(cache) > 6: cache.clear()
                        cache[key] = _grade(_cover(sh.get("img") or ""))
                    ctx["base"] = cache[key]
                txt = sh.get("text") if seg["first"] else ""
                if mode == "char" or mode == "card":
                    ctx["cap"] = None if (mode == "card" or sh.get("idx") == 6) else _caption(txt, False, size=56); ctx["capy"] = H * 0.12
                else:
                    ctx["cap"] = _caption(txt, mode == "prop", size=58)
                    ctx["capy"] = H * (0.17 if mode == "prop" else (0.30 if seg["k"] % 2 == 0 else 0.76))
            loc = t - seg["t0"]; sd = max(0.2, seg["t1"] - seg["t0"])
            if mode == "card":
                fr = _card_frame(ctx["paper"], ctx["words"], loc)
            elif mode == "char":
                fr, anchor = _char_frame(ctx["plate"], ctx["sprite"], ctx["shadow"], loc, sd, seg["k"], t)
                if shots[seg["si"]].get("idx") == 4:
                    _thought_box(fr, ctx["icon"], loc, anchor, t)
                if ctx.get("bubble"):
                    _speech_bubble(fr, ctx["bubble"], loc, t)
            elif mode == "prop":
                fr = _paper_frame(ctx["paper"], ctx["obj"], ctx["shadow"], loc, sd, seg["k"], t, ctx.get("extra"))
            else:
                fr = _scene_frame(ctx["base"], loc, sd, seg["k"], t)
            if ctx.get("cap") is not None:
                _paste_caption(fr, ctx["cap"], loc, ctx["capy"])
            fr = _post(fr, t, fi, mode in ("card", "prop"))
            p.stdin.write(fr.tobytes())
        p.stdin.close(); rc = p.wait()
    except BrokenPipeError:
        rc = p.wait()
    if rc != 0 or not os.path.exists(out_mp4):
        raise RuntimeError("ffmpeg failed while encoding the 3D collage video (code %s)" % rc)
    return out_mp4


def install():
    """swap the older photo-documentary look for the vintage 3D collage style inside photo_video"""
    pv._ai_image = _ai_image_ref
    pv._commons_image = _commons_ref
    pv.attach = attach
    fx.make_cutouts = make_layers                        # runs at the end of attach(): empty plate + green-screen cutout per character shot
    pv.make_story = make_story
    pv.render_video = render_video
    pv.STYLE = SCENE_STYLE
