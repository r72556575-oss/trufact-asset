"""Style 4 - EMPIRE (rise-and-fall history): a living parchment map with real coastlines, territories that
spread like ink, campaign arrows, battle markers and a rolling year, cut with flat illustrated scenes of
rulers, armies, forts, ships and cities drawn in the same ink-and-wash palette.

  Map:    MapCam  parchment()  basemap()  territory()  city()  route()  marcher()  battle()  sea_label()
          year_plate()  title_card()  compass()  frame()  medallion()
  Scenes: backdrop()  figure()  horse()  army()  ship()  cannon()  fort()  skyline()  flag()  smoke()  tent()  throne()
"""
import math

from . import geo
from .core import *  # noqa: F401,F403
from .core import cairo

INK = "#3A2A1C"
PAPER, PAPER_D, SEA, LAND = "#E9D9B4", "#C9A96E", "#C7C3A4", "#EADFC0"
RED, BLUE, GREEN, GOLD, PURPLE, ORANGE = "#A8392B", "#35607E", "#5C7A46", "#C9962B", "#6B4A7D", "#D0742A"
_PARCH = {}


# ====================================================================== the map
class MapCam:
    """Camera in map space. keys: [(t, lon, lat, width_in_degrees[, ease])]. Width eases in log space = filmic zooms."""

    def __init__(self, keys, hand=5):
        self.keys = keys; self.hand = hand

    def proj(self, t):
        k = [(q[0], (q[1], q[2], math.log(q[3]))) + ((q[4],) if len(q) > 4 else ()) for q in self.keys]
        lon, lat, lw = kf(t, k); w = math.exp(lw); h = w * math.cos(math.radians(lat)) * H / W
        dx, dy = fbm(t * .3, 2) * self.hand, fbm(t * .27, 6) * self.hand
        return geo.Proj((lon - w / 2, lat - h / 2, lon + w / 2, lat + h / 2), (dx, dy, W, H))


def parchment(ctx, tone=PAPER, burn=.55, seed=1):
    """Aged paper: mottled stains, fibres and darkened edges. Built once, then reused every frame."""
    key = (tone, burn, seed)
    if key not in _PARCH:
        s, c = layer(W, H, alpha=False); src(c, tone); c.paint(); r = rng(seed)
        for _ in range(90):
            x, y, rr = r.uniform(0, W), r.uniform(0, H), r.uniform(60, 420); col = r.choice(("#8A6A3A", "#FFF6DC", "#A8793F", "#FFFFFF"))
            c.set_source(rad(x, y, 0, rr, [(0, col, r.uniform(.03, .09)), (1, col, 0)])); c.rectangle(x - rr, y - rr, 2 * rr, 2 * rr); c.fill()
        for _ in range(900):
            x, y, a = r.uniform(0, W), r.uniform(0, H), r.uniform(0, math.pi); l = r.uniform(8, 40)
            c.move_to(x, y); c.line_to(x + math.cos(a) * l, y + math.sin(a) * l); stroke(c, "#6B4A22", .8, r.uniform(.04, .12))
        for fx in (W / 3, 2 * W / 3):
            c.set_source(lin(fx - 14, 0, fx + 14, 0, [(0, "#000", 0), (.5, "#3A2410", .10), (.55, "#fff", .08), (1, "#fff", 0)])); c.rectangle(fx - 14, 0, 28, H); c.fill()
        c.set_source(rad(W / 2, H / 2, H * .42, W * .62, [(0, "#3A2410", 0), (.7, "#3A2410", burn * .35), (1, "#1E1206", burn)])); c.rectangle(0, 0, W, H); c.fill()
        _PARCH[key] = s
    paint(ctx, _PARCH[key])


def basemap(ctx, P, t=0.0, rivers=True, waves=True, land_c=LAND, sea_c=SEA):
    """Sea wash + engraved wave ticks + real land with shaded coasts, lakes and rivers. Call after parchment()."""
    src(ctx, sea_c, .55); ctx.rectangle(0, 0, W, H); ctx.fill()
    if waves:
        b = P.box; step = max(.5, round((b[2] - b[0]) / 26, 1)); lon = math.floor(b[0] / step) * step
        while lon < b[2]:
            lat = math.floor(b[1] / step) * step; i = 0
            while lat < b[3]:
                x, y = P.xy(lon + (step / 2 if int(lat / step) % 2 else 0), lat); k = 9 + 2 * math.sin(t * 1.2 + lon + lat)
                ctx.move_to(x - k, y); ctx.curve_to(x - k / 2, y - 5, x, y + 5, x + k, y); stroke(ctx, "#6E7F86", 1.4, .34); lat += step; i += 1
            lon += step
    ctx.save(); geo.land(ctx, P); ctx.clip(); src(ctx, land_c); ctx.paint()
    for lw, a in ((34, .05), (20, .07), (9, .10)):         # darker band hugging the coast, like old engraved maps
        geo.land(ctx, P); stroke(ctx, "#7A5A2E", lw, a)
    ctx.restore()
    geo.land(ctx, P); stroke(ctx, INK, 2.2, .85)
    geo.lakes(ctx, P); fill(ctx, sea_c, .9, keep=True); stroke(ctx, INK, 1.4, .6)
    if rivers:
        for r in geo.rivers(P):
            if len(r) > 1: poly(ctx, r, False); stroke(ctx, "#5E7F8E", 2.0, .55)


def territory(ctx, P, rings, c=RED, u=1.0, origin=None, t=0.0, a=.5, hatch=True, edge=True):
    """Empire fill clipped to land. u 0..1 spreads it like ink from origin=(lon,lat); run u backwards to shrink it.
    rings = lon/lat polygons: hand-made [[(lon,lat),...]] and/or geo.region([...modern countries or Indian states])."""
    if u <= 0 or not rings: return
    pts = [spline_pts(P.pts(r), 6, True) if len(r) <= 30 else P.pts(r) for r in rings]      # hand-made shapes get soft, organic borders
    allp = [p for r in pts for p in r]; cx = sum(p[0] for p in allp) / len(allp); cy = sum(p[1] for p in allp) / len(allp)
    ox, oy = P.xy(*origin) if origin else (cx, cy); R = max(math.dist((ox, oy), p) for p in allp) * 1.08 + 40
    rr = R * ease_io(u, 2)
    ctx.save(); geo.land(ctx, P); ctx.clip()
    for r in pts: poly(ctx, r)
    ctx.clip()
    if u < 1:
        blob(ctx, [(ox + rr * (1 + .13 * noise1(k * .9 + t * .4, 3)) * math.cos(k * TAU / 22), oy + rr * (1 + .13 * noise1(k * .9 + t * .4, 3)) * math.sin(k * TAU / 22)) for k in range(22)], 4); ctx.clip()
    src(ctx, c, a); ctx.paint()
    if hatch:
        x0, y0, x1, y1 = min(p[0] for p in allp), min(p[1] for p in allp), max(p[0] for p in allp), max(p[1] for p in allp)
        x0, x1 = max(-50, x0), min(W + 50, x1); y0, y1 = max(-50, y0), min(H + 50, y1); k = -(y1 - y0)
        while k < x1 - x0:
            ctx.move_to(x0 + k, y1); ctx.line_to(x0 + k + (y1 - y0), y0); k += 13
        stroke(ctx, shade(c, -.35), 1.3, .22)
    if edge:
        for r in pts: poly(ctx, r)
        stroke(ctx, c, 16, .22, keep=True); stroke(ctx, shade(c, -.3), 3.4, .9)
    if 0 < u < 1:                                        # wet leading edge of the spreading ink
        ell(ctx, ox, oy, rr, rr); stroke(ctx, shade(c, -.2), 7, .35 * (1 - u))
    ctx.restore()


