"""Editorial 3D paper-cutout documentary style (owner skill 2026-12-10: Editorial_3d_Paper_Shorts_Skill.md).

Sits on top of ref_video3d (same 12-shot arc, same image makers) and swaps the look to the skill's rules:
 - AI pictures: vintage sepia editorial cutout illustrations on flat white / tactile paper-craft scenes
 - props and cards are mounted on cream cardstock (2-4 px bevel) and projected through a real 3D perspective warp
 - z-height drop shadows (offset = z*0.28, blur = max(3, z*0.25)) on a kraft-linen desk lit by a warm desk lamp
 - audio: voiceover + crisp beat-synced SFX only (paper rustle, card slap, whoosh), ZERO background music, -14 LUFS
"""
import os, math, wave, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import ref_video3d as base
import photo_video as pv

W, H, FPS = base.W, base.H, base.FPS
FOCAL = 1400.0

SCENE_STYLE = ("Vintage sepia editorial paper-craft illustration, tactile archival paper-cutout look, soft desk-lamp light, "
               "fine paper grain, vertical 9:16 portrait composition, no text, no captions, no watermark, no logo. "
               "The main person is the clear centre of the picture, shown from the knees up, facing the camera at a slight angle. ")
OBJ_STYLE = ("ONE single main object (or a pair of hands holding it), vintage sepia editorial cutout illustration, museum-archive look, "
             "isolated on a pure flat #FFFFFF white background, zero cast shadows, no frame, nothing else in the picture, "
             "wide empty margins around it, vertical 9:16, no text, no watermark, no logo. ")


# ------------------------------------------------------------------------------------------------ 3D perspective
def _coeffs(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


def warp3d(im, pitch=0.0, yaw=0.0, roll=0.0, focal=FOCAL, padk=0.22):
    """project an RGBA card through a 3D rotation + perspective (skill reference pattern, PIL version)"""
    w, h = im.size; pad = int(max(w, h) * padk); cw, ch = w + 2 * pad, h + 2 * pad
    rx, ry, rz = np.deg2rad([pitch, yaw, roll])
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    R = Rz @ Ry @ Rx
    pts = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], float)
    proj = []
    for x, y, z in (R @ pts.T).T:
        s = focal / max(200.0, focal - z)
        proj.append((cw / 2 + x * s, ch / 2 + y * s))
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    return im.transform((cw, ch), Image.PERSPECTIVE, _coeffs(proj, src), Image.BILINEAR)


def _z_shadow(fr, warped, cx, cy, z, al):
    """drop shadow that grows with height above the desk"""
    a = warped.getchannel("A"); blur = max(3, int(z * 0.25)); off = int(z * 0.28)
    sh = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v, al_=al: int(v * 0.5 * al_))
    x, y = int(cx - warped.size[0] / 2 + off), int(cy - warped.size[1] / 2 + off * 1.3)
    fr.paste((38, 26, 16), (x, y), sh)


# ------------------------------------------------------------------------------------------------ desk + lamp
_KRAFT = None; _LAMP = None


