"""TechCM Creative core: motion maths, hand-drawn vector drawing, text, camera and film finish.

Needs only python3 + numpy + pycairo. Everything is deterministic: the same frame gives the same pixels,
so renders can be split across processes and resumed.
"""
import math, os, random, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent.parent
ASSETS = SKILL / "assets"


def unpack(name):
    """Binary assets ship as base64 inside assets/<name>.json (skill uploads are text-only). Unpack once to a temp folder."""
    import base64, json
    src_ = ASSETS / f"{name}.json"; d = Path(tempfile.gettempdir()) / f"techcm_{name}_{src_.stat().st_size}"
    if not (d / ".done").exists():
        d.mkdir(parents=True, exist_ok=True)
        for fn, b in json.loads(src_.read_text())["files"].items(): (d / fn).write_bytes(base64.b64decode(b))
        (d / ".done").write_text("ok")
    return d


def _fonts():
    """Register the bundled fonts with fontconfig before cairo draws any text (no install, no internet)."""
    fonts = unpack("fonts"); d = Path(tempfile.gettempdir()) / "techcm_fc"
    d.mkdir(exist_ok=True)
    conf = d / "fonts.conf"
    conf.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                    '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
                    f'<dir>{fonts}</dir><cachedir>{d / "cache"}</cachedir></fontconfig>')
    os.environ["FONTCONFIG_FILE"] = str(conf)


try:
    _fonts()
except Exception as _e:                     # assets missing: carry on with system fonts
    print("techcm: bundled fonts not available, using system fonts:", _e)
import cairo  # noqa: E402
import numpy as np  # noqa: E402

W, H, FPS = int(os.environ.get("TECHCM_W", 1920)), int(os.environ.get("TECHCM_H", 1080)), 30      # TruFact: 1080 x 1920 for true 9:16
TAU = math.tau

# font roles -> bundled families (fontconfig falls back to a system font if one is missing)
FONTS = dict(sans="Poppins", display="Anton", cond="Barlow Condensed", serif="IM FELL English",
             sc="IM FELL English SC", title="Cinzel Decorative", type="Special Elite",
             mono="Share Tech Mono", hand="Kalam")


# ------------------------------------------------------------------ colour
def rgb(c):
    """'#RRGGBB' or (r,g,b) in 0..1 -> (r,g,b) floats."""
    if isinstance(c, str):
        c = c.lstrip("#")
        if len(c) == 3: c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(c[:3])


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, k):
    """k<0 darkens toward black, k>0 lightens toward white (-1..1)."""
    return mix(c, "#000000", -k) if k < 0 else mix(c, "#ffffff", k)


def src(ctx, c, a=1.0):
    r, g, b = rgb(c)
    ctx.set_source_rgba(r, g, b, a)


# ------------------------------------------------------------------ motion maths
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    if isinstance(a, (tuple, list)):
        return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))
    return a + (b - a) * t


def seg(t, a, b):
    """Progress 0..1 of t between a and b (clamped). The workhorse for timing a beat."""
    return clamp((t - a) / (b - a)) if b != a else float(t >= b)


def smooth(x):
    x = clamp(x); s = 1 - x
    return x * x * x * (10 * s * s + 5 * s * x + x * x)


def ease_in(x, p=3): return clamp(x) ** p
def ease_out(x, p=3): return 1 - (1 - clamp(x)) ** p
def ease_io(x, p=3):
    x = clamp(x)
    return 0.5 * (2 * x) ** p if x < 0.5 else 1 - 0.5 * (2 - 2 * x) ** p
def expo_out(x): x = clamp(x); return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def back_out(x, s=1.7): x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x * x
def back_in(x, s=1.7): x = clamp(x); return (s + 1) * x ** 3 - s * x * x
def there_and_back(x): x = clamp(x); return smooth(2 * x if x < 0.5 else 2 - 2 * x)
def pulse(t, t0, attack=0.08, release=0.5):
    """0 -> 1 fast -> 0 slowly. Use for flashes, hits and shakes."""
    if t < t0: return 0.0
    d = t - t0
    return d / attack if d < attack else max(0.0, 1 - (d - attack) / release) ** 2