def city(ctx, P, lon, lat, name, u=1.0, kind="dot", side="r", size=38, c=INK):
    """Place marker that pops in, with a haloed label. kind: dot | capital (star ring) | fort (square)."""
    if u <= 0: return
    x, y = P.xy(lon, lat); k = max(.05, back_out(seg(u, 0, .5), 2.4)); r = (11 if kind == "dot" else 15) * k
    if kind == "fort":
        ctx.rectangle(x - r, y - r, 2 * r, 2 * r); fs(ctx, PAPER, c, 3)
        ctx.rectangle(x - r * .4, y - r * .4, r * .8, r * .8); fill(ctx, c)
    else:
        if kind == "capital": ell(ctx, x, y, r * 1.7, r * 1.7); stroke(ctx, RED, 3)
        ell(ctx, x, y, r, r); fs(ctx, RED if kind == "capital" else PAPER, c, 3)
    if name:
        al = seg(u, .35, 1); w = text_w(ctx, name, "sc", size)
        tx = x + 18 if side == "r" else x - 18 - w if side == "l" else x - w / 2
        ty = y + size * .34 if side in "rl" else (y - 20 if side == "t" else y + 20 + size * .7)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2), (-2, 2), (2, -2)): text(ctx, typed(name, al), tx + dx, ty + dy, size, PAPER, "sc", a=.9)
        text(ctx, typed(name, al), tx, ty, size, c, "sc")
    return x, y


def sea_label(ctx, P, lon, lat, name, size=40, a=.6, c="#4D6470", rot=0.0, track=.35, role="serif"):
    """Wide-spaced italic name for seas, or (role='sc') for regions and rival kingdoms."""
    x, y = P.xy(lon, lat); ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(rot))
    text(ctx, name, 0, 0, size, c, role, italic=role == "serif", align="center", a=a, track=track); ctx.restore()


def route(ctx, P, lonlat, c=RED, u=1.0, kind="arrow", width=12, seed=0):
    """Campaign path through lon/lat points (smoothed). kind: arrow | dash (sea route / retreat). Returns its screen points."""
    pts = spline_pts(P.pts(lonlat), 12)
    if kind == "dash": dashes(ctx, pts, c, 5, u, (20, 14))
    else:
        arrow(ctx, [(p[0] + 3, p[1] + 4) for p in pts], "#2A1A0C", width, u, a=.22, seed=seed); arrow(ctx, pts, c, width, u, seed=seed)
    return pts


def marcher(ctx, pts, u, t, kind="horse", s=.34, c=RED):
    """A small rider / ship / banner that travels at the tip of a route. pts = what route() returned."""
    if u <= 0 or u >= 1: return
    (x, y), ang = at(pts, u); flip = math.cos(ang) < 0
    if kind == "ship": ship(ctx, x, y + 8, s * .8, t, flip=flip)
    elif kind == "banner": flag(ctx, x, y, s * 1.6, t, c)
    else: horse(ctx, x, y + 16, s, t, gallop=1, flip=flip, rider=dict(role="soldier", coat=c))


def battle(ctx, P, lon, lat, t, t0, name=None, year=None, c=RED, size=34):
    """Crossed swords slam onto the map with a shock ring and burst. Pair with 'swords' + 'impact' sounds at t0."""
    d = t - t0
    if d < 0: return
    x, y = P.xy(lon, lat); k = max(.05, back_out(clamp(d / .35), 3)); sh = 1 + .25 * math.exp(-d * 7)
    for i in range(2):
        rr = 150 * ease_out(clamp((d - i * .12) / .9)); al = clamp(1 - (d - i * .12) / .9)
        if al > 0: ell(ctx, x, y, rr, rr); stroke(ctx, c, 5, al * .7)
    for i in range(10):
        an = i * TAU / 10 + .3; r0, r1 = 46 * k, (46 + 46 * math.exp(-d * 3)) * k
        ctx.move_to(x + math.cos(an) * r0, y + math.sin(an) * r0); ctx.line_to(x + math.cos(an) * r1, y + math.sin(an) * r1); stroke(ctx, c, 4, clamp(1.2 - d))
    ell(ctx, x, y, 34 * k * sh, 34 * k * sh); fs(ctx, PAPER, c, 4)
    for sg in (-1, 1):
        ctx.save(); ctx.translate(x, y); ctx.rotate(sg * math.radians(42)); ctx.scale(k * sh, k * sh)
        poly(ctx, [(-3, 26), (-3, -20), (0, -30), (3, -20), (3, 26)]); fs(ctx, "#E8E2D2", INK, 2)
        ctx.rectangle(-11, 12, 22, 5); fill(ctx, INK); ctx.restore()
    if name:
        al = seg(d, .25, .8); text(ctx, name, x + 52, y - 4, size, INK, "sc", a=al, shadow=(PAPER, 0, 0, 1))
        if year: text(ctx, str(year), x + 52, y + size * .9, size * .8, c, "serif", italic=True, a=al)


def year_plate(ctx, value, x=90, y=70, label=None, u=1.0, w=420):
    """Top-left cartouche with the year. Animate value yourself: int(lerp(1299, 1453, smooth(u)))."""
    al = seg(u, 0, .4); k = max(.05, back_out(seg(u, 0, .5)))
    ctx.save(); ctx.translate(x + w / 2, y + 80); ctx.scale(k, k); ctx.translate(-w / 2, -80)
    drop_shadow(ctx, 0, 0, w, 160, 8, 14, .35, 6)
    rrect(ctx, 0, 0, w, 160, 8); fs(ctx, "#F3E7C6", INK, 3, al); rrect(ctx, 9, 9, w - 18, 142, 5); stroke(ctx, INK, 1.4, al)
    text(ctx, str(value), w / 2, 104 if label else 116, 104, RED, "title", align="center", a=al, max_w=w - 44)
    if label: text(ctx, label, w / 2, 140, 24, INK, "sc", align="center", a=al, track=.18, max_w=w - 36)
    ctx.restore()


