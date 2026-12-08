"""Reference-style engine for TruFact (owner's order 2026-12-09: every video exactly like the Klickpin reference Short).

Look (measured from the reference video: 9:16, ~26 s, a cut every ~2 s):
  * scenes alternate between
      (a) old-time black-and-white / sepia illustrated shots, full frame, slow push-in, vignette
      (b) a plain off-white PAPER background with ONE background-removed object (hand, note, phone, card, prop) that
          pops in, settles and floats, with a soft shadow
  * short serif captions (a few words), fading in
  * the last beat is a text-only paper card (like "At first" in the reference)
  * film scanlines + grain + tiny flicker over the whole video
  * dark suspense bed (photo_video._bed) under the voice

Plugs into photo_video.py (same three entry points), which loads this module at its end.
"""
import os, re, io, math, json, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import photo_video as pv
import cutout_fx as fx

W, H, FPS = pv.W, pv.H, pv.FPS

SCENE_STYLE = ("Vintage black-and-white or sepia illustration, old photograph look, painterly, vertical 9:16 portrait composition, "
               "soft film grain, moody light, no text, no captions, no watermark, no logo. ")
OBJ_STYLE = ("ONE single main object (or a pair of hands holding it) in the centre of the picture, realistic, soft studio light, "
             "isolated on a perfectly plain flat off-white paper background, nothing else in the picture, wide empty margins around it, "
             "vertical 9:16, no text, no watermark, no logo. ")

SERIF_CANDS = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
               "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"]
SERIF = next((p for p in SERIF_CANDS if os.path.exists(p)), None)


def _font(n):
    return ImageFont.truetype(SERIF, int(n)) if SERIF else ImageFont.load_default()


def kind_of(i):
    """image number -> 'scene' or 'paper' (shot 0 is always a scene, then scene / paper / scene / scene / paper ...)"""
    return "paper" if (i % 3 == 1) else "scene"


def _num(path):
    m = re.search(r"shot(\d+)", os.path.basename(str(path or "")))
    return int(m.group(1)) if m else 0


# ------------------------------------------------------------------------------------------------------ image makers
def _ai_image_ref(generate, prompt, path, log):
    paper = kind_of(_num(path)) == "paper"
    if paper:
        parts = [{"text": OBJ_STYLE + prompt}]
    else:
        parts = fx.parts_with_ref(SCENE_STYLE + prompt)
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    for model in dict.fromkeys([getattr(generate, "IMG_MODEL", "gemini-2.5-flash-image"), "gemini-2.5-flash-image"]):
        try:
            data, _ = generate.inline_of(generate.gemini(model, body, tries=2))
            if data and pv._save_portrait(Image.open(io.BytesIO(data)), path):
                return True
            log("    AI image from", model, "was empty or not 9:16-shaped")
        except Exception as e:
            log("    AI image failed on", model, ":", str(e)[:120])
    return False


_orig_commons = pv._commons_image


def _commons_ref(query, path, used, log):
    if kind_of(_num(path)) == "paper":
        return None                      # paper scenes need an isolated object: AI only
    return _orig_commons(query, path, used, log)


# --------------------------------------------------------------------------------------------------------- pictures
def _cover(path):
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        im = Image.new("RGB", (W, H), (30, 26, 22))
    iw, ih = im.size; k = max(W / iw, H / ih)
    return im.resize((max(W, math.ceil(iw * k)), max(H, math.ceil(ih * k))), Image.LANCZOS)


