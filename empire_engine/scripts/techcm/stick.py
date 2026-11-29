"""Style 3 - STICKMAN story films: flat 2D stick characters with real acting (IK limbs, planted-foot walks, faces
that read), lit dusk sets, rim light, wet-floor reflections and film-style camera work. Pure Python, no browser.

  Characters: person()  CHARS  walk()
  Sets:       street()  room()  office()  void()  park()
  Props:      table()  chair()  laptop()  phone()  cup()  door()  lamp()  bed()  tree()  bench()  car()  bubble()
  Light/FX:   rim is built into person(); reflect()  rain()  shaft()
"""
import math

from .core import *  # noqa: F401,F403
from .core import cairo

OUT = "#1A1622"
CHARS = dict(   # head, top (hoodie), legs, hair (None | 'short' | 'long' | 'bun' | 'cap'), eye colour
    hero=dict(head="#F3E3C8", top="#E8735A", legs="#2B2D42", hair=None, eye="#1A1622"),
    friend=dict(head="#1C1C22", top="#E0A938", legs="#2B2D42", hair=None, eye="#F4F1E8"),
    woman=dict(head="#F0D6BC", top="#3FA7A0", legs="#3A2F4A", hair="long", haircol="#3A2418", eye="#1A1622"),
    stranger=dict(head="#D9D4CC", top="#4A4E69", legs="#22223B", hair="cap", haircol="#22223B", eye="#1A1622"),
    boss=dict(head="#EBCFB2", top="#2F3E5C", legs="#1F2433", hair="short", haircol="#2A2A2A", eye="#1A1622"),
    kid=dict(head="#F6E2C6", top="#7FB069", legs="#3D405B", hair="short", haircol="#5A3A22", eye="#1A1622"),
    elder=dict(head="#EAD3BC", top="#8D6A9F", legs="#3A3550", hair="bun", haircol="#D9D9D9", eye="#1A1622"),
    villain=dict(head="#101014", top="#5C1A1B", legs="#0E0E12", hair=None, eye="#FF5A4A"),
)
MOODS = dict(   # mouth curve (-1 sad .. 1 smile), mouth open 0..1, brow (-1 angry .. 1 worried/sad), eye size
    neutral=(.15, 0, 0, 1), happy=(1, 0, .15, 1), laugh=(1, .5, .2, .8), sad=(-.8, 0, .9, .9), shock=(0, 1, .7, 1.35), angry=(-.5, .1, -1, .9),
    worried=(-.3, .1, .8, 1.1), smirk=(.6, 0, -.3, .9), tired=(-.2, 0, .4, .6), think=(.05, 0, .35, 1), cry=(-1, .35, 1, .8),
)
HANDS = dict(down=(0, 118), hip=(22, 62), up=(26, -120), wave=(58, -112), point=(118, -6), chin=(26, -44), head=(8, -96),
             phone=(64, 22), call=(34, -58), chest=(30, 10), front=(84, 28), back=(-40, 88), pocket=(16, 72), cover=(22, -70), table=(92, 6))


def _ik(root, tgt, l1, l2, bend):
    """Two-bone IK: joint position between root and target. bend = +1 / -1 picks which way the elbow/knee points."""
    dx, dy = tgt[0] - root[0], tgt[1] - root[1]; d = max(1e-6, min(math.hypot(dx, dy), l1 + l2 - .01))
    a = math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)); b = math.atan2(dy, dx) + a * bend
    end = (root[0] + dx / math.hypot(dx, dy) * d, root[1] + dy / math.hypot(dx, dy) * d) if math.hypot(dx, dy) > l1 + l2 else tgt
    return (root[0] + math.cos(b) * l1, root[1] + math.sin(b) * l1), end