def title_card(ctx, title, sub=None, u=1.0, y=H / 2, c=RED):
    """Centre ribbon cartouche for the film title or a chapter name."""
    if u <= 0: return
    e = ease_out(seg(u, 0, .5), 4); w = 1180 * e; h = 190
    ctx.save(); ctx.translate(W / 2, y)
    drop_shadow(ctx, -w / 2, -h / 2, w, h, 6, 24, .5, 12)
    for sg in (-1, 1):
        poly(ctx, [(sg * w / 2, -h / 2 + 34), (sg * (w / 2 + 70), -h / 2 + 34), (sg * (w / 2 + 40), 17), (sg * (w / 2 + 70), h / 2 + 0), (sg * w / 2, h / 2)]); fs(ctx, shade(c, -.3), INK, 3)
    ctx.rectangle(-w / 2, -h / 2, w, h); fs(ctx, c, INK, 3)
    ctx.rectangle(-w / 2 + 12, -h / 2 + 12, max(0, w - 24), h - 24); stroke(ctx, "#F3E7C6", 2, .8)
    ctx.rectangle(-w / 2, -h / 2, w, h); ctx.clip()
    text(ctx, title, 0, 18 if sub else 30, 92, "#F7EED6", "title", align="center", a=seg(u, .35, .8), max_w=1080)
    if sub: text(ctx, sub, 0, 66, 30, "#F7EED6", "sc", align="center", a=seg(u, .5, 1), track=.25, max_w=1050)
    ctx.restore()


def compass(ctx, x, y, r=80, t=0.0, a=.8):
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(2 * math.sin(t * .5)))
    ell(ctx, 0, 0, r, r); stroke(ctx, INK, 2, a); ell(ctx, 0, 0, r * .78, r * .78); stroke(ctx, INK, 1, a)
    for i in range(8):
        ctx.save(); ctx.rotate(i * math.pi / 4); l = r * (1.15 if i % 2 == 0 else .6)
        poly(ctx, [(0, -l), (r * .12, 0), (0, r * .12 if False else 0), (-r * .12, 0)]); fs(ctx, RED if i == 0 else (INK if i % 2 == 0 else PAPER), INK, 1.4, a); ctx.restore()
    text(ctx, "N", 0, -r * 1.25, r * .36, INK, "sc", align="center", a=a); ctx.restore()


def frame(ctx, a=.9, m=34):
    """Double ink border with corner squares: makes every map frame look like a plate from an atlas."""
    ctx.rectangle(m, m, W - 2 * m, H - 2 * m); stroke(ctx, INK, 4, a); ctx.rectangle(m + 12, m + 12, W - 2 * m - 24, H - 2 * m - 24); stroke(ctx, INK, 1.4, a)
    for cx, cy in ((m, m), (W - m, m), (m, H - m), (W - m, H - m)):
        ctx.rectangle(cx - 12, cy - 12, 24, 24); fs(ctx, RED, INK, 2.4, a)


def medallion(ctx, x, y, r, u, role="sultan", name=None, sub=None, t=0.0, c=GOLD, **fig):
    """Round portrait frame with a ruler's bust and a name ribbon. Pops in with overshoot."""
    if u <= 0: return
    k = max(.05, back_out(seg(u, 0, .45), 2)); ctx.save(); ctx.translate(x, y); ctx.scale(k, k)
    drop_shadow(ctx, -r, -r, 2 * r, 2 * r, r, 20, .5, 10)
    ell(ctx, 0, 0, r, r); fs(ctx, "#F3E7C6", INK, 4); ctx.save(); ell(ctx, 0, 0, r - 6, r - 6); ctx.clip()
    ctx.set_source(lin(0, -r, 0, r, [(0, "#D9C28E"), (1, "#B78F4E")])); ctx.paint()
    figure(ctx, 0, r * 2.42, r / 95, t, role=role, pose="stand", **fig); ctx.restore()
    ell(ctx, 0, 0, r, r); stroke(ctx, c, 9); ell(ctx, 0, 0, r + 7, r + 7); stroke(ctx, INK, 2.4); ell(ctx, 0, 0, r - 6, r - 6); stroke(ctx, INK, 2)
    if name:
        al = seg(u, .4, .9); w = max(r * 2.3, text_w(ctx, name, "sc", r * .34) + 60); h = r * .5
        poly(ctx, [(-w / 2 - 22, r * .82), (w / 2 + 22, r * .82), (w / 2, r * .82 + h / 2), (w / 2 + 22, r * .82 + h), (-w / 2 - 22, r * .82 + h), (-w / 2, r * .82 + h / 2)]); fs(ctx, RED, INK, 3, al)
        text(ctx, name, 0, r * .82 + h * .68, r * .34, "#F7EED6", "sc", align="center", a=al)
        if sub: text(ctx, sub, 0, r * .82 + h + r * .34, r * .25, INK, "serif", italic=True, align="center", a=al, shadow=(PAPER, 0, 0, 1))
    ctx.restore()


# ====================================================================== illustrated scenes
ROLES = dict(   # hat, coat colour, robe length (0 short .. 1 floor), extras. Add your own with ROLES["name"] = dict(...)
    sultan=dict(hat="turban_big", coat="#8E2F2B", robe=1.0, trim=GOLD, beard="full", sash="#2F4F6B"),
    janissary=dict(hat="bork", coat="#B33A2E", robe=.72, trim="#E9E1CC", weapon="musket", beard="mous"),
    soldier=dict(hat="helmet", coat="#3C5A73", robe=.55, weapon="spear", shield=True),
    archer=dict(hat="cap", coat="#5C7A46", robe=.5, weapon="bow"),
    mughal=dict(hat="turban", coat="#E6DCC3", robe=.92, trim=GOLD, sash="#B33A2E", beard="full"),
    maratha=dict(hat="pagri", coat="#EFE7D3", robe=.6, sash=ORANGE, weapon="sword", beard="mous"),
    rajput=dict(hat="pagri", coat="#C7462E", robe=.62, sash=GOLD, weapon="sword", shield=True, beard="mous"),
    chola=dict(hat="crown", coat="#B5892E", robe=.5, bare=True, weapon="spear"),
    british=dict(hat="shako", coat="#B5281E", robe=.42, trim="#EFE7D3", weapon="musket", legs="#EFE7D3"),
    king=dict(hat="crown", coat="#5B2A6E", robe=1.0, trim=GOLD, beard="full", cape="#8E2F2B"),
    knight=dict(hat="helm", coat="#8A8F96", robe=.5, weapon="sword", shield=True),
    mongol=dict(hat="fur", coat="#6E5A3A", robe=.6, weapon="bow", beard="mous"),
    queen=dict(hat="veil", coat="#7A2E4E", robe=1.0, trim=GOLD),
    scholar=dict(hat="turban", coat="#3E5C4B", robe=1.0, beard="full", weapon="scroll"),
    peasant=dict(hat="cap", coat="#8C7A56", robe=.55),
    merchant=dict(hat="turban", coat="#2F5D62", robe=.85, sash=GOLD, beard="mous"),
)
SKINS = ("#D9A679", "#C48E62", "#E8BE94", "#A9744C")


