"""Cutout + animation effects for the TruFact photo-documentary engine (owner feedback 2026-12-08:
"no animation, no PNG with background removed, does not feel like a documentary").

What this adds on top of photo_video.py:
  * make_cutouts(): for each shot an AI image of the main subject on a flat green screen, background removed
    (chroma key with spill clean-up) -> transparent PNG with a white sticker outline and a soft shadow;
  * layer(): per frame the cutout slides/pops in with an overshoot, then floats and breathes (parallax against the
    background, which moves the other way);
  * camera_shake(), post(): documentary feel on every frame (film grain, flicker, drifting dust, light flash on every cut).
Everything is optional and wrapped so that a failure only means "that shot stays a plain photo".
"""
import io, os, math
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

W, H = 1080, 1920
MAX_CUTS = int(os.environ.get("MAX_CUTOUTS", "8"))
REF = {"b64": None}      # reference picture of the main character (first picture of the video): keeps the SAME face in every AI image
FACE_RULE = ("A REFERENCE PHOTO of the main character is attached. Any person who is the main character in the new image MUST be exactly "
             "the same person as in the reference photo: identical face, age, skin tone, hair, facial hair and features - NO face change, "
             "no different look-alike. Take only the identity from the reference, not its background; scene, pose, clothes and camera angle "
             "follow the description. ")


def set_ref(path, log=print):
    """remember a downsized copy of this picture as the face reference for the following AI images"""
    try:
        import base64
        im = Image.open(path).convert("RGB"); k = 768 / max(im.size)
        if k < 1: im = im.resize((int(im.size[0] * k), int(im.size[1] * k)), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, "JPEG", quality=90); REF["b64"] = base64.b64encode(b.getvalue()).decode()
        log("    face reference set from", os.path.basename(path))
    except Exception as e:
        log("    face reference failed (ignored):", str(e)[:80])


def parts_with_ref(text):
    parts = [{"text": (FACE_RULE if REF["b64"] else "") + text}]
    if REF["b64"]:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": REF["b64"]}})
    return parts
GREEN_PROMPT = ("Isolated single main subject of this scene, full figure clearly visible, centred, vivid natural colours, "
                "documentary realism, standing on a PERFECTLY FLAT SOLID PURE GREEN (#00FF00) background, no ground, no shadow, "
                "no text, no watermark, vertical 9:16. Scene: ")