def walk(t, t0, t1, x0, x1, steps=6):
    """Planted-foot walk from x0 to x1 between t0 and t1. Returns the dict person(walk=...) needs, plus 'x' and 'plants'
    (foot-down times for footstep sounds). Feet lock to the ground while the body travels over them."""
    u = seg(t, t0, t1); e = u * u * (3 - 2 * u) if steps > 2 else u       # accelerate, cruise, settle
    e = .5 * (e + u) if steps > 3 else e
    p = e * steps; L = (x1 - x0) / steps; x = x0 + p * L; k = min(seg(p, 0, .8), seg(steps - p, 0, .8))
    feet = []
    for par in (0, 1):
        q = p - par + 1; n = math.floor(q / 2); loc = q - 2 * n
        if loc < 1: fx, lift = x0 + L * (2 * n + par - .5), 0
        else:
            s = loc - 1; ss = s * s * (3 - 2 * s); fx = x0 + L * (2 * n + par - .5) + 2 * L * ss; lift = math.sin(s * math.pi) * 26
        fx = max(min(fx, max(x0, x1) + 12), min(x0, x1) - 12)
        feet.append((lerp(x + (-9 if par == 0 else 9), fx, k), lift * k))
    plants = [t0 + (t1 - t0) * (i + .5) / steps for i in range(steps)]
    return dict(x=x, feet=feet, k=k, phase=p, dir=1 if x1 >= x0 else -1, plants=plants, moving=0 < u < 1)