def figure(ctx, x, y, s=1.0, t=0.0, role="soldier", pose="stand", flip=False, arm=None, skin=0, a=1.0, **over):
    """Flat cut-out character, feet at (x,y), 260 px tall at s=1. pose: stand | walk | raise | point | sit | ride | bow.
    arm = near-arm angle in degrees (0 down, 90 forward, 160 up) to override the pose. Any ROLES key can be overridden,
    e.g. figure(..., role='soldier', coat='#444', weapon='sword')."""
    R = dict(ROLES[role]); R.update(over); sk = SKINS[skin % 4]; coat = R["coat"]; trim = R.get("trim", shade(coat, -.25))
    walk = math.sin(t * 6.5) if pose == "walk" else 0; bob = (abs(math.cos(t * 6.5)) * 5 if pose == "walk" else 2 * math.sin(t * 1.7 + x * .01))
    ctx.save(); ctx.translate(x, y); ctx.scale(-s if flip else s, s)
    if pose == "bow": ctx.translate(0, 0)
    hip = -112 if pose not in ("sit", "ride") else -96; lean = 22 if pose == "bow" else 0
    def limb(px, py, ang, ln, w, col, hand=None):
        ctx.save(); ctx.translate(px, py); ctx.rotate(math.radians(ang)); rrect(ctx, -w / 2, 0, w, ln, w / 2); fs(ctx, col, INK, 2.6, a)
        if hand: ell(ctx, 0, ln, w * .56, w * .56); fs(ctx, hand, INK, 2.2, a)
        ctx.restore()
    legc = R.get("legs", shade(coat, -.35))
    if pose == "sit":
        for fx in (58, 84): ell(ctx, fx, -4, 20, 9); fs(ctx, "#2A1E14", INK, 2.2, a)
    elif pose == "ride":
        limb(4, hip, -18, 92, 22, legc)
    else:
        limb(-12, hip, -18 * walk, 114, 24, legc); limb(12, hip, 18 * walk, 114, 24, legc)
        for fx, fa in ((-12, -18 * walk), (12, 18 * walk)):
            fxx = fx + math.sin(math.radians(-fa)) * 114; ell(ctx, fxx + 8, -2 - (6 if abs(fa) > 9 and fx * walk > 0 else 0), 20, 9); fs(ctx, "#2A1E14", INK, 2.2, a)
    ctx.translate(0, -bob + (58 if pose == "sit" else 0)); ctx.rotate(math.radians(lean))
    if R.get("cape"): poly(ctx, [(-34, -212), (-58, hip + 96), (-20, hip + 80), (0, -212)]); fs(ctx, R["cape"], INK, 2.6, a)
    far = arm if arm is not None else dict(walk=-22 * walk, raise_=0).get(pose, 6)
    limb(-26, -206, 14 - (22 * walk if pose == "walk" else 0), 84, 20, shade(coat, -.18), sk)                       # far arm
    rl = hip + 4 + (-hip - 6) * R["robe"] * (.55 if pose in ("sit", "ride") else 1)                               # robe hem y
    if pose == "sit":
        poly(ctx, spline_pts([(-36, -214), (-46, -130), (-48, -66), (20, -62), (96, -62), (100, -150), (60, -160), (40, -150), (36, -214)], 4)); fs(ctx, coat, INK, 2.8, a)
        ctx.move_to(0, -210); ctx.line_to(4, -150); stroke(ctx, trim, 5, a); ctx.move_to(-46, -68); ctx.line_to(96, -66); stroke(ctx, trim, 6, a, cap="butt")
    else:
        poly(ctx, spline_pts([(-36, -214), (-44, hip), (-40 - 14 * R["robe"], rl), (40 + 14 * R["robe"] + 8 * walk, rl), (44, hip), (36, -214)], 4)); fs(ctx, coat, INK, 2.8, a)
        ctx.move_to(0, -210); ctx.line_to(0, rl - 2); stroke(ctx, trim, 5, a); ctx.move_to(-40 - 14 * R["robe"], rl - 5); ctx.line_to(40 + 14 * R["robe"], rl - 5); stroke(ctx, trim, 6, a, cap="butt")
    if R.get("sash"): ctx.rectangle(-45, hip - 16, 90, 20); fs(ctx, R["sash"], INK, 2.4, a)
    if R.get("bare"): rrect(ctx, -36, -216, 72, 80, 20); fs(ctx, sk, INK, 2.6, a)
    if R.get("shield"): ell(ctx, -30, -150, 38, 46); fs(ctx, shade(coat, .25), INK, 3, a); ell(ctx, -30, -150, 12, 14); fs(ctx, GOLD, INK, 2, a)
    # head
    ell(ctx, 4, -244, 30, 32); fs(ctx, sk, INK, 2.8, a)
    b = R.get("beard")
    if b == "full": poly(ctx, spline_pts([(-22, -246), (-20, -214), (6, -196), (30, -216), (32, -246), (18, -232), (-8, -232)], 4, True)); fs(ctx, "#2B2118", INK, 2.2, a)
    elif b == "mous": poly(ctx, spline_pts([(6, -236), (22, -230), (38, -236), (24, -226), (6, -228)], 3, True)); fill(ctx, "#2B2118", a)
    ell(ctx, 20, -250, 3.4, 4); fill(ctx, "#1B140E", a)
    hat = R.get("hat"); hc = R.get("hatc", "#EFE7D3")
    if hat in ("turban", "turban_big", "pagri"):
        k = 1.3 if hat == "turban_big" else 1; hc = R.get("hatc", ORANGE if hat == "pagri" else "#EFE7D3")
        poly(ctx, spline_pts([(-32, -262), (-36 * k, -288), (-10, -306 - 14 * k), (26, -302 - 8 * k), (42 * k, -280), (36, -262), (2, -270)], 5, True)); fs(ctx, hc, INK, 2.8, a)
        for i in range(3): ctx.move_to(-26 + i * 16, -268 - i * 3); ctx.curve_to(-10 + i * 12, -290, 14 + i * 6, -296, 34, -276 - i * 6); stroke(ctx, shade(hc, -.25), 2, a)
        if hat == "turban_big": ell(ctx, 6, -300, 8, 12); fs(ctx, RED, INK, 2, a)
        if hat == "pagri": poly(ctx, [(-30, -284), (-52, -262), (-34, -266)]); fs(ctx, hc, INK, 2.2, a)
    elif hat == "bork": poly(ctx, spline_pts([(-30, -262), (-30, -330), (-6, -344), (-48, -366), (-64, -300), (-44, -300), (-34, -322)], 3, False) + [(-30, -262), (36, -262), (34, -300), (-30, -330)]); fs(ctx, "#F1EBDD", INK, 2.6, a); ctx.rectangle(-32, -272, 70, 12); fs(ctx, GOLD, INK, 2, a)
    elif hat in ("helmet", "helm"):
        poly(ctx, spline_pts([(-30, -256), (-30, -284), (4, -312), (38, -284), (38, -256)], 5)); fs(ctx, "#9AA0A6", INK, 2.8, a); poly(ctx, [(0, -310), (4, -334), (8, -310)]); fs(ctx, "#9AA0A6", INK, 2.2, a)
        if hat == "helm": ctx.rectangle(8, -262, 30, 30); fs(ctx, "#9AA0A6", INK, 2.4, a)
    elif hat == "crown": poly(ctx, [(-28, -264), (-32, -304), (-14, -286), (4, -312), (22, -286), (40, -304), (36, -264)]); fs(ctx, GOLD, INK, 2.8, a)
    elif hat == "shako": ctx.rectangle(-24, -322, 56, 60); fs(ctx, "#1E1A18", INK, 2.6, a); ctx.rectangle(-24, -270, 74, 9); fs(ctx, "#1E1A18", INK, 2.2, a); ell(ctx, 4, -330, 8, 12); fs(ctx, "#EFE7D3", INK, 2, a)
    elif hat == "fur": poly(ctx, spline_pts([(-36, -258), (-38, -292), (4, -306), (44, -292), (42, -258), (4, -270)], 5, True)); fs(ctx, "#5A4126", INK, 2.8, a)
    elif hat == "veil": poly(ctx, spline_pts([(-34, -236), (-40, -280), (4, -292), (40, -280), (30, -262), (-14, -266), (-30, -190), (-44, -150)], 5)); fs(ctx, R.get("hatc", "#E8D9B0"), INK, 2.6, a); poly(ctx, [(-20, -284), (-10, -300), (4, -288), (18, -300), (28, -284)]); fs(ctx, GOLD, INK, 2, a)
    else: poly(ctx, spline_pts([(-30, -262), (-28, -286), (6, -296), (38, -284), (38, -262)], 5)); fs(ctx, shade(coat, -.2), INK, 2.6, a)
    # near arm + weapon
    na = arm if arm is not None else dict(stand=8, walk=22 * walk, raise_=0, point=84, sit=30, ride=62, bow=30).get(pose, 8)
    if pose == "raise": na = 150 + 8 * math.sin(t * 5)
    wpn = R.get("weapon"); ctx.save(); ctx.translate(26, -206); ctx.rotate(math.radians(-na))
    if wpn == "spear" and pose not in ("raise", "point"): ctx.rotate(math.radians(na))        # spear stays upright
    if wpn in ("spear",):
        ctx.move_to(4, 150 if pose not in ("ride",) else 110); ctx.line_to(4, -190); stroke(ctx, "#5A4126", 7, a); poly(ctx, [(-8, -186), (4, -236), (16, -186)]); fs(ctx, "#C9CDD2", INK, 2.2, a)
        ctx.rotate(math.radians(-na) if pose not in ("raise", "point") else 0)
    if wpn == "spear" and pose not in ("raise", "point"): pass
    rrect(ctx, -10, 0, 20, 84, 10); fs(ctx, coat, INK, 2.6, a); ell(ctx, 0, 84, 11, 11); fs(ctx, sk, INK, 2.2, a)
    ctx.translate(0, 84)
    if wpn == "sword": poly(ctx, spline_pts([(-4, 4), (-2, 70), (16, 118), (10, 66), (6, 4)], 4, True)); fs(ctx, "#D5D9DD", INK, 2.2, a); ctx.rectangle(-14, 0, 30, 7); fs(ctx, GOLD, INK, 2, a)
    elif wpn == "musket": ctx.save(); ctx.rotate(math.radians(-82)); ctx.rectangle(-40, -5, 190, 9); fs(ctx, "#4A3420", INK, 2.2, a); ctx.rectangle(60, -4, 100, 5); fill(ctx, "#8C9197", a); ctx.restore()
    elif wpn == "bow": ctx.new_path(); ctx.arc(0, 0, 78, -1.25, 1.25); stroke(ctx, "#5A4126", 6, a); ctx.move_to(78 * math.cos(1.25), 78 * math.sin(1.25)); ctx.line_to(78 * math.cos(1.25), -78 * math.sin(1.25)); stroke(ctx, "#E8E2D2", 1.6, a)
    elif wpn == "scroll": rrect(ctx, -8, -6, 60, 20, 8); fs(ctx, "#F1E7C8", INK, 2.2, a)
    ctx.restore(); ctx.restore()