def elastic_out(x, amp=1.0, period=0.35):
    x = clamp(x)
    if x in (0, 1): return x
    return amp * 2 ** (-10 * x) * math.sin((x - period / 4) * TAU / period) + 1


def bounce_out(x):
    x = clamp(x); n, d = 7.5625, 2.75
    if x < 1 / d: return n * x * x
    if x < 2 / d: x -= 1.5 / d; return n * x * x + .75
    if x < 2.5 / d: x -= 2.25 / d; return n * x * x + .9375
    x -= 2.625 / d; return n * x * x + .984375


def spring(t, freq=2.2, damp=5.5):
    """Damped spring settling on 1. t in seconds since the move started. Overshoot + settle = alive."""
    if t <= 0: return 0.0
    return 1 - math.exp(-damp * t) * (math.cos(TAU * freq * t) + damp / (TAU * freq) * math.sin(TAU * freq * t))


EASES = dict(linear=lambda x: clamp(x), smooth=smooth, io=ease_io, out=ease_out, **{"in": ease_in},
             expo=expo_out, back=back_out, elastic=elastic_out, bounce=bounce_out)


def kf(t, keys):
    """Keyframes: [(time, value[, ease])...]; value is a number or tuple. The ease of a key shapes the move INTO it."""
    if t <= keys[0][0]: return keys[0][1]
    for i in range(1, len(keys)):
        if t <= keys[i][0]:
            a, b = keys[i - 1], keys[i]
            e = EASES[b[2]] if len(b) > 2 and isinstance(b[2], str) else (b[2] if len(b) > 2 else smooth)
            return lerp(a[1], b[1], e((t - a[0]) / (b[0] - a[0])))
    return keys[-1][1]


def stagger(u, i, n, lag=0.5):
    """Lagged start (like manim LaggedStart): item i of n gets its own 0..1 inside the shared u."""
    span = 1 / (1 + lag * (n - 1)) if n > 1 else 1
    return clamp((u - i * lag * span) / span)


def hash1(i, seed=0):
    x = math.sin(i * 127.1 + seed * 311.7) * 43758.5453
    return x - math.floor(x)


def noise1(x, seed=0):
    """Smooth 1D value noise in -1..1. Use for drift, sway, hand-held camera and boiling lines."""
    i = math.floor(x); f = x - i; f = f * f * (3 - 2 * f)
    return (hash1(i, seed) * (1 - f) + hash1(i + 1, seed) * f) * 2 - 1


def fbm(x, seed=0, oct=3):
    return sum(noise1(x * 2 ** o, seed + o * 17) / 2 ** o for o in range(oct)) / (2 - 2 ** (1 - oct))


def rng(seed):
    return random.Random(seed)


# ------------------------------------------------------------------ paths
def poly(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    if close: ctx.close_path()


def spline_pts(pts, n=10, closed=False):
    """Catmull-Rom through pts, sampled n points per span. Gives soft organic curves from few points."""
    P = list(pts); L = len(P)
    if L < 3: return P
    out = []
    spans = L if closed else L - 1
    for i in range(spans):
        p0 = P[(i - 1) % L] if closed or i > 0 else P[0]
        p1, p2 = P[i % L], P[(i + 1) % L]
        p3 = P[(i + 2) % L] if closed or i + 2 < L else P[-1]
        for k in range(n):
            s = k / n; s2, s3 = s * s, s * s * s
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * s + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * s2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * s3) for j in (0, 1)))
    if not closed: out.append(tuple(P[-1]))
    return out


def blob(ctx, pts, n=8):
    """Closed smooth shape through pts."""
    poly(ctx, spline_pts(pts, n, closed=True))


def path_len(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def part(pts, u, u0=0.0):
    """The stretch of a polyline between fractions u0..u of its length. The basis of every draw-on."""
    u, u0 = clamp(u), clamp(u0)
    if u <= u0 or len(pts) < 2: return []
    tot = path_len(pts) or 1e-9; a, b = u0 * tot, u * tot; out = []; acc = 0
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]; d = math.dist(p, q)
        if acc + d >= a and acc <= b and d > 0:
            s0, s1 = max(0, (a - acc) / d), min(1, (b - acc) / d)
            if not out: out.append(lerp(p, q, s0))
            out.append(lerp(p, q, s1))
        acc += d
    return out