def person(ctx, x, y, s=1.0, t=0.0, char="hero", face=1, mood="neutral", hands=None, walk=None, look=(0, 0), lean=0.0, sit=False,
           crouch=0.0, talk=False, blink_at=None, rim=None, rim_side=1, a=1.0, hold=None, shadow=True):
    """Stick character, feet on the ground line y, about 300 px tall at s=1.
    face 1 = looks right, -1 = left. mood: a MOODS key or (mouth, open, brow, eye) tuple.
    hands: dict(l=..., r=...) where each is a HANDS key ('wave', 'point', 'phone', ...) or an (x,y) offset from the
      shoulder in the character's own facing (x forward, y down). 'r' is the near arm. Omitted arms hang and swing.
    walk: the dict from walk(); it moves the body and plants the feet (pass its 'x' as x).
    rim = colour of a back-light edge (sun, window, lamp); rim_side 1 = light from the right.
    hold = fn(ctx, hx, hy) drawn in the near hand (cup, phone, bag). Returns key points for props and camera."""
    C = CHARS[char] if isinstance(char, str) else char; M = MOODS[mood] if isinstance(mood, str) else mood
    br = 2.2 * math.sin(t * 1.9 + x * .01); bob = 0; ph = 0
    if walk: bob = -6 * abs(math.sin(walk["phase"] * math.pi)) * walk["k"]; ph = walk["phase"]
    hipy = -148 + crouch * 46 + (64 if sit else 0); shy = hipy - 108 + br * .5; lw = 17
    ctx.save(); ctx.translate(x, y); ctx.scale(s * face, s)
    if shadow: ell(ctx, 0, 4, 78, 13); fill(ctx, "#000000", .22 * a)
    def seg_(p, q, col, w=lw): ctx.move_to(*p); ctx.line_to(*q); stroke(ctx, OUT, w + 6, a); ctx.move_to(*p); ctx.line_to(*q); stroke(ctx, col, w, a)
    def limb(root, tgt, l1, l2, bend, col, w=lw):
        j, e = _ik(root, tgt, l1, l2, bend)
        ctx.move_to(*root); ctx.line_to(*j); ctx.line_to(*e); stroke(ctx, OUT, w + 6, a)
        ctx.move_to(*root); ctx.line_to(*j); ctx.line_to(*e); stroke(ctx, col, w, a); return e
    # feet targets
    if walk: f = [((fx - x) / s * face, -fl) for fx, fl in walk["feet"]]
    elif sit: f = [(58, 0), (78, 0)]
    else: f = [(-16 - crouch * 8, 0), (16 + crouch * 8, 0)]
    hip = (lean * .25, hipy + bob); sh = (lean, shy + bob)
    def hand(k, default):
        v = (hands or {}).get(k, default); v = HANDS[v] if isinstance(v, str) else v
        return sh[0] + v[0], sh[1] + v[1]
    sw = math.sin(ph * math.pi) * 34 * (walk["k"] if walk else 0)
    dl, dr = (-sw - 4, 119 - abs(sw) * .25), (sw + 4, 119 - abs(sw) * .25)      # near full reach: a hanging arm is almost straight
    legc = C["legs"]; dark = shade(legc, -.25)
    hl = limb((sh[0] - 4, sh[1] + 6), hand("l", dl), 62, 60, 1, shade(C["top"], -.22))           # far arm
    for i in (0, 1):
        col = dark if i == 0 else legc
        if sit: j = limb((hip[0], hip[1]), (f[i][0], f[i][1] - 8), 72, 72, -1, col)
        else: limb((hip[0] + (-7 if i == 0 else 7), hip[1]), (f[i][0], f[i][1] - 8), 72, 72, -1, col)
        ell(ctx, f[i][0] + 10, f[i][1] - 6, 22, 10); fs(ctx, "#15131B", OUT, 3, a)
    # torso (hoodie): one soft shape from shoulders to hips
    poly(ctx, spline_pts([(sh[0] - 34, sh[1] - 4), (sh[0] + 34, sh[1] - 4), (hip[0] + 30, hip[1] + 8), (hip[0] - 30, hip[1] + 8)], 6, True)); fs(ctx, C["top"], OUT, 5, a)
    ctx.move_to(sh[0] - 14, sh[1] + 2); ctx.curve_to(sh[0] - 6, sh[1] + 22, sh[0] + 12, sh[1] + 22, sh[0] + 20, sh[1] + 2); stroke(ctx, shade(C["top"], -.25), 5, a)   # hood line
    # head
    hx, hy = sh[0] + 6 + look[0] * 3, sh[1] - 52 + look[1] * 2 + br * .4; R = 46
    seg_((sh[0] + 2, sh[1] - 4), (hx, hy + R - 6), C["head"], 12)
    hc = C.get("haircol", "#2A2118"); hair = C.get("hair")
    if hair == "long": poly(ctx, spline_pts([(hx - R, hy - 8), (hx - R - 8, hy + 60), (hx - 26, hy + 76), (hx - 6, hy + 30), (hx - 10, hy - R)], 5, True)); fs(ctx, hc, OUT, 4, a)
    ell(ctx, hx, hy, R, R); fs(ctx, C["head"], OUT, 5, a)
    if hair in ("short", "long", "bun"):
        ctx.new_path(); ctx.arc(hx, hy, R, math.pi * 1.05, math.pi * 1.92); ctx.curve_to(hx + 18, hy - 22, hx - 24, hy - 26, hx - R + 2, hy - 6); ctx.close_path(); fs(ctx, hc, OUT, 4, a)
        if hair == "bun": ell(ctx, hx - 22, hy - R - 4, 18, 16); fs(ctx, hc, OUT, 4, a)
    elif hair == "cap":
        ctx.new_path(); ctx.arc(hx, hy - 6, R + 2, math.pi, TAU); ctx.close_path(); fs(ctx, hc, OUT, 4, a); rrect(ctx, hx + 6, hy - 14, 62, 12, 6); fs(ctx, hc, OUT, 4, a)
    # face
    mc, mo, bw, es = M; bl = 1.0
    cyc = (t * .31 + x * .013) % 1
    if cyc > .965 or (blink_at and any(0 <= t - b < .12 for b in blink_at)): bl = .12
    ex, ey = hx + 12 + look[0] * 7, hy - 6 + look[1] * 6
    for dx in (-13, 15):
        ell(ctx, ex + dx, ey, 5.2 * es, 7.5 * es * bl); fill(ctx, C["eye"], a)
        if bw: ctx.move_to(ex + dx - 9, ey - 17 + (bw * 5 if dx < 0 else -bw * 5) * (1 if True else 1)); ctx.line_to(ex + dx + 9, ey - 17 + (-bw * 5 if dx < 0 else bw * 5)); stroke(ctx, C["eye"], 3.4, a)
    mo2 = mo if not talk else .25 + .5 * abs(math.sin(t * 11)) * abs(math.sin(t * 4.3))
    mx, my = ex + 2, hy + 20
    if mo2 > .15: ell(ctx, mx, my + 2, 8 + 4 * mo2, 4 + 10 * mo2); fill(ctx, C["eye"], a)
    else: ctx.move_to(mx - 13, my - mc * 3); ctx.curve_to(mx - 5, my + mc * 9, mx + 5, my + mc * 9, mx + 13, my - mc * 3); stroke(ctx, C["eye"], 3.6, a)
    if mood == "cry":
        for dx in (-13, 15): ell(ctx, ex + dx, ey + 14 + (t * 40 % 26), 3, 5); fill(ctx, "#8FD3F4", a)
    if rim:                                                  # back-light edge on head, shoulder and arm: cheap, sells the lighting
        sgn = rim_side * face; ctx.new_path(); ctx.arc(hx, hy, R - 3, -1.1 if sgn > 0 else math.pi - .9, .9 if sgn > 0 else math.pi + 1.1); stroke(ctx, rim, 5, .85 * a)
        ctx.move_to(sh[0] + 31 * sgn, sh[1] + 4); ctx.line_to(hip[0] + 27 * sgn, hip[1]); stroke(ctx, rim, 4, .6 * a)
    hr = limb((sh[0] + 8, sh[1] + 6), hand("r", dr), 62, 60, 1, C["top"])                      # near arm
    if hold: hold(ctx, hr[0], hr[1])
    if (hands or {}).get("r") is not None: ell(ctx, hr[0], hr[1], 10, 10); fs(ctx, C["head"], OUT, 3, a)
    ctx.restore()
    W2 = lambda p: (x + p[0] * s * face, y + p[1] * s)
    return dict(head=W2((hx, hy)), hand_r=W2(hr), hand_l=W2(hl), hip=W2(hip), top=W2((hx, hy - R)))