def horse(ctx, x, y, s=1.0, t=0.0, gallop=1.0, flip=False, c="#6B4A2E", rider=None, a=1.0):
    """Side-view horse, hooves at y. gallop 0 = standing, 1 = full gallop. rider=dict(role=..., coat=...) seats a figure."""
    ph = t * 9 * gallop; bob = 10 * math.sin(ph * 2) * gallop
    ctx.save(); ctx.translate(x, y - bob * .5); ctx.scale(-s if flip else s, s)
    def leg(px, off, front):
        sw = math.sin(ph + off) * 46 * gallop; kn = 26 * max(0, math.cos(ph + off)) * gallop
        ctx.save(); ctx.translate(px, -150); ctx.rotate(math.radians(sw)); rrect(ctx, -11, 0, 22, 82, 10); fs(ctx, shade(c, -.15), INK, 2.6, a)
        ctx.translate(0, 78); ctx.rotate(math.radians((-kn if front else kn) * 1.6)); rrect(ctx, -8, 0, 16, 74, 8); fs(ctx, shade(c, -.15), INK, 2.6, a)
        ctx.rectangle(-10, 66, 20, 12); fs(ctx, "#1E1610", INK, 2, a); ctx.restore()
    leg(-92, 2.4, False); leg(88, .8, True)
    poly(ctx, spline_pts([(-150, -200), (-190, -150 + 30 * math.sin(ph * .5 + 1)), (-220, -70 + 20 * math.sin(ph + 2)), (-176, -120), (-140, -180)], 5, True)); fs(ctx, "#2A1E14", INK, 2.4, a)   # tail
    poly(ctx, spline_pts([(-150, -210), (-60, -236), (60, -234), (130, -216), (150, -170), (110, -128), (-20, -116), (-130, -132), (-160, -170)], 6, True)); fs(ctx, c, INK, 3, a)
    poly(ctx, spline_pts([(88, -226), (150, -330), (196, -350), (252, -306), (256, -276), (214, -280), (176, -262), (150, -190)], 5, True)); fs(ctx, c, INK, 3, a)   # neck + head
    poly(ctx, [(176, -350), (186, -384), (200, -350)]); fs(ctx, c, INK, 2.4, a); ell(ctx, 214, -314, 5, 6); fill(ctx, "#1B140E", a)
    poly(ctx, spline_pts([(96, -236), (150, -336), (176, -352), (150, -290), (120, -224)], 4, True)); fs(ctx, "#2A1E14", INK, 2.2, a)             # mane
    leg(-104, 0, False); leg(100, 3.4, True)
    if rider:
        rrect(ctx, -52, -240, 104, 60, 10); fs(ctx, rider.get("coat", RED), INK, 2.6, a)
        figure(ctx, 0, -142, 1.0, t, pose="ride", a=a, **rider)
    ctx.restore()