def at(pts, u):
    """Point and heading (radians) at fraction u along a polyline."""
    u = clamp(u); tot = path_len(pts) or 1e-9; a = u * tot; acc = 0
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]; d = math.dist(p, q)
        if acc + d >= a and d > 0:
            return lerp(p, q, (a - acc) / d), math.atan2(q[1] - p[1], q[0] - p[0])
        acc += d
    p, q = pts[-2], pts[-1]
    return tuple(q), math.atan2(q[1] - p[1], q[0] - p[0])


def rrect(ctx, x, y, w, h, r):
    r = min(r, abs(w) / 2, abs(h) / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def ell(ctx, cx, cy, rx, ry, a0=0, a1=TAU):
    ctx.new_sub_path(); ctx.save(); ctx.translate(cx, cy); ctx.scale(max(rx, 1e-3), max(ry, 1e-3)); ctx.arc(0, 0, 1, a0, a1); ctx.restore()


def fill(ctx, c, a=1.0, keep=False):
    src(ctx, c, a)
    ctx.fill_preserve() if keep else ctx.fill()


def stroke(ctx, c, lw=3, a=1.0, keep=False, cap="round", dash=None):
    src(ctx, c, a); ctx.set_line_width(lw)
    ctx.set_line_cap(dict(round=cairo.LINE_CAP_ROUND, butt=cairo.LINE_CAP_BUTT, square=cairo.LINE_CAP_SQUARE)[cap])
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_dash(dash or [])
    ctx.stroke_preserve() if keep else ctx.stroke()
    ctx.set_dash([])


def fs(ctx, fc, sc=None, lw=3, a=1.0):
    """Fill then outline the current path."""
    if sc is None: return fill(ctx, fc, a)
    fill(ctx, fc, a, keep=True); stroke(ctx, sc, lw, a)


def lin(x0, y0, x1, y1, stops):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for s in stops:
        r, gg, b = rgb(s[1]); g.add_color_stop_rgba(s[0], r, gg, b, s[2] if len(s) > 2 else 1)
    return g


def rad(cx, cy, r0, r1, stops):
    g = cairo.RadialGradient(cx, cy, r0, cx, cy, r1)
    for s in stops:
        r, gg, b = rgb(s[1]); g.add_color_stop_rgba(s[0], r, gg, b, s[2] if len(s) > 2 else 1)
    return g


# ------------------------------------------------------------------ hand-drawn marks (rough.js / perfect-freehand ideas)
def jitter(pts, amp=2.0, seed=0, freq=0.02):
    """Wobble a polyline sideways with smooth noise so it looks drawn by hand, not by a ruler."""
    out = []; acc = 0
    for i, p in enumerate(pts):
        if i: acc += math.dist(pts[i - 1], p)
        k = min(1, i / 2, (len(pts) - 1 - i) / 2 + .35)
        out.append((p[0] + noise1(acc * freq, seed) * amp * k, p[1] + noise1(acc * freq + 31.7, seed + 9) * amp * k))
    return out


def dense(pts, step=14):
    out = [tuple(pts[0])]
    for i in range(len(pts) - 1):
        n = max(1, int(math.dist(pts[i], pts[i + 1]) / step))
        out += [lerp(pts[i], pts[i + 1], k / n) for k in range(1, n + 1)]
    return out


def hand_line(ctx, pts, c, lw=4, u=1.0, a=1.0, rough=1.6, seed=0, passes=2):
    """Sketchy line: two slightly different passes, optional draw-on (u)."""
    d = dense(pts)
    for k in range(passes):
        q = part(jitter(d, rough, seed + k * 13), u)
        if len(q) > 1:
            poly(ctx, q, False); stroke(ctx, c, lw * (1 if k == 0 else .6), a * (1 if k == 0 else .55))


def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=48, turns=1.0, a0=-2.2):
    return [(cx + rx * math.cos(a0 + TAU * turns * i / n) * math.cos(rot) - ry * math.sin(a0 + TAU * turns * i / n) * math.sin(rot),
             cy + rx * math.cos(a0 + TAU * turns * i / n) * math.sin(rot) + ry * math.sin(a0 + TAU * turns * i / n) * math.cos(rot))
            for i in range(n + 1)]