# ====================================================================== sets (one world each; the camera moves, the set does not)
SKY = dict(dusk=("#3B2F63", "#B3546B", "#F0A35E"), day=("#7EC4E0", "#BFE3EE", "#F4EBD0"), night=("#0E1230", "#232A55", "#4A4F8A"),
           dawn=("#5A5B9A", "#E79A8A", "#FBD49B"), storm=("#2E3340", "#4D5566", "#7A8494"))


def sky(ctx, t, time="dusk", horizon=760, cam_x=0.0):
    a, b, c = SKY[time]; ctx.set_source(lin(0, 0, 0, horizon, [(0, a), (.6, b), (1, c)])); ctx.rectangle(0, 0, W, H); ctx.fill()
    sx = W * .68 - cam_x * .03
    if time in ("dusk", "dawn"): glow(ctx, sx, horizon - 40, 620, "#FFD49A", .55); ell(ctx, sx, horizon - 30, 70, 70); fill(ctx, "#FFE2B0", .95)
    elif time == "day": glow(ctx, sx, 200, 500, "#FFF6D8", .5); ell(ctx, sx, 200, 60, 60); fill(ctx, "#FFF9E6")
    elif time == "night":
        ell(ctx, sx, 190, 54, 54); fill(ctx, "#EDEAD8"); glow(ctx, sx, 190, 380, "#C9D2FF", .3); r = rng(3)
        for _ in range(70): ell(ctx, r.uniform(0, W), r.uniform(0, horizon - 120), 1.6, 1.6); fill(ctx, "#fff", r.uniform(.2, .8) * (.6 + .4 * math.sin(t * 2 + r.uniform(0, 6))))
    r = rng(5)
    for i in range(5):                                       # long flat cloud bands, never puffy balls
        cx = (r.uniform(0, W + 600) + t * (6 + i * 2) - cam_x * .05) % (W + 600) - 300; cy = r.uniform(120, horizon - 220); w = r.uniform(260, 520)
        rrect(ctx, cx, cy, w, 16, 8); fill(ctx, "#ffffff", .13); rrect(ctx, cx + w * .2, cy + 20, w * .6, 12, 6); fill(ctx, "#ffffff", .09)