def _grade(im):
    """unify every scene into the old-time black-and-white / sepia look"""
    a = np.asarray(im).astype(np.float32)
    g = (a[..., 0] * 0.30 + a[..., 1] * 0.59 + a[..., 2] * 0.11)
    g = np.clip((g - 128) * 1.08 + 128 + 4, 0, 255)
    sep = np.stack([g * 1.06, g * 0.97, g * 0.82], -1)
    out = sep * 0.88 + a * 0.12 * np.array([0.9, 0.9, 0.9])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def _paper(seed=3):
    rng = np.random.default_rng(seed)
    low = rng.normal(0, 1, (H // 48 + 2, W // 48 + 2)).astype(np.float32)
    low = np.asarray(Image.fromarray(((low * 20) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) - 128
    fine = rng.normal(0, 1, (H, W)).astype(np.float32)
    base = np.array([238, 236, 230], np.float32)
    a = base[None, None, :] + (low * 0.12 + fine * 2.2)[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")


def key_object(path):
    """cut the object out of its plain off-white background. returns an RGBA image (sized for the frame) or None"""
    try:
        from scipy import ndimage as ndi
        im = Image.open(path).convert("RGB")
        a = np.asarray(im).astype(np.float32); h, w, _ = a.shape
        border = np.concatenate([a[:14].reshape(-1, 3), a[-14:].reshape(-1, 3), a[:, :14].reshape(-1, 3), a[:, -14:].reshape(-1, 3)])
        bg = np.median(border, 0)
        if border.std(0).max() > 26 or bg.mean() < 140:
            return None
        d = np.sqrt(((a - bg) ** 2).sum(2))
        m = d > 30
        lab, n = ndi.label(m)
        if n == 0:
            return None
        sizes = ndi.sum(m, lab, range(1, n + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s > 0.003 * h * w]
        if not keep:
            return None
        m2 = ndi.binary_fill_holes(np.isin(lab, keep))
        cover = m2.mean()
        if cover < 0.02 or cover > 0.75:
            return None
        m2 = ndi.binary_erosion(m2, iterations=2)
        al = ndi.gaussian_filter(m2.astype(np.float32), 1.3)
        rgba = np.dstack([a, al * 255]).clip(0, 255).astype(np.uint8)
        out = Image.fromarray(rgba, "RGBA")
        bb = out.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        if not bb:
            return None
        out = out.crop(bb)
        k = min(0.60 * H / out.size[1], 0.84 * W / out.size[0])
        return out.resize((max(8, int(out.size[0] * k)), max(8, int(out.size[1] * k))), Image.LANCZOS)
    except Exception as e:
        print("key_object failed:", str(e)[:120], flush=True)
        return None


def _shadow(obj):
    al = obj.getchannel("A")
    pad = 60
    sh = Image.new("L", (obj.size[0] + 2 * pad, obj.size[1] + 2 * pad), 0)
    sh.paste(al, (pad, pad))
    return sh.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.42)), pad


# -------------------------------------------------------------------------------------------------------------- text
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
    """RGBA serif caption (a few words)"""
    text = (text or "").strip()
    if not text:
        return None
    lines, f = _wrap(text, size, maxw)
    lh = int(size * 1.28); pad = 30
    cw = int(max(ImageDraw.Draw(Image.new("L", (10, 10))).textlength(l, font=f) for l in lines)) + 2 * pad
    ch = lh * len(lines) + 2 * pad
    lay = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    col = (38, 34, 32, 255) if dark else (246, 242, 232, 255)
    for i, l in enumerate(lines):
        tw = d.textlength(l, font=f); x = (cw - tw) / 2; y = pad + i * lh
        if not dark:
            sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((x + 2, y + 3), l, font=f, fill=(0, 0, 0, 200))
            lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(4))); d = ImageDraw.Draw(lay)
        d.text((x, y), l, font=f, fill=col)
    return lay


# ---------------------------------------------------------------------------------------------------------- overlays
_SCAN = None; _VIG = None; _PAPER = None


def _init():
    global _SCAN, _VIG, _PAPER
    fx._init()
    if _SCAN is None:
        s = np.ones((H, W, 1), np.float32); s[::3] = 0.93; s[1::3] = 1.0
        _SCAN = s
        _VIG = np.asarray(pv._vignette()).astype(np.float32) / 255.0
        _PAPER = _paper()


def _post(fr, t, fi, paper):
    a = np.asarray(fr).astype(np.float32)
    g = np.repeat(np.repeat(fx._GRAIN[fi % 6], 2, axis=0), 2, axis=1)[:H, :W]
    flick = 1.0 + 0.018 * math.sin(t * 29.0) + 0.012 * math.sin(t * 13.0 + 2)
    v = (0.55 + 0.45 * _VIG) if not paper else (0.9 + 0.1 * _VIG)
    a = (a * flick * v + g * (0.6 if paper else 1.0)) * _SCAN
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")


def _ease(p):
    p = min(1.0, max(0.0, p)); return p * p * (3 - 2 * p)


def _back(q):
    q = min(1.0, max(0.0, q)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2


FOCI = [(0.5, 0.42), (0.30, 0.58), (0.68, 0.50), (0.50, 0.30)]


def _scene_frame(base, loc, segdur, k, t):
    p = _ease(loc / max(segdur, 0.2))
    z0, z1 = (1.02, 1.17) if k % 2 == 0 else (1.18, 1.03)
    z = (z0 + (z1 - z0) * p) * (1.0 + 0.07 * max(0.0, 1 - loc / 0.14) ** 2)      # push-in + quick punch on every cut
    bw, bh = base.size[0] / z, base.size[1] / z
    fxp, fyp = FOCI[k % 4]
    x0 = (base.size[0] - bw) * fxp; y0 = (base.size[1] - bh) * fyp
    sdx, sdy = fx.camera_shake(t, 4.0)
    x0 = max(0.0, min(base.size[0] - bw, x0 + sdx)); y0 = max(0.0, min(base.size[1] - bh, y0 + sdy))
    return base.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))


def _paper_frame(obj, shadow, loc, segdur, k, t):
    fr = _PAPER.copy()
    q = loc / 0.5
    e = _back(q) if q < 1 else 1.0
    side = (0, -1, 1)[k % 3]
    s = (0.55 + 0.45 * e) * (1.0 + 0.04 * min(1.0, loc / max(segdur, 0.2)) + 0.007 * math.sin(t * 2.1))
    rot = (-7 + 7 * min(1.0, e)) * (1 if k % 2 == 0 else -1) + 1.4 * math.sin(t * 1.3)
    sx = side * (1 - min(1.0, e)) * 520 + side * 40
    sy = (1 - min(1.0, e)) * 360 + 9 * math.sin(t * 1.9 + k)
    ob = obj.resize((max(4, int(obj.size[0] * s)), max(4, int(obj.size[1] * s))), Image.BILINEAR)
    sh_img, pad = shadow
    shd = sh_img.resize((max(4, int(sh_img.size[0] * s)), max(4, int(sh_img.size[1] * s))), Image.BILINEAR)
    al = min(1.0, q * 1.8)
    cx = W / 2 + sx; cy = H * 0.56 + sy
    ob = ob.rotate(rot, resample=Image.BICUBIC, expand=True); shd = shd.rotate(rot, resample=Image.BICUBIC, expand=True)
    shd = shd.point(lambda v, a_=al: int(v * a_))
    fr.paste((40, 34, 30), (int(cx - shd.size[0] / 2 + 14), int(cy - shd.size[1] / 2 + 26)), shd)
    oa = ob.getchannel("A").point(lambda v, a_=al: int(v * a_))
    fr.paste(ob.convert("RGB"), (int(cx - ob.size[0] / 2), int(cy - ob.size[1] / 2)), oa)
    return fr


def _paste_caption(fr, cap, loc, cy, rise=14):
    if cap is None or loc < 0.12:
        return
    q = min(1.0, (loc - 0.12) / 0.3); e = 1 - (1 - q) ** 3
    L = cap.copy(); L.putalpha(L.getchannel("A").point(lambda v, e_=e: int(v * e_)))
    fr.paste(L.convert("RGB"), (int(W / 2 - L.size[0] / 2), int(cy - L.size[1] / 2 + (1 - e) * rise)), L.getchannel("A"))


# ------------------------------------------------------------------------------------------------------------ story
_orig_make_story = pv.make_story


def make_story(script, starts, speech, total, brand="TruFact"):
    s = _orig_make_story(script, starts, speech, total, brand)
    shots = s["shots"]
    for x in shots:
        x["kind"] = kind_of(_num(x.get("img")))
    shots[-1]["kind"] = "card"
    shots[-1]["text"] = shots[-1].get("text") or "Your Answer?"
    s["style"] = "reference-klickpin"
    return s


def _segments(shots):
    """a cut every ~2 s: long shots are split into segments (same picture, new framing / new pop-in)"""
    segs = []; k = 0
    for si, sh in enumerate(shots):
        d = sh["t1"] - sh["t0"]; n = 1 if d <= 2.7 else max(2, int(round(d / 2.0)))
        for j in range(n):
            segs.append({"t0": sh["t0"] + d * j / n, "t1": sh["t0"] + d * (j + 1) / n, "si": si, "first": j == 0, "k": k}); k += 1
    segs[0]["t0"] = 0.0; segs[-1]["t1"] = shots[-1]["t1"]
    return segs


# ----------------------------------------------------------------------------------------------------------- render
def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=pv._log):
    _init()
    os.makedirs(work, exist_ok=True)
    json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False)
    D = story["D"]; shots = story["shots"]; nfr = int(round(D * FPS))
    segs = _segments(shots)
    cuts = [s["t0"] for s in segs[1:]]
    bed = pv._bed(D, cuts, os.path.join(work, "bed.wav"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"]
    if voice_wav:
        cmd += ["-i", str(voice_wav), "-i", bed, "-filter_complex",
                "[1:a]aresample=44100[v];[2:a]volume=0.62[b];[v][b]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-i", bed, "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", "%.3f" % D, "-movflags", "+faststart", out_mp4]
    log("  reference style: %d frames, %d shots, %d segments, %.1f s" % (nfr, len(shots), len(segs), D))
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}
    cur = -1; seg = None; mode = "scene"; base = obj = shd = cap = None; capy = 0.3
    try:
        for fi in range(nfr):
            t = fi / FPS
            ci = cur
            while ci + 1 < len(segs) and t >= segs[ci + 1]["t0"] - 1e-6 or ci < 0:
                ci += 1
            if ci != cur:
                cur = ci; seg = segs[cur]; sh = shots[seg["si"]]
                kind = sh.get("kind", "scene"); mode = "scene"
                if kind == "card":
                    mode = "card"
                elif kind == "paper":
                    key = ("o", sh.get("img"))
                    if key not in cache:
                        o = key_object(sh["img"]) if sh.get("img") else None
                        cache[key] = (o, _shadow(o) if o is not None else None)
                    obj, shd = cache[key]
                    mode = "paper" if obj is not None else "scene"
                if mode == "scene":
                    key = ("s", sh.get("img"))
                    if key not in cache:
                        cache.clear() if len(cache) > 6 else None
                        cache[key] = _grade(_cover(sh["img"])) if sh.get("img") else _grade(_cover(""))
                    base = cache[key]
                txt = sh.get("text") if seg["first"] else ""
                if mode == "card":
                    cap = _caption(txt, True, size=92, maxw=860); capy = H * 0.46
                else:
                    cap = _caption(txt, mode == "paper", size=58); capy = H * (0.20 if mode == "paper" else (0.30 if seg["k"] % 2 == 0 else 0.76))
            loc = t - seg["t0"]; sd = max(0.2, seg["t1"] - seg["t0"])
            if mode == "scene":
                fr = _scene_frame(base, loc, sd, seg["k"], t)
            elif mode == "paper":
                fr = _paper_frame(obj, shd, loc, sd, seg["k"], t)
            else:
                fr = _PAPER.copy()
            _paste_caption(fr, cap, loc, capy)
            fr = _post(fr, t, fi, mode != "scene")
            p.stdin.write(fr.tobytes())
        p.stdin.close(); rc = p.wait()
    except BrokenPipeError:
        rc = p.wait()
    if rc != 0 or not os.path.exists(out_mp4):
        raise RuntimeError("ffmpeg failed while encoding the reference-style video (code %s)" % rc)
    return out_mp4


def install():
    """swap the older photo-documentary look for the reference style inside photo_video"""
    pv._ai_image = _ai_image_ref
    pv._commons_image = _commons_ref
    fx.make_cutouts = lambda *a, **k: 0                  # the green-screen cutout step is replaced by key_object()
    pv.make_story = make_story
    pv.render_video = render_video
    pv.STYLE = SCENE_STYLE