def _kraft():
    global _KRAFT
    if _KRAFT is None:
        rng = np.random.RandomState(11)
        g = np.zeros((H, W, 3), np.float32); g[:] = (208, 182, 142)
        n = rng.normal(0, 5.0, (H // 3 + 1, W // 3 + 1, 1)).astype(np.float32)
        n = np.kron(n, np.ones((3, 3, 1), np.float32))[:H, :W]
        fib = rng.normal(0, 3.0, (1, W // 2 + 1, 1)).astype(np.float32)            # linen threads
        fib = np.kron(fib, np.ones((H, 2, 1), np.float32))[:, :W]
        _KRAFT = Image.fromarray((g + n + fib).clip(0, 255).astype(np.uint8), "RGB")
    return _KRAFT


def _lamp():
    global _LAMP
    if _LAMP is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W * 0.5) / (W * 0.9)) ** 2 + ((yy - H * 0.30) / (H * 0.75)) ** 2)
        k = (1.10 - 0.42 * np.clip(d, 0, 1.2) ** 1.6)[..., None]
        _LAMP = k * np.array([1.04, 1.0, 0.90], np.float32)
    return _LAMP


def _post_lamp(fr, t, fi, paper):
    fr = _orig_post(fr, t, fi, paper)
    arr = np.asarray(fr).astype(np.float32) * _lamp()
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


# ------------------------------------------------------------------------------------------------ cardstock mount
_MOUNT = {}


def _mount(obj, bevel=4):
    key = id(obj)
    if key in _MOUNT:
        return _MOUNT[key]
    o = obj.convert("RGBA"); k = 700.0 / max(o.size)
    if k < 1:
        o = o.resize((int(o.size[0] * k), int(o.size[1] * k)), Image.LANCZOS)
    pad = 44; cw, ch = o.size[0] + 2 * pad, o.size[1] + 2 * pad + 56
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 14, fill=(222, 204, 168, 255))                       # cardstock edge (thickness)
    d.rounded_rectangle((bevel, bevel, cw - 1 - bevel, ch - 1 - bevel), 12, fill=(247, 240, 222, 255))
    card.alpha_composite(o, (pad, pad))
    if len(_MOUNT) > 8:
        _MOUNT.clear()
    _MOUNT[key] = card
    return card


def _paper_frame3d(paper, obj, shadow, loc, segdur, k, t, extra=None):
    fr = _kraft().copy()
    q = loc / 0.55; e = base._back(q) if q < 1 else 1.0; em = min(1.0, e)
    card = _mount(obj)
    sgn = 1 if k % 2 == 0 else -1
    s = (0.60 + 0.40 * em) * (1.0 + 0.04 * base._ease(loc / max(segdur, 0.2)) + 0.006 * math.sin(t * 2.1))
    pitch = 20 * (1 - em) + 5 * math.sin(t * 1.1 + k)
    yaw = sgn * (-26 * (1 - em) + 7 * math.sin(t * 0.9 + k))
    roll = sgn * (-6 * (1 - em) + 1.5 * math.sin(t * 1.3))
    cs = card.resize((max(4, int(card.size[0] * s)), max(4, int(card.size[1] * s))), Image.BILINEAR)
    wp = warp3d(cs, pitch, yaw, roll)
    side = (0, -1, 1)[k % 3]
    cx = W / 2 + side * (1 - em) * 520 + side * 30; cy = H * 0.56 + (1 - em) * 340 + 9 * math.sin(t * 1.9 + k)
    al = min(1.0, q * 1.8); z = 90 + 60 * em
    _z_shadow(fr, wp, cx, cy, z, al)
    a = wp.getchannel("A").point(lambda v, a_=al: int(v * a_))
    fr.paste(wp.convert("RGB"), (int(cx - wp.size[0] / 2), int(cy - wp.size[1] / 2)), a)
    ow, oh = cs.size
    if extra == "glow":
        base._ui_cards(fr, loc, t, cx, cy)
    if extra == "mark" and loc > 0.5:
        pul = 0.5 + 0.5 * math.sin(t * 6.0); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        rx, ry = ow / 2 * 0.62, oh / 2 * 0.62; a_ = int(min(1.0, (loc - 0.5) / 0.25) * (140 + 100 * pul))
        for w_ in (9, 5):
            d.ellipse((cx - rx - 14 * pul, cy - ry - 14 * pul, cx + rx + 14 * pul, cy + ry + 14 * pul), outline=(190, 30, 24, a_), width=w_)
        tx, ty = cx + rx * 0.9, cy - ry * 1.05
        d.polygon([(tx, ty - 64), (tx - 56, ty + 36), (tx + 56, ty + 36)], fill=(214, 40, 30, a_), outline=(80, 10, 8, a_))
        d.text((tx - 12, ty - 22), "!", font=base._font(60), fill=(255, 255, 255, a_))
        fr.paste(ov.convert("RGB"), (0, 0), ov.getchannel("A"))
    return fr