def street(ctx, t, time="dusk", cam_x=0.0, ground=820, wet=True, lamps=True):
    """City street at dusk: sky, two skyline layers with warm windows, lamps, pavement and a wet road. Characters stand on y=ground+70 .. 960."""
    sky(ctx, t, time, ground - 30, cam_x); r = rng(9); dark = time in ("dusk", "night", "storm")
    for layer_, (par, col, hmin, hmax, al) in enumerate(((.25, mix(SKY[time][1], "#1B1730", .55), 180, 380, 1), (.55, mix(SKY[time][1], "#14111F", .82), 240, 520, 1))):
        bx = -200
        while bx < W + 2600:
            w = r.uniform(130, 260); h = r.uniform(hmin, hmax); sx = bx - cam_x * par
            if -300 < sx < W + 50:
                ctx.rectangle(sx, ground - h, w, h + 4); fill(ctx, col)
                for wy in range(int(ground - h + 28), int(ground - 40), 46):
                    for wx in range(int(sx + 20), int(sx + w - 26), 40):
                        if r.random() < (.38 if dark else .12): ctx.rectangle(wx, wy, 20, 26); fill(ctx, "#FFD08A" if dark else "#DCEFF5", .85 if layer_ else .5)
                        else: r.random()
            else:
                for _ in range(int((h - 68) / 46 + 1) * int((w - 46) / 40 + 1)): r.random(); r.random()
            bx += w + r.uniform(6, 40)
    ctx.rectangle(0, ground, W, 60); fill(ctx, "#3A3550" if dark else "#B9B4A6"); ctx.rectangle(0, ground + 60, W, H - ground - 60); fill(ctx, "#211E33" if dark else "#8E8A80")
    ctx.move_to(0, ground + 60); ctx.line_to(W, ground + 60); stroke(ctx, "#15131F", 5)
    if lamps:
        for i in range(-1, 6):
            lx = i * 620 + 180 - cam_x % 620
            ctx.move_to(lx, ground + 60); ctx.line_to(lx, ground - 330); ctx.line_to(lx + 60, ground - 350); stroke(ctx, "#15131F", 9)
            if dark:
                glow(ctx, lx + 62, ground - 340, 300, "#FFD9A0", .5); ctx.set_source(lin(lx + 62, ground - 340, lx + 62, ground + 60, [(0, "#FFD9A0", .22), (1, "#FFD9A0", 0)]))
                poly(ctx, [(lx + 50, ground - 340), (lx + 74, ground - 340), (lx + 240, ground + 60), (lx - 120, ground + 60)]); ctx.fill()
            rrect(ctx, lx + 44, ground - 354, 40, 14, 6); fill(ctx, "#FFE9BF" if dark else "#DDD")
    if wet and dark:
        for i in range(-1, 6):                               # long soft light smears on the wet road, never discs
            lx = i * 620 + 242 - cam_x % 620; ctx.set_source(lin(0, ground + 60, 0, H, [(0, "#FFD9A0", .30), (1, "#FFD9A0", 0)])); rrect(ctx, lx - 26, ground + 64, 52, H - ground - 60, 20); ctx.fill()
        ctx.set_source(lin(0, ground + 60, 0, H, [(0, SKY[time][2], .22), (1, SKY[time][2], 0)])); ctx.rectangle(0, ground + 60, W, H - ground - 60); ctx.fill()


def room(ctx, t, night=False, wall="#3F3A5C", floor_y=840, window=True, door_x=None, door_u=0.0):
    """Interior: wall, skirting, floor, a window throwing a light shaft, optional door (door_u 0 closed .. 1 open)."""
    ctx.rectangle(0, 0, W, floor_y); fill(ctx, wall if night else shade(wall, .35)); ctx.rectangle(0, floor_y, W, H - floor_y); fill(ctx, "#2A2540" if night else "#8C6E54")
    ctx.rectangle(0, floor_y - 22, W, 22); fill(ctx, shade(wall, -.25))
    if window:
        wx, wy, ww, wh = 1180, 190, 420, 360; lightc = "#C9D2FF" if night else "#FFE2B0"
        ctx.rectangle(wx, wy, ww, wh); ctx.set_source(lin(0, wy, 0, wy + wh, [(0, SKY["night" if night else "dusk"][0]), (1, SKY["night" if night else "dusk"][2])])); ctx.fill()
        ctx.rectangle(wx, wy, ww, wh); stroke(ctx, "#1D1A2B", 12); ctx.move_to(wx + ww / 2, wy); ctx.line_to(wx + ww / 2, wy + wh); ctx.move_to(wx, wy + wh / 2); ctx.line_to(wx + ww, wy + wh / 2); stroke(ctx, "#1D1A2B", 8)
        shaft(ctx, [(wx, wy), (wx + ww, wy), (wx + ww - 380, H), (wx - 560, H)], lightc, .16 + .02 * math.sin(t * .7))
    if door_x is not None: door(ctx, door_x, floor_y, door_u)