def hand_circle(ctx, cx, cy, rx, ry, c, lw=5, u=1.0, rot=0.0, seed=0, a=1.0):
    """Marker circle around something: overshoots past a full turn like a real pen."""
    hand_line(ctx, ellipse_pts(cx, cy, rx, ry, rot, 56, 1.08), c, lw, u, a, rough=min(rx, ry) * .05, seed=seed)


def brush(ctx, pts, c, width=10, u=1.0, a=1.0, taper=0.25, seed=0, press=0.25):
    """Variable-width ink stroke (thin-thick-thin with pressure wobble), filled as one polygon."""
    d = part(dense(pts, 8), u)
    if len(d) < 3: return
    L, R = [], []; n = len(d)
    for i, p in enumerate(d):
        q = d[min(i + 1, n - 1)]; o = d[max(i - 1, 0)]
        ang = math.atan2(q[1] - o[1], q[0] - o[0]) + math.pi / 2; s = i / (n - 1)
        w = width / 2 * min(1, s / taper + .12, (1 - s) / taper + .12) * (1 + press * noise1(i * .21, seed))
        L.append((p[0] + math.cos(ang) * w, p[1] + math.sin(ang) * w)); R.append((p[0] - math.cos(ang) * w, p[1] - math.sin(ang) * w))
    poly(ctx, L + R[::-1]); fill(ctx, c, a)


def arrow(ctx, pts, c, width=10, u=1.0, head=3.2, a=1.0, seed=0):
    """Campaign / pointer arrow that grows along its path with the head riding the tip."""
    if u <= 0.02: return
    d = dense(pts, 8); tip, ang = at(d, u)
    brush(ctx, d, c, width, u * .985, a, taper=.5, seed=seed, press=.1)
    hw = width * head / 2
    ctx.save(); ctx.translate(*tip); ctx.rotate(ang)
    poly(ctx, [(hw * 1.15, 0), (-hw * .55, -hw), (-hw * .2, 0), (-hw * .55, hw)]); fill(ctx, c, a); ctx.restore()


def dashes(ctx, pts, c, lw=4, u=1.0, dash=(18, 14), a=1.0):
    q = part(dense(pts), u)
    if len(q) > 1:
        poly(ctx, q, False); stroke(ctx, c, lw, a, cap="butt", dash=list(dash))