def army(ctx, x, y, n=12, t=0.0, role="soldier", rows=2, gap=70, s=.5, march=True, flip=False, banner=None, seed=1, **over):
    """A block of troops (back rows first, slightly smaller and lighter = depth). banner=colour adds standards."""
    r = rng(seed); per = math.ceil(n / rows)
    for row in range(rows - 1, -1, -1):
        k = 1 - row * .1
        for i in range(per):
            fx = x + (i - per / 2) * gap * k + row * gap * .45 + r.uniform(-6, 6)
            figure(ctx, fx, y - row * 34 * s * 2, s * k, t + r.uniform(0, 3), role, "walk" if march else "stand", flip, skin=r.randrange(4), a=1 - row * .12, **over)
            if banner and i % 5 == 2 and row == rows - 1: flag(ctx, fx, y - row * 34 * s * 2 - 250 * s * k, s * 1.5, t + i, banner)


def flag(ctx, x, y, s=1.0, t=0.0, c=RED, emblem=None, shape="rect", pole=260):
    """Waving standard. (x,y) = top of the pole. emblem: None | crescent | sun | stripe.  shape: rect | swallow (bhagwa-style)."""
    ctx.move_to(x, y); ctx.line_to(x, y + pole * s); stroke(ctx, "#4A3420", 6 * s)
    w, h = 150 * s, 96 * s; wv = lambda u: 10 * s * u * math.sin(t * 5 - u * 5)
    top = [(x + w * u, y + 4 + wv(u)) for u in (0, .25, .5, .75, 1)]; bot = [(x + w * u, y + h + wv(u + .1)) for u in (1, .75, .5, .25, 0)]
    if shape == "swallow":
        poly(ctx, [(x, y + 4), (x + w * .5, y + 4 + wv(.5)), (x + w * 1.15, y + h * .2 + wv(1)), (x + w * .66, y + h * .5 + wv(.7)), (x + w * 1.15, y + h * .8 + wv(1.1)), (x + w * .5, y + h + wv(.6)), (x, y + h)])
    else: poly(ctx, spline_pts(top, 4) + spline_pts(bot, 4))
    fs(ctx, c, INK, 2.6)
    cx, cy = x + w * .45, y + h * .5 + wv(.45)
    if emblem == "crescent":
        ell(ctx, cx, cy, h * .26, h * .26); fill(ctx, "#F3E7C6"); ell(ctx, cx + h * .09, cy, h * .21, h * .21); fill(ctx, c)
    elif emblem == "sun":
        ell(ctx, cx, cy, h * .2, h * .2); fill(ctx, GOLD)
    elif emblem == "stripe":
        poly(ctx, [(x, y + h * .4), (x + w, y + h * .4 + wv(1)), (x + w, y + h * .6 + wv(1)), (x, y + h * .6)]); fill(ctx, "#F3E7C6", .9)


def ship(ctx, x, y, s=1.0, t=0.0, kind="galley", flip=False, sail="#EFE4C8", c="#6B4A2E", a=1.0):
    """Sailing ship, waterline at y. kind: galley (oars) | dhow (lateen sail) | galleon (two masts)."""
    bob = 8 * math.sin(t * 1.6 + x * .01); ctx.save(); ctx.translate(x, y + bob * s); ctx.rotate(math.radians(2 * math.sin(t * 1.2 + x * .02))); ctx.scale(-s if flip else s, s)
    bil = 14 * math.sin(t * 1.4)
    if kind == "galley":
        for i in range(9):
            ox = -180 + i * 42; sw = 26 * math.sin(t * 3 + i * .3); ctx.move_to(ox, -28); ctx.line_to(ox - 30 + sw, 54); stroke(ctx, "#4A3420", 5, a)
    masts = ((-10, 300),) if kind != "galleon" else ((-100, 300), (90, 250))
    for mx, mh in masts:
        ctx.move_to(mx, -40); ctx.line_to(mx, -mh - 40); stroke(ctx, "#4A3420", 9, a)
        if kind == "dhow": poly(ctx, spline_pts([(mx, -mh - 30), (mx + 230 + bil, -120), (mx + 30, -60), (mx - 60, -100)], 5, True))
        else: poly(ctx, spline_pts([(mx - 110, -mh - 10), (mx + 110, -mh - 10), (mx + 120 + bil, -mh * .55), (mx + 104, -70), (mx - 104, -70), (mx - 96 + bil, -mh * .55)], 5, True))
        fs(ctx, sail, INK, 2.8, a)
    poly(ctx, spline_pts([(-260, -70), (-220, 10), (-60, 34), (150, 26), (250, -30), (290, -86), (200, -52), (-160, -48)], 6, True)); fs(ctx, c, INK, 3, a)
    ctx.move_to(-200, -30); ctx.line_to(220, -34); stroke(ctx, shade(c, .25), 5, a)
    ctx.restore()