def office(ctx, t, night=True, floor_y=840):
    room(ctx, t, night, "#2E3550", floor_y)
    for i in range(3):
        sx = 160 + i * 300; ctx.rectangle(sx, 300, 220, 14); fill(ctx, "#1D1A2B")
        for k in range(6): ctx.rectangle(sx + 12 + k * 33, 300 - 50 - (k * 17 % 30), 24, 50 + (k * 17 % 30)); fill(ctx, ("#E8735A", "#3FA7A0", "#E0A938", "#8D6A9F")[k % 4], .8)


def park(ctx, t, time="day", cam_x=0.0, ground=820):
    sky(ctx, t, time, ground, cam_x)
    for l, (par, col) in enumerate(((.2, "#7FA37A"), (.5, "#5C8A5E"))):
        pts = [(-60, H)] + [(x, ground - 60 + l * 30 - 50 * (noise1((x + cam_x * par) * .003, 30 + l) * .5 + .5)) for x in range(-60, W + 120, 60)] + [(W + 60, H)]
        poly(ctx, pts); fill(ctx, col if time == "day" else shade(col, -.45))
    ctx.rectangle(0, ground, W, H - ground); fill(ctx, "#4E7A4E" if time == "day" else "#243528")
    for i in range(-1, 5): tree(ctx, i * 560 + 200 - cam_x * .8 % 560, ground + 10, 1.0, t + i)


def void(ctx, t, c0="#2A2350", c1="#E79A8A", horizon=860):
    """Symbolic space: open sky, low horizon, a dark drop below. For metaphor beats (a choice, a journey, a loss)."""
    ctx.set_source(lin(0, 0, 0, horizon, [(0, c0), (1, c1)])); ctx.rectangle(0, 0, W, H); ctx.fill()
    ctx.set_source(lin(0, horizon, 0, H, [(0, shade(c0, -.3)), (1, "#0B0914")])); ctx.rectangle(0, horizon, W, H - horizon); ctx.fill()
    ctx.set_source(lin(0, horizon - 120, 0, horizon, [(0, "#FFE2B0", 0), (1, "#FFE2B0", .35)])); ctx.rectangle(0, horizon - 120, W, 120); ctx.fill()


# ====================================================================== props and light
def shaft(ctx, quad, c="#FFE2B0", a=.16):
    ctx.set_source(lin(quad[0][0], quad[0][1], quad[3][0], quad[3][1], [(0, c, a), (1, c, 0)])); poly(ctx, quad); ctx.fill()


def reflect(ctx, draw, ground_y, a=.22):
    """Mirror whatever draw(ctx) paints below ground_y as a soft wet-floor reflection. Call before drawing the real thing."""
    def d(c):
        c.translate(0, 2 * ground_y); c.scale(1, -1); draw(c)
    ctx.save(); ctx.rectangle(0, ground_y, W, H - ground_y); ctx.clip(); soft(ctx, d, blur=2, a=a); ctx.restore()


def rain(ctx, t, amount=1.0, slant=.18, c="#C9D2FF"):
    r = rng(12)
    for i in range(int(170 * amount)):
        x0, sp, ln, ph = r.uniform(-200, W), r.uniform(1500, 2300), r.uniform(26, 60), r.uniform(0, 1)
        y = ((t * sp / H + ph) % 1) * (H + 200) - 100; x = x0 + y * slant
        ctx.move_to(x, y); ctx.line_to(x + ln * slant, y + ln); stroke(ctx, c, 2, .34)


def table(ctx, x, y, w=420, h=150, c="#5A4636"):
    ctx.rectangle(x - w / 2, y - h, w, 18); fs(ctx, c, OUT, 4)
    for lx in (x - w / 2 + 24, x + w / 2 - 24): ctx.move_to(lx, y - h + 18); ctx.line_to(lx, y); stroke(ctx, OUT, 16); ctx.move_to(lx, y - h + 18); ctx.line_to(lx, y); stroke(ctx, c, 10)


