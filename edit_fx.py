"""Editor-style text + overlays for the TruFact photo-documentary engine (owner feedback 2026-12-08):
  * keyword text in a clean bold display font (Anton) with only a SMALL soft glow, thin dark outline and drop shadow -> readable;
  * every 4th keyword shows as a newspaper clipping with a yellow marker highlight ("article highlight");
  * light_leak(): warm light sweep over the frame, used on cuts.
text_layer() has the same return value as photo_video._text_layer: (RGBA image, centre_x, centre_y).
"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_CANDS = [os.path.join(HERE, "fonts", "Anton-Regular.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
FONT_PATH = next((p for p in FONT_CANDS if os.path.exists(p)), None)
COLORS = {"yellow": ((255, 226, 40), (255, 170, 0)), "red": ((255, 70, 50), (230, 20, 20))}
TEXT_Y = [0.26, 0.54, 0.38, 0.62, 0.31, 0.58]
TEXT_X = [0, -70, 60, -40, 70, 0]
ROT = [-3, 2, -2, 3, -2, 2]


def _f(n):
    return ImageFont.truetype(FONT_PATH, int(n)) if FONT_PATH else ImageFont.load_default()


def _wrap(text, size, maxw):
    f = _f(size); d = ImageDraw.Draw(Image.new("L", (10, 10))); lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=f) > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines, f


def _fit(text, maxw, top, low, step, maxlines=3):
    d = ImageDraw.Draw(Image.new("L", (10, 10)))
    for size in range(top, low, -step):
        lines, f = _wrap(text, size, maxw)
        if len(lines) <= maxlines and all(d.textlength(l, font=f) <= maxw for l in lines):
            return lines, f, size
    lines, f = _wrap(text, low, maxw); return lines, f, low


def _place(lay, k, rot=None):
    lay = lay.rotate(ROT[k % 6] if rot is None else rot, resample=Image.BICUBIC, expand=True)
    bb = lay.getbbox()
    if bb: lay = lay.crop(bb)
    cx = W / 2 + TEXT_X[k % 6]; cy = H * TEXT_Y[k % 6]
    cx = min(max(cx, lay.size[0] / 2 + 30), W - lay.size[0] / 2 - 30)
    return lay, cx, cy


def keyword(text, color, k):
    """clean bold keyword: fill + thin dark outline + drop shadow + small soft glow"""
    text = text.upper()
    fill, glow = COLORS.get(color, COLORS["yellow"])
    lines, f, size = _fit(text, 900, 230, 90, 10)
    pad = 70; lh = int(size * 1.08)
    cw, ch = W + 2 * pad, lh * len(lines) + 2 * pad
    mask = Image.new("L", (cw, ch), 0); md = ImageDraw.Draw(mask)
    for i, l in enumerate(lines):
        tw = md.textlength(l, font=f); md.text(((cw - tw) / 2, pad + i * lh), l, font=f, fill=255)
    lay = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh.putalpha(mask.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.85)))
    lay = Image.alpha_composite(lay, sh.transform(sh.size, Image.AFFINE, (1, 0, -6, 0, 1, -9)))        # soft drop shadow
    g = Image.new("RGBA", (cw, ch), glow + (0,)); g.putalpha(mask.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.40)))
    lay = Image.alpha_composite(lay, g)                                                                 # small, subtle glow
    ol = Image.new("RGBA", (cw, ch), (15, 10, 10, 0)); ol.putalpha(mask.filter(ImageFilter.MaxFilter(7)))
    lay = Image.alpha_composite(lay, ol)                                                                # thin dark outline
    core = Image.new("RGBA", (cw, ch), fill + (0,)); core.putalpha(mask)
    lay = Image.alpha_composite(lay, core)
    return _place(lay, k)


def article(text, k):
    """newspaper clipping with the keyword highlighted by a yellow marker"""
    text = text.upper()
    lines, f, size = _fit(text, 760, 130, 70, 8, 2)
    lh = int(size * 1.15); cw = 900; ch = 150 + lh * len(lines) + 260
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh = Image.new("RGBA", (cw + 120, ch + 120), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle((60, 70, 60 + cw, 70 + ch), fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    rng = np.random.default_rng(k + 3)
    paper = np.full((ch, cw, 3), (236, 226, 200), np.float32) + rng.normal(0, 5, (ch, cw, 1))
    pd = Image.fromarray(paper.clip(0, 255).astype(np.uint8), "RGB"); d = ImageDraw.Draw(pd)
    d.rectangle((0, 0, cw - 1, ch - 1), outline=(150, 135, 105), width=4)
    mast = _f(46); d.text((cw / 2 - d.textlength("THE TRUFACT TIMES", font=mast) / 2, 28), "THE TRUFACT TIMES", font=mast, fill=(40, 34, 30))
    d.line((40, 92, cw - 40, 92), fill=(60, 52, 44), width=3); d.line((40, 100, cw - 40, 100), fill=(60, 52, 44), width=1)
    y = 130
    for i, l in enumerate(lines):                                    # marker highlight under the keyword
        tw = d.textlength(l, font=f); x = (cw - tw) / 2
        d.rectangle((x - 14, y + size * 0.20, x + tw + 14, y + size * 1.02), fill=(255, 226, 40))
        d.text((x, y), l, font=f, fill=(25, 20, 18)); y += lh
    y += 30
    for r in range(5):                                               # fake column text rows (grey bars)
        wdt = int((cw - 100) * (0.55 + 0.45 * rng.random())); d.rectangle((50, y, 50 + wdt, y + 14), fill=(120, 110, 95)); y += 38
    card = pd.convert("RGBA")
    lay = Image.new("RGBA", (cw + 120, ch + 120), (0, 0, 0, 0)); lay = Image.alpha_composite(lay, sh)
    lay.paste(card, (60, 60), card)
    return _place(lay, k, rot=[-4, 3, -3, 4][k % 4])


def text_layer(text, color, k):
    return article(text, k) if k % 4 == 3 else keyword(text, color, k)


def light_leak(fr_arr, loc, dur, idx):
    """warm light sweep across the frame during the first 0.5 s of a shot. fr_arr float32 HxWx3, returns the same"""
    if loc > 0.5:
        return fr_arr
    q = loc / 0.5; x = np.linspace(-0.3, 1.3, W, dtype=np.float32)[None, :, None]
    c = (-0.2 + 1.4 * q) if idx % 2 == 0 else (1.2 - 1.4 * q)
    band = np.exp(-((x - c) ** 2) / 0.02) * (1 - q) * 110
    return fr_arr + band * np.array([1.0, 0.55, 0.25], np.float32)[None, None, :]