# ------------------------------------------------------------------ text
def font(ctx, role="sans", size=40, bold=False, italic=False):
    ctx.select_font_face(FONTS.get(role, role), cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def text_w(ctx, s, role="sans", size=40, bold=False, italic=False, track=0.0):
    font(ctx, role, size, bold, italic)
    return ctx.text_extents(s).x_advance + track * size * max(0, len(s) - 1)


def fit(ctx, s, max_w, role="sans", size=40, bold=False, italic=False, track=0.0):
    """Largest size <= size at which s fits max_w. Shrink text; never let it spill out of a card."""
    w = text_w(ctx, s, role, size, bold, italic, track)
    return size if w <= max_w else size * max_w / w


def text(ctx, s, x, y, size=40, c="#ffffff", role="sans", bold=False, italic=False, align="left", a=1.0,
         track=0.0, max_w=None, shadow=None):
    """Draw one line. y is the baseline. track = letter-spacing in ems. Returns the drawn width."""
    if not s or a <= 0: return 0
    if max_w: size = fit(ctx, s, max_w, role, size, bold, italic, track)
    w = text_w(ctx, s, role, size, bold, italic, track)
    x0 = x - w / 2 if align == "center" else x - w if align == "right" else x
    for col, dx, dy, al in ([(shadow[0], shadow[1], shadow[2], a * (shadow[3] if len(shadow) > 3 else .6))] if shadow else []) + [(c, 0, 0, a)]:
        src(ctx, col, al); cx = x0 + dx
        if track:
            for ch in s:
                ctx.move_to(cx, y + dy); ctx.show_text(ch); cx += ctx.text_extents(ch).x_advance + track * size
        else:
            ctx.move_to(cx, y + dy); ctx.show_text(s)
    ctx.new_path()          # show_text leaves a current point; clear it so the next arc does not grow a stray line
    return w


def wrap(ctx, s, max_w, role="sans", size=40, bold=False, italic=False):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if text_w(ctx, t, role, size, bold, italic) <= max_w or not cur: cur = t
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines


def typed(s, u):
    """Typewriter reveal of s for progress u."""
    return s[:int(round(len(s) * clamp(u)))]


def text_block(ctx, s, x, y, max_w, size=40, c="#ffffff", role="sans", lh=1.3, u=1.0, align="left", a=1.0, **kw):
    """Wrapped paragraph with optional type-on (u). Returns [(line, x0, baseline_y, width)] for exact underlines."""
    lines = wrap(ctx, s, max_w, role, size, kw.get("bold", False), kw.get("italic", False))
    n = int(round(sum(len(l) for l in lines) * clamp(u))); out = []
    for i, l in enumerate(lines):
        show = l[:max(0, n)]; n -= len(l); yy = y + i * size * lh
        w = text_w(ctx, l, role, size, kw.get("bold", False), kw.get("italic", False))
        x0 = x + (max_w - w) / 2 if align == "center" else x
        text(ctx, show, x0, yy, size, c, role, a=a, **kw)
        out.append((l, x0, yy, w))
    return out


def count(v0, v1, u, fmt="{:,.0f}"):
    """Rolling counter text."""
    return fmt.format(v0 + (v1 - v0) * ease_out(u, 3))


# ------------------------------------------------------------------ layers, blur, light
def layer(w=W, h=H, alpha=True):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32 if alpha else cairo.FORMAT_RGB24, int(w), int(h))
    return s, cairo.Context(s)