def chair(ctx, x, y, flip=False, c="#4A3A5A"):
    k = -1 if flip else 1
    for lx in (x - 44 * k, x + 44 * k): ctx.move_to(lx, y - 92); ctx.line_to(lx, y); stroke(ctx, OUT, 14); ctx.move_to(lx, y - 92); ctx.line_to(lx, y); stroke(ctx, c, 8)
    rrect(ctx, x - 56, y - 104, 112, 18, 6); fs(ctx, c, OUT, 4); rrect(ctx, x - 56 * k - 9, y - 250, 18, 152, 8); fs(ctx, c, OUT, 4)


def laptop(ctx, x, y, t=0.0, on=True, flip=False):
    """Laptop sitting on a surface at y. The screen throws a cool glow when on."""
    k = -1 if flip else 1; rrect(ctx, x - 80, y - 10, 160, 10, 4); fs(ctx, "#C9CCD6", OUT, 3)
    poly(ctx, [(x - 70 * k, y - 10), (x - 96 * k, y - 112), (x + 44 * k, y - 112), (x + 70 * k, y - 10)]); fs(ctx, "#2A2D3A", OUT, 4)
    if on:
        poly(ctx, [(x - 62 * k, y - 18), (x - 84 * k, y - 104), (x + 36 * k, y - 104), (x + 58 * k, y - 18)]); fill(ctx, "#9FE3FF", .9)
        glow(ctx, x - 20 * k, y - 60, 260, "#9FE3FF", .28 + .03 * math.sin(t * 9))


def phone(ctx, hx, hy, on=True):
    """Phone in a hand: pass as hold=phone to person()."""
    rrect(ctx, hx - 10, hy - 30, 22, 40, 5); fs(ctx, "#20222B", OUT, 3)
    if on: rrect(ctx, hx - 7, hy - 26, 16, 30, 3); fill(ctx, "#9FE3FF"); glow(ctx, hx, hy - 12, 90, "#9FE3FF", .35)


def cup(ctx, hx, hy, steam_t=None):
    rrect(ctx, hx - 14, hy - 26, 28, 30, 6); fs(ctx, "#F4F1E8", OUT, 3)
    if steam_t is not None:
        for i in range(2): pts = [(hx - 6 + i * 12 + 6 * math.sin(steam_t * 2 + k + i), hy - 30 - k * 14) for k in range(5)]; poly(ctx, spline_pts(pts, 4), False); stroke(ctx, "#ffffff", 3, .35)


def door(ctx, x, floor_y, u=0.0, c="#6B4F3A", h=430, w=210):
    """Door in a wall, hinge on the left. u 0 = closed, 1 = open (the leaf foreshortens; light spills through)."""
    ctx.rectangle(x - 12, floor_y - h - 12, w + 24, h + 12); fill(ctx, "#1D1A2B")
    if u > 0: ctx.rectangle(x, floor_y - h, w, h); ctx.set_source(lin(x, 0, x + w, 0, [(0, "#FFE2B0", .9 * u), (1, "#F0A35E", .8 * u)])); ctx.fill()
    lw_ = w * (1 - .82 * ease_io(u)); ctx.rectangle(x, floor_y - h, lw_, h); fs(ctx, c, OUT, 4)
    ell(ctx, x + lw_ - 22 * (1 - u * .6), floor_y - h * .48, 8, 8); fs(ctx, "#E0A938", OUT, 3)


def lamp(ctx, x, floor_y, on=True, h=330):
    ctx.move_to(x, floor_y); ctx.line_to(x, floor_y - h); stroke(ctx, OUT, 10); ell(ctx, x, floor_y, 46, 10); fill(ctx, OUT)
    poly(ctx, [(x - 44, floor_y - h), (x + 44, floor_y - h), (x + 70, floor_y - h + 80), (x - 70, floor_y - h + 80)]); fs(ctx, "#F2D9A0" if on else "#6B6470", OUT, 4)
    if on: glow(ctx, x, floor_y - h + 70, 420, "#FFD9A0", .5)