def cannon(ctx, x, y, s=1.0, t=0.0, fire_t=None, flip=False):
    """Field cannon that recoils, flashes and smokes at fire_t. Pair with the 'cannon' sound."""
    d = t - fire_t if fire_t is not None else -1; rec = 26 * math.exp(-d * 5) if d >= 0 else 0
    ctx.save(); ctx.translate(x, y); ctx.scale(-s if flip else s, s); ctx.translate(-rec, 0)
    ctx.save(); ctx.translate(0, -70); ctx.rotate(math.radians(-12)); rrect(ctx, -60, -24, 250, 48, 20); fs(ctx, "#3A3F45", INK, 3); ctx.rectangle(176, -30, 20, 60); fs(ctx, "#2A2E33", INK, 2.6); ctx.restore()
    poly(ctx, [(-150, -30), (20, -60), (20, -40), (-150, 0)]); fs(ctx, "#5A4126", INK, 3)
    ell(ctx, 0, -46, 48, 48); fs(ctx, "#5A4126", INK, 3); ell(ctx, 0, -46, 12, 12); fs(ctx, "#2A1E14", INK, 2)
    for i in range(8): ctx.move_to(0, -46); ctx.line_to(48 * math.cos(i * math.pi / 4 + rec * .05), -46 + 48 * math.sin(i * math.pi / 4 + rec * .05)); stroke(ctx, INK, 3)
    ctx.restore()
    if 0 <= d < 2.5:
        mx = x + (-210 if flip else 210) * s; my = y - 112 * s
        if d < .14: glow(ctx, mx, my, 260 * s, "#FFD27A", .9); poly(ctx, [(mx, my - 20 * s), (mx + (-170 if flip else 170) * s, my - 10 * s), (mx, my + 20 * s)]); fill(ctx, "#FFE9A8")
        smoke(ctx, mx, my, t, fire_t, s * 1.2, drift=(-60 if flip else 60))


def smoke(ctx, x, y, t, t0, s=1.0, drift=30, c="#E9E1D0", n=9, life=3.0, seed=4):
    """Billowing puffs from (x,y) starting at t0. Also good for dust (c='#C9A96E') and campfires."""
    r = rng(seed)
    for i in range(n):
        d = t - t0 - i * .07
        if d <= 0 or d > life: continue
        k = d / life; px = x + drift * d + r.uniform(-30, 30) * s * (1 + d); py = y - (50 + r.uniform(0, 40)) * d * s; rr = (26 + 60 * ease_out(k)) * s * r.uniform(.7, 1.2)
        ell(ctx, px, py, rr, rr * .9); fill(ctx, c, .55 * (1 - k) ** 1.4)


def fort(ctx, x, y, w=700, h=300, style="stone", towers=3, gate=True):
    """Crenellated wall with towers, base at y. style: stone | red (sandstone, Mughal) | desert | dark."""
    c = dict(stone="#B8AE98", red="#B5553A", desert="#D1B07A", dark="#5E5A55")[style]; d = shade(c, -.22)
    def cren(x0, x1, yy, sz=22):
        k = x0
        while k < x1 - sz * .6: ctx.rectangle(k, yy - sz, sz * .62, sz); fs(ctx, c, INK, 2.4); k += sz * 1.12
    ctx.rectangle(x - w / 2, y - h, w, h); fs(ctx, c, INK, 3); cren(x - w / 2, x + w / 2, y - h)
    r = rng(int(w))
    for _ in range(int(w * h / 5200)):
        bx, by = r.uniform(x - w / 2 + 10, x + w / 2 - 50), r.uniform(y - h + 14, y - 20); ctx.rectangle(bx, by, 36, 14); stroke(ctx, d, 1.6, .6)
    for i in range(towers):
        tx = x - w / 2 + (w * i / max(1, towers - 1) if towers > 1 else w / 2); tw, th = w * .12, h * 1.32
        ctx.rectangle(tx - tw / 2, y - th, tw, th); fs(ctx, shade(c, .06), INK, 3); cren(tx - tw / 2 - 6, tx + tw / 2 + 6, y - th)
        rrect(ctx, tx - 9, y - th * .72, 18, 44, 9); fill(ctx, "#2A1E14")
        if style == "red": poly(ctx, spline_pts([(tx - tw / 2, y - th - 22), (tx - tw * .4, y - th - 70), (tx, y - th - 96), (tx + tw * .4, y - th - 70), (tx + tw / 2, y - th - 22)], 5)); fs(ctx, "#EFE4C8", INK, 2.6)
    if gate: poly(ctx, spline_pts([(x - 50, y), (x - 50, y - h * .42), (x, y - h * .6), (x + 50, y - h * .42), (x + 50, y)], 5)); fs(ctx, "#2A1E14", INK, 3)


def skyline(ctx, x, y, s=1.0, style="ottoman", c="#8F7A5C", a=1.0, seed=3):
    """City silhouette on the horizon, base at y, about 1100 px wide at s=1.
    style: ottoman (domes + pencil minarets) | mughal (onion domes + chhatris) | temple (shikhara towers) | europe (spires) | town."""
    r = rng(seed); ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    def box(bx, w, h): ctx.rectangle(bx, -h, w, h); fill(ctx, c, a)
    for i in range(16): box(-550 + i * 70 + r.uniform(-10, 10), r.uniform(50, 90), r.uniform(40, 110))
    if style == "ottoman":
        for bx, rr in ((-120, 150), (160, 100), (-330, 80)):
            box(bx - rr, 2 * rr, rr * .7); ctx.new_path(); ctx.arc(bx, -rr * .7, rr, math.pi, TAU); fill(ctx, c, a); ctx.rectangle(bx - 3, -rr * 1.7 - 36, 6, 40); fill(ctx, c, a)
        for mx in (-300, 40, 290, 420):
            box(mx - 9, 18, 330); poly(ctx, [(mx - 12, -330), (mx, -400), (mx + 12, -330)]); fill(ctx, c, a); box(mx - 16, 32, 8); ctx.rectangle(mx - 16, -250, 32, 8); fill(ctx, c, a)
    elif style == "mughal":
        for bx, rr in ((0, 130), (-300, 70), (300, 70)):
            box(bx - rr * 1.1, rr * 2.2, rr * 1.1); poly(ctx, spline_pts([(bx - rr * .8, -rr * 1.1), (bx - rr, -rr * 1.7), (bx - rr * .5, -rr * 2.3), (bx, -rr * 2.7), (bx + rr * .5, -rr * 2.3), (bx + rr, -rr * 1.7), (bx + rr * .8, -rr * 1.1)], 6)); fill(ctx, c, a)
            ctx.rectangle(bx - 3, -rr * 2.7 - 40, 6, 44); fill(ctx, c, a)
        for mx in (-470, -170, 170, 470):
            box(mx - 12, 24, 250); ctx.new_path(); ctx.arc(mx, -262, 22, math.pi, TAU); fill(ctx, c, a); box(mx - 20, 40, 8)
    elif style == "temple":
        for bx, hh, ww in ((0, 420, 150), (-280, 280, 110), (290, 240, 100)):
            poly(ctx, spline_pts([(bx - ww, 0), (bx - ww * .8, -hh * .55), (bx - ww * .3, -hh * .92), (bx, -hh), (bx + ww * .3, -hh * .92), (bx + ww * .8, -hh * .55), (bx + ww, 0)], 5)); fill(ctx, c, a)
            for k in range(1, 6): ctx.move_to(bx - ww * (1 - k * .14), -hh * k * .16); ctx.line_to(bx + ww * (1 - k * .14), -hh * k * .16); stroke(ctx, shade(c, -.2), 3, a * .7)
            ell(ctx, bx, -hh - 8, 16, 12); fill(ctx, c, a)
    elif style == "europe":
        for bx, hh in ((-200, 300), (60, 380), (330, 260)):
            box(bx - 40, 80, hh * .6); poly(ctx, [(bx - 44, -hh * .6), (bx, -hh), (bx + 44, -hh * .6)]); fill(ctx, c, a)
    ctx.restore()