# ------------------------------------------------------------------------------------------------ background removal
def key_out_green(im):
    """RGB image on a green screen -> RGBA cutout (feathered edge, green spill removed). None if there is no green screen."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gd = g - np.maximum(r, b)                                   # how much greener than red/blue
    bg = gd > 45
    if bg.mean() < 0.12 or bg.mean() > 0.97:                    # no green screen / everything green: refuse
        return None
    alpha = np.clip(1.0 - (gd - 18) / 60.0, 0, 1)               # soft edge between 18 and 78
    spill = np.minimum(g, np.maximum(r, b) + 10)                # pull green spill down on edge pixels
    a[..., 1] = np.where(gd > 0, spill, g)
    al = Image.fromarray((alpha * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA"); out.putalpha(al)
    bb = out.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    if not bb:
        return None
    out = out.crop(bb)
    if out.size[0] < 120 or out.size[1] < 200:
        return None
    return out


def sticker(cut, target_h=1150):
    """cutout with white outline + soft shadow baked in, scaled to target height. returns RGBA"""
    k = target_h / cut.size[1]
    cut = cut.resize((max(2, int(cut.size[0] * k)), target_h), Image.LANCZOS)
    if cut.size[0] > 980:
        k = 980 / cut.size[0]; cut = cut.resize((980, max(2, int(cut.size[1] * k))), Image.LANCZOS)
    pad = 60
    canvas = (cut.size[0] + 2 * pad, cut.size[1] + 2 * pad)
    al = Image.new("L", canvas, 0); al.paste(cut.getchannel("A"), (pad, pad))
    outline = al.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(1.5))
    shadow = al.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.75))
    lay = Image.new("RGBA", canvas, (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas, (0, 0, 0, 0)); sh.putalpha(shadow)
    lay = Image.alpha_composite(lay, sh)
    ol = Image.new("RGBA", canvas, (255, 250, 235, 0)); ol.putalpha(outline)
    lay = Image.alpha_composite(lay, ol)
    body = Image.new("RGBA", canvas, (0, 0, 0, 0)); body.paste(cut, (pad, pad), cut)
    return Image.alpha_composite(lay, body)


def make_cutouts(generate, shots, out_dir, log):
    """one transparent PNG per shot (up to MAX_CUTS), made with the Gemini image model on a green screen"""
    n = 0
    for i, sh in enumerate(shots):
        if n >= MAX_CUTS or not generate:
            break
        path = os.path.join(out_dir, "cut%02d.png" % i)
        if os.path.exists(path) and sh.get("cut") == path:
            n += 1; continue
        prompt = str(sh.get("prompt") or sh.get("text") or "")[:500]
        if not prompt:
            continue
        body = {"contents": [{"parts": parts_with_ref(GREEN_PROMPT + prompt)}],
                "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
        try:
            data, _ = generate.inline_of(generate.gemini(getattr(generate, "IMG_MODEL", "gemini-2.5-flash-image"), body, tries=2))
            if not data:
                log("    cutout %d: no image" % i); continue
            cut = key_out_green(Image.open(io.BytesIO(data)))
            if cut is None:
                log("    cutout %d: no clean green screen, skipped" % i); continue
            sticker(cut).save(path, "PNG"); sh["cut"] = path; n += 1
            log("    cutout %d ok" % i)
        except Exception as e:
            log("    cutout %d failed (ignored): %s" % (i, str(e)[:100]))
    return n


# ----------------------------------------------------------------------------------------------------- per-frame fx
def load_cut(path):
    try:
        return Image.open(path).convert("RGBA") if path and os.path.exists(path) else None
    except Exception:
        return None


def _ease_out_back(q):
    q = min(1.0, max(0.0, q)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2


def camera_shake(t, amp=5.0):
    """tiny handheld drift in pixels"""
    return amp * (math.sin(t * 7.3) + 0.5 * math.sin(t * 13.1 + 1.0)), amp * (math.sin(t * 5.1 + 2.0) + 0.5 * math.sin(t * 11.7))


def layer(fr, cut, loc, dur, idx, t):
    """paste the cutout on frame fr (RGB PIL). slides in from the side/bottom with overshoot, then floats + breathes"""
    if cut is None:
        return
    q = loc / 0.55
    e = _ease_out_back(q) if q < 1 else 1.0
    side = (-1, 1, 0)[idx % 3]
    sx = side * (1 - e) * 700
    sy = (1 - e) * (600 if side == 0 else 120)
    breathe = 1.0 + 0.035 * (loc / max(dur, 0.2)) + 0.006 * math.sin(t * 2.2)
    s = (0.80 + 0.20 * min(1.0, e)) * breathe
    cw, ch = cut.size
    sz = (max(2, int(cw * s)), max(2, int(ch * s)))
    L = cut.resize(sz, Image.BILINEAR)
    al = L.getchannel("A").point(lambda v, k=min(1.0, q * 1.6): int(v * k)); L.putalpha(al)
    cx = W / 2 + sx + 8 * math.sin(t * 1.7) + (-110, 110, 0)[idx % 3]
    cy = H * 0.60 + sy + 10 * math.sin(t * 2.3 + 1)
    fr.paste(L.convert("RGB"), (int(cx - sz[0] / 2), int(cy - sz[1] / 2)), L.getchannel("A"))


_GRAIN = None; _DUST = None


def _init():
    global _GRAIN, _DUST
    if _GRAIN is None:
        rng = np.random.default_rng(11)
        _GRAIN = [rng.normal(0, 9, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(6)]
        _DUST = [(rng.random(), rng.random(), 0.02 + rng.random() * 0.06, 0.03 + rng.random() * 0.08, 1 + int(rng.random() * 3)) for _ in range(46)]


def post(fr, t, fi, loc):
    """film grain + flicker + drifting dust + light flash on the first frames of a shot. returns RGB PIL"""
    _init()
    a = np.asarray(fr).astype(np.float32)
    g = _GRAIN[fi % 6]
    g = np.repeat(np.repeat(g, 2, axis=0), 2, axis=1)[:H, :W]
    flick = 1.0 + 0.035 * math.sin(t * 31.0) + 0.02 * math.sin(t * 17.0 + 2)
    a = a * flick + g
    if loc < 0.18:                                              # flash on the cut
        a = a + 120 * (1 - loc / 0.18) ** 2
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for (x, y, vx, vy, r) in _DUST:
        px = ((x + vx * t) % 1.0) * W; py = ((y - vy * t) % 1.0) * H
        d.ellipse((px - r, py - r, px + r, py + r), fill=(255, 245, 225, 150))
    return img