def bed(ctx, x, floor_y, w=560):
    rrect(ctx, x - w / 2, floor_y - 120, w, 70, 14); fs(ctx, "#D9D4E8", OUT, 4); rrect(ctx, x - w / 2, floor_y - 60, w, 60, 8); fs(ctx, "#4A3A5A", OUT, 4)
    rrect(ctx, x - w / 2 - 16, floor_y - 210, 30, 210, 10); fs(ctx, "#4A3A5A", OUT, 4); rrect(ctx, x - w / 2 + 26, floor_y - 150, 130, 44, 20); fs(ctx, "#F4F1E8", OUT, 4)


def tree(ctx, x, y, s=1.0, t=0.0, c="#3F6B4A"):
    sw = 6 * math.sin(t * .8); ctx.move_to(x, y); ctx.line_to(x + sw * .3, y - 190 * s); stroke(ctx, OUT, 26 * s); ctx.move_to(x, y); ctx.line_to(x + sw * .3, y - 190 * s); stroke(ctx, "#5A4030", 18 * s)
    blob(ctx, [(x - 130 * s + sw, y - 220 * s), (x - 90 * s + sw, y - 360 * s), (x + sw, y - 420 * s), (x + 100 * s + sw, y - 350 * s), (x + 130 * s + sw, y - 220 * s), (x + sw, y - 170 * s)]); fs(ctx, c, OUT, 5)


def bench(ctx, x, y, w=360, c="#6B4F3A"):
    rrect(ctx, x - w / 2, y - 110, w, 20, 6); fs(ctx, c, OUT, 4); rrect(ctx, x - w / 2, y - 200, w, 60, 8); fs(ctx, c, OUT, 4)
    for lx in (x - w / 2 + 30, x + w / 2 - 30): ctx.move_to(lx, y - 90); ctx.line_to(lx, y); stroke(ctx, OUT, 14)


def car(ctx, x, y, t=0.0, c="#C8553D", flip=False, lights=True):
    k = -1 if flip else 1; ctx.save(); ctx.translate(x, y - 2 * abs(math.sin(t * 9))); ctx.scale(k, 1)
    poly(ctx, spline_pts([(-250, -40), (-240, -110), (-150, -130), (-90, -210), (90, -210), (160, -130), (250, -110), (256, -40)], 5) + [(256, -40), (-250, -40)]); fs(ctx, c, OUT, 5)
    poly(ctx, [(-76, -196), (-124, -134), (-6, -134), (-6, -196)]); fs(ctx, "#BFE3EE", OUT, 4); poly(ctx, [(10, -196), (10, -134), (136, -134), (84, -196)]); fs(ctx, "#BFE3EE", OUT, 4)
    for wx in (-150, 150): ell(ctx, wx, -40, 46, 46); fs(ctx, "#1A1622", OUT, 5); ell(ctx, wx, -40, 18, 18); fill(ctx, "#8E8A98")
    if lights: glow(ctx, 256, -86, 220, "#FFF1C0", .6); rrect(ctx, 236, -100, 22, 24, 6); fill(ctx, "#FFF6DC")
    ctx.restore()


def bubble(ctx, x, y, w, h, u=1.0, draw=None, tail=(-30, 70), c="#F4F1E8"):
    """Thought / idea bubble that pops in above a head. draw(ctx) paints an icon inside its (0,0,w,h) box. No dialogue text."""
    if u <= 0: return
    k = max(.05, back_out(seg(u, 0, .6), 2.2)); ctx.save(); ctx.translate(x, y); ctx.scale(k, k)
    for i, (dx, rr) in enumerate(((tail[0], 9), (tail[0] * .55, 14))): ell(ctx, dx, h / 2 + tail[1] - i * 26, rr, rr); fs(ctx, c, OUT, 4)
    rrect(ctx, -w / 2, -h / 2, w, h, min(w, h) * .32); fs(ctx, c, OUT, 5)
    if draw: ctx.save(); ctx.translate(-w / 2, -h / 2); ctx.rectangle(0, 0, w, h); ctx.clip(); draw(ctx); ctx.restore()
    ctx.restore()