def halve(s, times=1):
    for _ in range(times):
        w, h = max(1, s.get_width() // 2), max(1, s.get_height() // 2)
        d, c = layer(w, h); c.scale(w / s.get_width(), h / s.get_height())
        c.set_source_surface(s, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint(); s = d
    return s


def paint(ctx, s, x=0, y=0, a=1.0, scale=1.0, op=None):
    ctx.save()
    if op: ctx.set_operator(op)
    ctx.translate(x, y); ctx.scale(scale, scale); ctx.set_source_surface(s, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR); ctx.paint_with_alpha(clamp(a)); ctx.restore()


def blurred(draw, w, h, blur=3):
    """Run draw(ctx) on a small layer and return (surface, scale) to paint back soft. blur = number of halvings."""
    k = 2 ** blur; s, c = layer(w / k + 2, h / k + 2); c.scale(1 / k, 1 / k); draw(c)
    return s, k


def soft(ctx, draw, blur=3, a=1.0, w=W, h=H, op=None):
    """Draw something out of focus / as a soft shadow or glow. Works in the current transform's device space."""
    s, k = blurred(draw, w, h, blur); paint(ctx, s, 0, 0, a, k, op)


def glow(ctx, x, y, r, c, a=0.6):
    """Cheap radial light: lamps, eyes, sonar pings, muzzle flashes."""
    ctx.save(); ctx.set_operator(cairo.OPERATOR_SCREEN)
    ctx.set_source(rad(x, y, 0, r, [(0, c, a), (.4, c, a * .35), (1, c, 0)])); ell(ctx, x, y, r, r); ctx.fill(); ctx.restore()


def drop_shadow(ctx, x, y, w, h, r=10, blur=18, a=0.45, dy=10):
    """Soft rectangular shadow under a card, built from stacked translucent rounded rects (fast, no blur pass)."""
    for i in range(6):
        k = i / 5; rrect(ctx, x - blur * k, y - blur * k + dy, w + 2 * blur * k, h + 2 * blur * k, r + blur * k)
        fill(ctx, "#000000", a * (1 - k) ** 2 * .42)


# ------------------------------------------------------------------ camera
class Cam:
    """2D film camera over a world. keys: [(t, cx, cy, zoom, rot_deg[, ease])]. Zoom eases in log space."""

    def __init__(self, keys=None, hand=0.0, seed=1, bounds=(0, 0, W, H)):
        """bounds = the world rectangle the camera may show; the view is kept inside it so no empty edge ever appears.
        Zoom must be >= screen/world (1.0 for a 1920x1080 world). bounds=None switches the guard off."""
        self.keys = keys or [(0, W / 2, H / 2, 1, 0)]; self.hand = hand; self.seed = seed; self.shakes = []; self.bounds = bounds

    def shake(self, t0, amp=18, dur=0.5):
        self.shakes.append((t0, amp, dur)); return self

    def state(self, t):
        K = self.keys
        k = [(q[0], (q[1], q[2], math.log(q[3]), q[4])) + ((q[5],) if len(q) > 5 else ()) for q in K]
        cx, cy, lz, rot = kf(t, k); z = math.exp(lz)
        if self.hand:
            cx += fbm(t * .35, self.seed) * self.hand / z; cy += fbm(t * .31, self.seed + 5) * self.hand * .7 / z
            rot += fbm(t * .2, self.seed + 9) * self.hand * .012
        for t0, amp, dur in self.shakes:
            p = pulse(t, t0, .03, dur)
            if p > 0:
                cx += noise1(t * 38, 3) * amp * p / z; cy += noise1(t * 41, 7) * amp * p / z
        if self.bounds:
            x0, y0, x1, y1 = self.bounds; r = abs(math.radians(rot))
            hw = (W / 2 * math.cos(r) + H / 2 * math.sin(r)) / z; hh = (W / 2 * math.sin(r) + H / 2 * math.cos(r)) / z
            cx = (x0 + x1) / 2 if 2 * hw >= x1 - x0 else min(max(cx, x0 + hw), x1 - hw)
            cy = (y0 + y1) / 2 if 2 * hh >= y1 - y0 else min(max(cy, y0 + hh), y1 - hh)
        return cx, cy, z, rot

    def apply(self, ctx, t, parallax=1.0):
        """Push the world transform. parallax<1 = far layer (moves less), >1 = foreground."""
        cx, cy, z, rot = self.state(t)
        zz = 1 + (z - 1) * parallax
        ctx.translate(W / 2, H / 2); ctx.rotate(math.radians(rot)); ctx.scale(zz, zz)
        ctx.translate(-(W / 2 + (cx - W / 2) * parallax), -(H / 2 + (cy - H / 2) * parallax))
        return cx, cy, z, rot

    def to_screen(self, t, x, y):
        cx, cy, z, rot = self.state(t); r = math.radians(rot)
        dx, dy = (x - cx) * z, (y - cy) * z
        return W / 2 + dx * math.cos(r) - dy * math.sin(r), H / 2 + dx * math.sin(r) + dy * math.cos(r)


# ------------------------------------------------------------------ film finish (the "graded" look)
_GRAIN, _VIG = {}, {}


def grain(ctx, fi, amount=0.10, size=2, hold=2):
    """Film grain: 6 soft speckle plates, each held for `hold` frames (grain on twos halves the video bitrate),
    painted with plain OVER so it is fast. Keep it subtle: heavy grain makes huge files."""
    if amount <= 0: return
    if size not in _GRAIN:
        plates = []; gh, gw = H // size + 2, W // size + 2
        for k in range(6):
            g = np.random.default_rng(100 + k).normal(0, 1, (gh, gw)); g = (g + np.roll(g, 1, 0) + np.roll(g, 1, 1)) / 1.7   # soften
            al = np.clip(np.abs(g) * 80, 0, 255)
            buf = np.zeros((gh, gw, 4), np.uint8); buf[..., 3] = al; buf[..., :3] = np.where(g > 0, al, 0)[..., None]   # premultiplied
            data = bytearray(buf.tobytes())
            plates.append(cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, gw, gh, gw * 4))
        _GRAIN[size] = plates
    ctx.save(); ctx.scale(size, size); ctx.set_source_surface(_GRAIN[size][(fi // hold) % 6], 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR); ctx.paint_with_alpha(min(1, amount)); ctx.restore()


def vignette(ctx, strength=0.45, c="#000000", inner=0.45):
    key = (strength, c, inner)
    if key not in _VIG:
        s, v = layer(W // 4, H // 4); v.scale(.25, .25)
        v.set_source(rad(W / 2, H / 2, H * inner, math.hypot(W, H) / 2 * 1.05, [(0, c, 0), (.6, c, strength * .35), (1, c, strength)]))
        v.rectangle(0, 0, W, H); v.fill(); _VIG[key] = s
    paint(ctx, _VIG[key], 0, 0, 1, 4)


def bloom(ctx, surface, amount=0.18, thr=0.62):
    """Highlight glow: bright areas are isolated at 1/8 size, blurred and laid back over the frame. Lights and whites bloom."""
    if amount <= 0: return
    q, c = layer(W // 4, H // 4, alpha=False); c.scale(.25, .25); c.set_source_surface(surface, 0, 0)
    c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint()
    h = halve(q, 1); hw, hh = h.get_width(), h.get_height()
    a = np.ndarray((hh, hw, 4), np.uint8, h.get_data()).astype(np.float32) / 255
    al = np.clip((a[..., :3].max(-1) - thr) / (1 - thr), 0, 1) ** 1.4 * min(1.0, amount * 3.2)
    out = np.empty((hh, hw, 4), np.float32); out[..., :3] = a[..., :3] * al[..., None]; out[..., 3] = al
    data = bytearray((out * 255).astype(np.uint8).tobytes())
    g = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, hw, hh, hw * 4)
    g2 = halve(halve(g, 1), 1); m, mc = layer(hw, hh); paint(mc, g, a=.55); paint(mc, g2, 0, 0, .9, hw / g2.get_width())
    paint(ctx, m, 0, 0, 1, W / hw)


def grade(ctx, c, a=0.2, op="soft"):
    """Colour wash over the whole frame. op: soft | multiply | screen | overlay | color (keeps luminance, e.g. sepia)."""
    ops = dict(soft=cairo.OPERATOR_SOFT_LIGHT, multiply=cairo.OPERATOR_MULTIPLY, screen=cairo.OPERATOR_SCREEN,
               overlay=cairo.OPERATOR_OVERLAY, color=cairo.OPERATOR_HSL_COLOR, over=cairo.OPERATOR_OVER)
    ctx.save(); ctx.set_operator(ops[op]); src(ctx, c, a); ctx.rectangle(0, 0, W, H); ctx.fill(); ctx.restore()


def flash(ctx, a, c="#ffffff"):
    if a > 0:
        src(ctx, c, clamp(a)); ctx.rectangle(0, 0, W, H); ctx.fill()


def letterbox(ctx, k=0.1, a=1.0):
    src(ctx, "#000000", a); ctx.rectangle(0, 0, W, H * k); ctx.rectangle(0, H * (1 - k), W, H * k); ctx.fill()


def rgb_split(surface, px=6, slices=0, seed=0):
    """Glitch: shift the red and blue channels apart and tear a few rows. Use on 2-6 frames only."""
    a = np.ndarray((H, W, 4), np.uint8, surface.get_data()); b = a.copy()
    a[..., 2] = np.roll(b[..., 2], px, 1); a[..., 0] = np.roll(b[..., 0], -px, 1)
    r = rng(seed)
    for _ in range(slices):
        y = r.randrange(0, H - 60); h = r.randrange(8, 60); a[y:y + h] = np.roll(a[y:y + h], r.randrange(-80, 80), 1)
    surface.mark_dirty()


FINISH = dict(  # per-style finishing presets: change numbers, not the pipeline
    water=dict(grain=.05, vignette=.50, bloom=.16),
    board=dict(grain=.055, vignette=.62, bloom=.10),
    stick=dict(grain=.045, vignette=.42, bloom=.20),
    empire=dict(grain=.06, vignette=.48, bloom=.08),
    clean=dict(grain=0, vignette=0, bloom=0),
)