def throne(ctx, x, y, s=1.0, c="#8E2F2B", trim=GOLD):
    """High-backed throne, base at (x,y). Draw it, then figure(..., pose='sit') at the same (x,y)."""
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    poly(ctx, spline_pts([(-80, 0), (-84, -300), (-50, -360), (0, -384), (50, -360), (70, -300), (70, -120)], 5) + [(70, 0)]); fs(ctx, c, INK, 3)
    poly(ctx, spline_pts([(-62, -110), (-64, -290), (0, -350), (50, -290), (52, -120)], 5)); stroke(ctx, trim, 5)
    rrect(ctx, -92, -70, 210, 70, 8); fs(ctx, shade(c, -.2), INK, 3); rrect(ctx, 96, -150, 26, 90, 8); fs(ctx, trim, INK, 2.6)
    ell(ctx, 0, -388, 16, 16); fs(ctx, trim, INK, 2.4); ctx.restore()


def tent(ctx, x, y, s=1.0, c="#C9B58C", trim=RED):
    poly(ctx, spline_pts([(x - 150 * s, y), (x - 90 * s, y - 110 * s), (x, y - 200 * s), (x + 90 * s, y - 110 * s), (x + 150 * s, y)], 5)); fs(ctx, c, INK, 3)
    poly(ctx, [(x - 26 * s, y), (x, y - 120 * s), (x + 26 * s, y)]); fs(ctx, "#2A1E14", INK, 2.6); ctx.move_to(x, y - 200 * s); ctx.line_to(x, y - 250 * s); stroke(ctx, "#4A3420", 5 * s)
    poly(ctx, [(x, y - 250 * s), (x + 50 * s, y - 236 * s), (x, y - 222 * s)]); fs(ctx, trim, INK, 2)


def backdrop(ctx, t, mood="day", ground_y=820, ground="#B89B62", hills=3, cam_x=0.0):
    """Sky wash + sun + drifting clouds + layered hills + ground, in the map's ink-and-wash palette.
    mood: day | dawn | dusk | night | storm | interior (palace wall with arches)."""
    sk = dict(day=("#E9D7A8", "#F3E9CC", "#F7E3A1"), dawn=("#E8B887", "#F5E2C0", "#FFE2A8"), dusk=("#B96A4A", "#EFC58E", "#FFD08A"),
              night=("#232B45", "#4B5578", "#E9E4CF"), storm=("#5C5F66", "#A7A59A", "#DAD6C8"), interior=("#5A3A2E", "#8A5A42", "#F3D9A0"))[mood]
    ctx.set_source(lin(0, 0, 0, ground_y, [(0, sk[0]), (1, sk[1])])); ctx.rectangle(0, 0, W, H); ctx.fill()
    if mood == "interior":
        for i in range(5):
            ax = 140 + i * 410 - cam_x * .3; poly(ctx, spline_pts([(ax - 150, ground_y), (ax - 150, 330), (ax - 80, 190), (ax, 140), (ax + 80, 190), (ax + 150, 330), (ax + 150, ground_y)], 6)); fs(ctx, "#3E2820", INK, 3, .9)
            glow(ctx, ax, 420, 300, sk[2], .25)
            ctx.rectangle(ax + 150, 120, 110, ground_y - 120); fs(ctx, "#7A4E38", INK, 3); ctx.rectangle(ax + 140, 300, 130, 26); fs(ctx, GOLD, INK, 2.4)
        ctx.rectangle(0, ground_y, W, H - ground_y); fs(ctx, "#6E4638", INK, 3)
        for i in range(-2, 14): poly(ctx, [(i * 180 - cam_x * .6 % 180, ground_y), (i * 180 + 90 - cam_x * .6 % 180, ground_y), (i * 240 + 60 - cam_x * .6 % 180, H), (i * 240 - 80 - cam_x * .6 % 180, H)]); fill(ctx, "#8A5A42", .5 if i % 2 else 0)
        return
    sx, sy = W * .74 - cam_x * .05, 250 if mood != "dusk" else 520
    glow(ctx, sx, sy, 520, sk[2], .5); ell(ctx, sx, sy, 64, 64); fill(ctx, sk[2], .95)
    r = rng(6)
    for i in range(6):
        cx = (r.uniform(0, W + 400) + t * (10 + i * 3) - cam_x * .1) % (W + 400) - 200; cy = r.uniform(90, 360); cw = r.uniform(160, 300)
        for k in range(4): ell(ctx, cx + k * cw * .22, cy + (8 if k % 2 else 0), cw * .26, cw * .11); fill(ctx, "#FFFFFF" if mood not in ("night", "storm") else "#8A8E99", .34)
    for l in range(hills):
        k = (l + 1) / hills; base = ground_y - (hills - l) * 62; col = mix(sk[1], ground, .25 + .6 * k)
        pts = [(-60, H)] + [(x, base - 70 * (1 - k * .4) * (noise1((x + cam_x * (.2 + .5 * k)) * .0022 * (1 + l), 20 + l) * .5 + .5) - 30 * noise1((x + cam_x * k) * .009, 40 + l)) for x in range(-60, W + 120, 60)] + [(W + 60, H)]
        poly(ctx, pts); fill(ctx, shade(col, -.05 * l))
    ctx.rectangle(0, ground_y, W, H - ground_y); fill(ctx, ground)
    ctx.set_source(lin(0, ground_y, 0, H, [(0, "#000", 0), (1, "#3A2410", .35)])); ctx.rectangle(0, ground_y, W, H - ground_y); ctx.fill()
    for i in range(40):
        gx = (r.uniform(0, W + 200) - cam_x) % (W + 200) - 100; gy = r.uniform(ground_y + 14, H - 10); ctx.move_to(gx, gy); ctx.line_to(gx + r.uniform(30, 90), gy); stroke(ctx, shade(ground, -.25), 2.4, .45)