def _card_frame3d(paper, words, loc):
    """text card = a Polaroid-style sheet lying on the kraft desk, tilted in true 3D"""
    sheet = base._card_frame(paper, words, loc)
    sc = 0.86; sw, sh_ = int(W * sc), int(H * sc)
    pad = 16
    pol = Image.new("RGBA", (sw + 2 * pad, sh_ + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(pol)
    d.rounded_rectangle((0, 0, pol.size[0] - 1, pol.size[1] - 1), 12, fill=(222, 204, 168, 255))
    d.rounded_rectangle((4, 4, pol.size[0] - 5, pol.size[1] - 5), 10, fill=(248, 242, 226, 255))
    pol.alpha_composite(sheet.resize((sw, sh_), Image.BICUBIC).convert("RGBA"), (pad, pad))
    q = min(1.0, loc / 0.5); e = base._out(q); sgn = 1 if len(words) % 2 else -1
    wp = warp3d(pol, 12 * (1 - e) + 3 * math.sin(loc * 1.4), sgn * (-20 * (1 - e) + 4 * math.sin(loc * 1.1)), sgn * (-3 * (1 - e)), padk=0.12)
    fr = _kraft().copy()
    _z_shadow(fr, wp, W / 2, H / 2, 70, min(1.0, q * 2))
    fr.paste(wp.convert("RGB"), (int(W / 2 - wp.size[0] / 2), int(H / 2 - wp.size[1] / 2)), wp.getchannel("A"))
    return fr


# ------------------------------------------------------------------------------------------------ SFX only (no BGM)
def _sfx_bed(D, cuts, path, sr=44100):
    n = int(D * sr); x = np.zeros(n, np.float32); rng = np.random.RandomState(7)

    def add(t0, sig):
        i = max(0, int(t0 * sr)); j = min(n, i + len(sig))
        if i < n and j > i:
            x[i:j] += sig[:j - i]

    def env(m, a=0.004, r=0.9):
        e = np.ones(m, np.float32); na = max(1, int(a * sr)); e[:na] = np.linspace(0, 1, na)
        e *= np.exp(-np.linspace(0, 6 * r, m)).astype(np.float32); return e

    for ci, c in enumerate(cuts):
        kind = ci % 3
        if kind == 0:                                              # paper rustle
            m = int(0.24 * sr); nz = rng.normal(0, 1, m).astype(np.float32); nz = np.diff(nz, prepend=0)
            add(c - 0.02, nz * env(m, 0.01, 0.7) * 0.5)
        elif kind == 1:                                            # card slap / stamp thud
            m = int(0.20 * sr); tt = np.arange(m) / sr
            add(c, (np.sin(2 * np.pi * 90 * tt) * env(m, 0.002, 1.0) * 0.9 + rng.normal(0, 1, m).astype(np.float32) * env(m, 0.001, 3.0) * 0.35).astype(np.float32))
        else:                                                      # whoosh into the cut
            m = int(0.34 * sr); nz = rng.normal(0, 1, m).astype(np.float32)
            nz = np.convolve(nz, np.ones(24, np.float32) / 24, "same"); sw = np.sin(np.linspace(0, np.pi, m)).astype(np.float32) ** 2
            add(c - 0.30, nz * sw * 1.6)
    x = np.clip(x, -1, 1) * 0.6
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes((x * 32767).astype(np.int16).tobytes())
    return path


# ------------------------------------------------------------------------------------------------ render + loudness
def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=pv._log):
    tmp = out_mp4 + ".raw.mp4"
    base.render_video(story, web_dir, work, voice_wav, tmp, procs, quality, log)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_mp4])
    if r.returncode != 0 or not os.path.exists(out_mp4):
        os.replace(tmp, out_mp4); log("  loudnorm failed, kept the un-normalised mix")
    else:
        os.remove(tmp)
    return out_mp4


_orig_post = base._post


def install():
    base.install()                         # 12-shot arc, image makers, cutout layers (unchanged)
    base.SCENE_STYLE = SCENE_STYLE; base.OBJ_STYLE = OBJ_STYLE
    pv.STYLE = SCENE_STYLE
    base._paper_frame = _paper_frame3d
    base._card_frame = _card_frame3d
    base._post = _post_lamp
    # owner order 2026-12-10: keep the damdar suspense music bed of photo_video._bed (no SFX-only override)
    pv.render_video = render_video
