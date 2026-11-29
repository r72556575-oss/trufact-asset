"""Style 1 - 2D WATER (deep-sea documentary look): flat vector creatures in lit water, top-down shots,
amber wireframe size comparisons, navy blueprint HUD and cream journal cards.

Five visual modes, one function family each:
  Mode 1 cross-section  ocean() seabed() ice() creature() diver() floater() boat() bubbles() splash() particles()
  Mode 2 top-down       ocean_top() creature(mode="top") swimmer_top() ripples()
  Mode 3 size compare   wireframe() dim_bar()
  Mode 4 blueprint HUD  hud_bg() callout() counter() donut() stages() reticle() stamp() creature(mode="blueprint")
  Mode 5 journal card   journal()
"""
import math

from .core import *  # noqa: F401,F403
from .core import cairo

INK = (0.07, 0.09, 0.11)
AMBER, NAVY, CREAM, CRIMSON, CYAN = "#F5C242", "#081B29", "#F2EAD3", "#C93B2B", "#7FE3FF"
PAL = dict(   # sky top, sky low, water top, water mid, water deep, light ray
    ocean=("#64869A", "#BBD0DC", "#2E7D91", "#134B5E", "#061C29", "#C8F2FA"),
    deep=("#3C5666", "#7E99A8", "#184E60", "#0A2C3B", "#04131C", "#A9E0EE"),
    polar=("#8FA9BA", "#DCE8EE", "#3C8CA3", "#18566D", "#07222F", "#E2F7FC"),
    dusk=("#3B2F55", "#E08A5B", "#255E73", "#123C50", "#061723", "#FFD9A8"),
    night=("#0B1424", "#1F3148", "#123748", "#0A2330", "#030C13", "#8FB8D8"),
    river=("#8C9A86", "#D8D6B8", "#5E7F62", "#35523F", "#14231B", "#E6E9B8"),   # murky green: Ganga, Sundarbans, Chambal
)


# ====================================================================== MODE 1: water cross-section
def ocean(ctx, t, surf_y=180, pal="ocean", cam_x=0.0, rays=True, sun=None):
    """Sky + waving surface + depth gradient + swaying light shafts + refraction lines. surf_y<=0 = fully underwater."""
    p = PAL[pal] if isinstance(pal, str) else pal
    if surf_y > 0:
        ctx.set_source(lin(0, 0, 0, surf_y + 20, [(0, p[0]), (1, p[1])])); ctx.rectangle(0, 0, W, surf_y + 20); ctx.fill()
        if sun: glow(ctx, sun[0], sun[1], 420, "#FFF1C9", .55); ell(ctx, sun[0], sun[1], 46, 46); fill(ctx, "#FFF6DD", .95)
    def sy(x): return surf_y + 6 * math.sin(x * .008 + t * 2.2 + cam_x * .005) + 3 * math.sin(x * .021 - t * 1.4)
    if surf_y > 0:
        ctx.move_to(0, H); ctx.line_to(0, sy(0))
        for x in range(0, W + 32, 32): ctx.line_to(x, sy(x))
        ctx.line_to(W, H); ctx.close_path()
    else:
        ctx.rectangle(0, 0, W, H)
    ctx.set_source(lin(0, max(0, surf_y - 10), 0, H, [(0, p[2]), (.5, p[3]), (1, p[4])])); ctx.fill()
    top = max(0, surf_y)
    if rays:
        for i, (bx, wt, wb, op) in enumerate([(260, 95, 250, .09), (580, 135, 320, .12), (940, 85, 230, .08), (1280, 145, 350, .11), (1620, 105, 270, .08)]):
            x1 = (bx + 38 * math.sin(t * .7 + i * 1.3) - cam_x * .25) % (W + 300) - 150; x2 = x1 + 210
            k = op * (.8 + .2 * math.sin(t * 1.1 + i * 2.1))
            ctx.set_source(lin(x1, top, x2, H, [(0, p[5], k), (1, p[5], 0)]))
            poly(ctx, [(x1 - wt / 2, top), (x1 + wt / 2, top), (x2 + wb / 2, H), (x2 - wb / 2, H)]); ctx.fill()
    if surf_y > 0:
        for li in range(1, 6):
            pts = [(x, sy(x) + li * 11 + (5.5 - li * .7) * math.sin(x * .008 + t * 2.2 + li * .4) - 6 * math.sin(x * .008 + t * 2.2)) for x in range(0, W + 32, 32)]
            poly(ctx, pts, False); stroke(ctx, p[5], 3.2 if li == 1 else 1.6, max(.05, .34 - li * .055))
        ctx.set_source(lin(0, surf_y, 0, surf_y + 150, [(0, p[5], .16), (1, p[5], 0)])); ctx.rectangle(0, surf_y, W, 150); ctx.fill()
    return sy


def caustics(ctx, t, y0=0, y1=420, a=.10, c="#C8F2FA", seed=0):
    """Dancing net of light just under the surface (or on the seabed)."""
    for i in range(9):
        pts = [(x, y0 + (y1 - y0) * (i + .5) / 9 + 22 * math.sin(x * .011 + t * 1.3 + i * 1.7 + seed) + 14 * math.sin(x * .027 - t * .9 + i)) for x in range(-20, W + 40, 40)]
        poly(ctx, pts, False); stroke(ctx, c, 2.2, a * (1 - i / 11))


def particles(ctx, t, n=70, seed=3, a=.35, cam_x=0.0, drift=14, top=0):
    """Marine snow: tiny drifting specks in three depth layers. They make still water feel alive."""
    r = rng(seed)
    for i in range(n):
        z = r.choice((.45, .7, 1.0)); x0, y0, ph = r.uniform(0, W), r.uniform(top, H), r.uniform(0, TAU)
        x = (x0 - cam_x * z * .5 + drift * z * t + 18 * math.sin(t * .6 + ph)) % W; y = top + (y0 - top + (6 + 8 * z) * t) % (H - top)
        ell(ctx, x, y, 1.3 + 1.9 * z, 1.3 + 1.9 * z); fill(ctx, "#DDF3F7", a * z * (.6 + .4 * math.sin(t * 2 + ph)))


def seabed(ctx, t, y=900, kind="sand", cam_x=0.0, c=None):
    """Sea floor silhouette. kind: sand | rock | kelp | reef. Draw BEFORE creatures."""
    base = c or "#0B2733"
    pts = [(-40, H + 20)] + [(x, y + 26 * noise1((x + cam_x) * .004, 4) + (60 * abs(noise1((x + cam_x) * .011, 9)) if kind in ("rock", "reef") else 0) * -1) for x in range(-40, W + 80, 40)] + [(W + 40, H + 20)]
    poly(ctx, pts); fill(ctx, base)
    r = rng(11)
    if kind in ("kelp", "reef"):
        for i in range(14):
            bx = (r.uniform(0, W + 400) - cam_x) % (W + 400) - 200; hgt = r.uniform(160, 420); ph = r.uniform(0, 6)
            stem = [(bx + 26 * math.sin(t * .9 + ph + k * .55) * k / 8, y + 10 - hgt * k / 8) for k in range(9)]
            brush(ctx, spline_pts(stem, 4), shade(base, .10 + r.uniform(0, .08)), 18, taper=.6, seed=i)
    if kind == "reef":
        for i in range(10):
            bx = (r.uniform(0, W + 300) - cam_x) % (W + 300) - 150; rr = r.uniform(30, 80)
            blob(ctx, [(bx - rr, y + 20), (bx - rr * .7, y - rr * .6), (bx, y - rr), (bx + rr * .7, y - rr * .5), (bx + rr, y + 20)]); fill(ctx, shade(base, .06))
    caustics(ctx, t, y - 20, y + 120, .05)


def ice(ctx, t, surf_y=180, cam_x=0.0, seed=2):
    """Pack ice floating on the surface (polar stories). Draw after ocean()."""
    r = rng(seed)
    for i in range(7):
        x = (r.uniform(0, W + 500) - cam_x) % (W + 500) - 250; w = r.uniform(170, 420); bob = 4 * math.sin(t * 1.3 + i)
        top = [(x, surf_y - 4 + bob), (x + w * .1, surf_y - r.uniform(18, 38) + bob), (x + w * .5, surf_y - r.uniform(26, 52) + bob), (x + w * .9, surf_y - r.uniform(16, 34) + bob), (x + w, surf_y - 4 + bob)]
        poly(ctx, top + [(x + w * .86, surf_y + 46 + bob), (x + w * .5, surf_y + 70 + bob), (x + w * .12, surf_y + 40 + bob)]); fill(ctx, "#B9DCE8", .55)
        poly(ctx, top); fs(ctx, "#F4FAFC", INK, 2.4)


def bubbles(ctx, x, y, t, t0=0.0, n=9, seed=1, rise=150, spread=46, a=.75):
    """A burst of bubbles released at (x,y) at time t0, wobbling up and fading."""
    r = rng(seed)
    for i in range(n):
        d = t - t0 - r.uniform(0, .9); sz = r.uniform(4, 13); ph = r.uniform(0, 6); sp = r.uniform(.7, 1.3)
        if d <= 0: continue
        yy = y - rise * sp * d - 20 * d * d; xx = x + r.uniform(-spread, spread) * min(1, d) + 9 * math.sin(d * 5 + ph); k = clamp(1 - d / 3.2)
        if k <= 0 or yy < -20: continue
        ell(ctx, xx, yy, sz, sz); stroke(ctx, "#E4F7FB", 2, a * k)
        ell(ctx, xx - sz * .3, yy - sz * .3, sz * .25, sz * .25); fill(ctx, "#ffffff", a * k * .8)


def splash(ctx, x, surf_y, t, t0, size=1.0):
    """Surface break: crown of droplets + spreading rings + foam. Pair with the 'splash' sound at t0."""
    d = t - t0
    if d < 0 or d > 2.2: return
    r = rng(int(x) + 7)
    for i in range(16):
        ang = math.radians(r.uniform(-160, -20)); v = r.uniform(260, 520) * size; px = x + math.cos(ang) * v * d; py = surf_y + math.sin(ang) * v * d + 620 * d * d
        if py < surf_y + 4: ell(ctx, px, py, 5 * size, 7 * size); fill(ctx, "#EAF8FB", clamp(1.4 - d))
    for k in range(3):
        rr = (90 + k * 70) * size * ease_out(clamp((d - k * .15) / 1.6)); al = clamp(1 - (d - k * .15) / 1.6) * .7
        if rr > 0 and al > 0: ell(ctx, x, surf_y + 4, rr, rr * .16); stroke(ctx, "#EAF8FB", 3, al)


def ripples(ctx, x, y, t, n=3, period=1.6, rmax=230, squash=1.0, a=.6, c="#DDF5FA"):
    """Rings expanding forever from a point. squash=1 for top-down, ~0.18 on a side-view surface."""
    for k in range(n):
        u = ((t / period) + k / n) % 1
        ell(ctx, x, y, rmax * u, rmax * u * squash); stroke(ctx, c, 3.2 * (1 - u) + .8, a * (1 - u) ** 1.5)


# ---------------------------------------------------------------------- creatures (one generic swimming rig)
SPEC = dict(
    shark=dict(L=560, top=[(.5, 0), (.44, -.035), (.3, -.075), (.1, -.095), (-.1, -.085), (-.3, -.055), (-.44, -.028), (-.5, -.018)],
               bot=[(.5, 0), (.44, .03), (.3, .07), (.1, .085), (-.1, .07), (-.3, .045), (-.44, .022), (-.5, .014)],
               col=("#5B6B76", "#DCE4E7"), bl=.56, dorsal=[(.08, .125, .14), (-.33, .035, .05)], pect=(.22, .17), pelvic=(-.2, .06),
               tail=("caudal", .2), eye=(.41, .40), gills=.25, mouth=(.11, .62), teeth=True, amp=.055, phase=5.5),
    seal=dict(L=500, top=[(.5, -.005), (.45, -.04), (.36, -.058), (.2, -.085), (0, -.105), (-.2, -.085), (-.38, -.05), (-.5, -.02)],
              bot=[(.5, .01), (.44, .035), (.3, .06), (.1, .095), (-.1, .085), (-.3, .055), (-.45, .025), (-.5, .014)],
              col=("#4D5D66", "#BCCAD1"), bl=.52, pect=(.16, .19), tail=("fluke", .17), eye=(.42, .34), mouth=(.12, .55), teeth=True,
              spots=26, amp=.06, phase=5.0),
    orca=dict(L=600, top=[(.5, 0), (.45, -.045), (.34, -.08), (.15, -.1), (-.05, -.095), (-.25, -.065), (-.42, -.03), (-.5, -.016)],
              bot=[(.5, .012), (.44, .04), (.3, .075), (.1, .09), (-.1, .075), (-.3, .045), (-.44, .02), (-.5, .012)],
              col=("#1B2329", "#EEF2F3"), bl=.66, dorsal=[(.05, .17, .1)], pect=(.24, .15), tail=("fluke", .17), eye=(.40, .52),
              marks=[(.36, .34, .045, .018, "#EEF2F3"), (-.03, .16, .07, .022, "#7C8891")], mouth=(.09, .7), amp=.045, phase=4.6),
    whale=dict(L=760, top=[(.5, 0), (.44, -.04), (.3, -.065), (.1, -.075), (-.1, -.07), (-.3, -.05), (-.44, -.022), (-.5, -.012)],
               bot=[(.5, .02), (.42, .06), (.25, .085), (.05, .08), (-.15, .06), (-.33, .035), (-.45, .015), (-.5, .008)],
               col=("#3F4F5C", "#C9D3D8"), bl=.6, dorsal=[(-.25, .03, .06)], pect=(.2, .22), tail=("fluke", .19), eye=(.37, .5),
               grooves=True, mouth=(.14, .56), amp=.03, phase=4.0),
    dolphin=dict(L=420, top=[(.5, -.005), (.4, -.02), (.34, -.06), (.2, -.085), (0, -.09), (-.2, -.07), (-.4, -.03), (-.5, -.015)],
                 bot=[(.5, .005), (.4, .012), (.33, .04), (.2, .07), (0, .075), (-.2, .055), (-.4, .022), (-.5, .01)],
                 col=("#6F8793", "#DDE5E8"), bl=.58, dorsal=[(-.02, .085, .1)], pect=(.2, .12), tail=("fluke", .17), eye=(.33, .42),
                 mouth=(.15, .5), amp=.06, phase=5.2),
    croc=dict(L=640, top=[(.5, -.008), (.38, -.018), (.3, -.04), (.2, -.05), (0, -.06), (-.15, -.05), (-.3, -.03), (-.42, -.014), (-.5, -.004)],
              bot=[(.5, .008), (.38, .02), (.28, .035), (.1, .05), (-.1, .045), (-.28, .025), (-.42, .01), (-.5, .004)],
              col=("#586A3D", "#C9C79A"), bl=.6, legs=[.16, -.12], tail=("none", 0), eye=(.315, .08), mouth=(.2, .5), teeth=True,
              scutes=(-.45, .26), amp=.07, phase=6.5),
    fish=dict(L=120, top=[(.5, 0), (.36, -.1), (.1, -.16), (-.2, -.11), (-.42, -.04), (-.5, -.03)],
              bot=[(.5, 0), (.36, .09), (.1, .14), (-.2, .09), (-.42, .035), (-.5, .03)],
              col=("#7FA6B5", "#E3EEF1"), bl=.55, dorsal=[(.02, .09, .2)], tail=("caudal", .3), eye=(.36, .4), amp=.09, phase=6.0),
)


def _ip(profile, xn):
    for i in range(len(profile) - 1):
        a, b = profile[i], profile[i + 1]
        if a[0] >= xn >= b[0]: return lerp(a[1], b[1], (a[0] - xn) / (a[0] - b[0] or 1e-9))
    return profile[-1][1]


def creature(ctx, kind, x, y, scale=1.0, t=0.0, angle=0.0, flip=False, jaw=0.0, speed=3.5, mode="full", eye_glow=0.0, amp=1.0, a=1.0):
    """Swimming animal. kind: shark seal orca whale dolphin croc fish (add your own to SPEC).
    mode: full | sil (dark silhouette) | blueprint (cyan line art for HUD) | top (top-down shadow).
    jaw 0..1 opens the mouth; speed sets the tail-beat; amp scales the body wave (0 = stiff, gliding)."""
    S = SPEC[kind]; L = S["L"]
    if mode == "top": return _top(ctx, S, x, y, scale, t, angle, speed, a)
    def wave(xn):
        d = .5 - xn
        return S["amp"] * amp * L * d ** 1.5 * math.sin(t * speed - d * S["phase"])
    def P(xn, yf):   # body point: xn along the body (+.5 nose), yf 0 = back .. 1 = belly
        return xn * L, lerp(_ip(S["top"], xn), _ip(S["bot"], xn), yf) * L + wave(xn)
    sil, bp = mode == "sil", mode == "blueprint"
    dc, bc = (S["col"] if not sil else ("#0A1C26", "#0A1C26")); oc = CYAN if bp else ((.02, .06, .09) if sil else INK); lw = 3.2 if bp else 2.8
    def paintp(col, keep_line=True):
        if bp:
            stroke(ctx, CYAN, 9, .16 * a, keep=True); stroke(ctx, CYAN, lw, a)
        elif keep_line: fill(ctx, col, a, keep=True); stroke(ctx, oc, lw, a)
        else: fill(ctx, col, a)
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(angle)); ctx.scale(-scale if flip else scale, scale)
    slope = math.atan2(wave(-.42) - wave(-.5), .08 * L)
    tx, ty = -.5 * L, lerp(S["top"][-1][1], S["bot"][-1][1], .5) * L + wave(-.5)
    # legs (crocodile) behind the body
    for i, lx in enumerate(S.get("legs", [])):
        bx, by = P(lx, .85); sw = 22 * math.sin(t * speed + i * 2.6)
        ctx.save(); ctx.translate(bx, by); ctx.rotate(math.radians(25 + sw))
        poly(ctx, spline_pts([(-L * .02, 0), (-L * .035, L * .055), (-L * .075, L * .075), (-L * .045, L * .095), (L * .005, L * .07), (L * .02, 0)], 4, True)); paintp(dc); ctx.restore()
    # tail
    kind_t, ts = S["tail"]; s = ts * L
    if kind_t != "none":
        ctx.save(); ctx.translate(tx + 6, ty); ctx.rotate(slope * 1.5)
        if kind_t == "caudal": pts = [(8, -s * .1), (-s * .5, -s * .62), (-s * .86, -s * 1.0), (-s * .46, -s * .04), (-s * .7, s * .72), (-s * .36, s * .42), (8, s * .09)]
        else: pts = [(8, -s * .1), (-s * .5, -s * .2), (-s * .98, -s * .3), (-s * .8, 0), (-s * .98, s * .26), (-s * .5, s * .16), (8, s * .09)]
        poly(ctx, spline_pts(pts, 5, True)); paintp(dc); ctx.restore()
    # far-side pelvic fin
    if "pelvic" in S:
        px, py = P(S["pelvic"][0], .92); q = S["pelvic"][1] * L
        poly(ctx, [(px + q * .5, py - 3), (px - q * .7, py + q * .8), (px - q * .5, py - 2)]); paintp(dc)
    # dorsal fins
    for dx, dh, dw in S.get("dorsal", []):
        bx, by = P(dx, 0); hh, ww = dh * L, dw * L
        poly(ctx, spline_pts([(bx + ww * .55, by + 4), (bx + ww * .1, by - hh * .55), (bx - ww * .55, by - hh), (bx - ww * .5, by - hh * .35), (bx - ww * .72, by + 4)], 5, False) + [(bx - ww * .72, by + 6)]); paintp(dc)
    # body
    top = [P(xn, 0) for xn, _ in S["top"]]; bot = [P(xn, 1) for xn, _ in S["bot"]]
    body = spline_pts(top + bot[::-1][:-1], 6, True)
    poly(ctx, body)
    if bp: paintp(None)
    else:
        fill(ctx, dc, a, keep=True); ctx.save(); ctx.clip()
        if not sil:
            mid = [P(xn, S["bl"]) for xn, _ in S["top"]]
            poly(ctx, spline_pts(mid, 5) + [(p[0], p[1] + 30) for p in bot[::-1]]); fill(ctx, bc, a)
            for mx, my, rx, ry, col in S.get("marks", []):
                cx, cy = P(mx, my); ell(ctx, cx, cy, rx * L, ry * L); fill(ctx, col, a)
            if "spots" in S:
                r = rng(5)
                for _ in range(S["spots"]):
                    cx, cy = P(r.uniform(-.4, .4), r.uniform(.12, .8)); rr = r.uniform(.006, .013) * L; ell(ctx, cx, cy, rr, rr * .8); fill(ctx, "#2C3A42", .55 * a)
            if S.get("grooves"):
                for k in range(5):
                    g = [P(.44 - j * .05, .68 + k * .06) for j in range(7)]; poly(ctx, g, False); stroke(ctx, "#8C9AA2", 1.6, .7 * a)
            # soft top light + belly shade = volume without leaving the flat style
            ctx.set_source(lin(0, -L * .11, 0, L * .1, [(0, "#ffffff", .16), (.45, "#ffffff", 0), (1, "#000000", .16)])); ctx.rectangle(-L, -L, 2 * L, 2 * L); ctx.fill()
        ctx.restore(); poly(ctx, body); stroke(ctx, oc, lw, a)
    if "scutes" in S and not sil:
        x0, x1 = S["scutes"]
        for k in range(15):
            xn = lerp(x0, x1, k / 14); bx, by = P(xn, 0); h2 = L * (.014 if xn > -.2 else .019)
            poly(ctx, [(bx - h2, by + 1), (bx - h2 * .2, by - h2 * 1.5), (bx + h2, by + 1)]); paintp(dc)
    if "gills" in S and not sil:
        for k in range(5):
            gx = S["gills"] - k * .017; p0, p1 = P(gx, .3), P(gx - .008, .66); poly(ctx, [p0, ((p0[0] + p1[0]) / 2 - 5, (p0[1] + p1[1]) / 2), p1], False); stroke(ctx, oc, 2, .8 * a)
    # mouth + hinged lower jaw
    if "mouth" in S and not sil:
        ml, mh = S["mouth"]; nose = P(.5, mh * .9); corner = P(.5 - ml, mh); ja = math.radians(jaw * 30)
        dx, dy = nose[0] - corner[0], nose[1] - corner[1]
        low = (corner[0] + dx * math.cos(ja) - dy * math.sin(ja), corner[1] + dx * math.sin(ja) + dy * math.cos(ja))
        if jaw > .04 and not bp:
            th = (_ip(S["bot"], .5 - ml * .5) - lerp(_ip(S["top"], .5 - ml * .5), _ip(S["bot"], .5 - ml * .5), mh)) * L
            poly(ctx, [corner, nose, low]); fill(ctx, "#3A0D12", a)
            jx, jy = -math.sin(ja) * 0, 0
            poly(ctx, spline_pts([corner, low, (low[0] - dx * .12 - math.sin(ja) * th * .5, low[1] + math.cos(ja) * th * .75), (corner[0] - math.sin(ja) * th, corner[1] + math.cos(ja) * th + 2)], 5, True)); fs(ctx, bc, oc, lw, a)
            if S.get("teeth"):
                for k in range(1, 8):
                    for (ax, ay), (ex, ey), sg in ((corner, nose, 1), (corner, low, -1)):
                        px, py = lerp(ax, ex, k / 8.5), lerp(ay, ey, k / 8.5); tl = L * .016 * (1 if k % 2 else .7)
                        nx, ny = -(ey - ay), (ex - ax); nl = math.hypot(nx, ny) or 1; nx, ny = nx / nl * sg, ny / nl * sg
                        poly(ctx, [(px - L * .006, py), (px + nx * tl, py + ny * tl), (px + L * .006, py)]); fill(ctx, "#F4F1E6", a)
        else:
            poly(ctx, [nose, corner], False); stroke(ctx, oc, lw * .8, a)
    # eye
    if not sil:
        ex, ey = P(*S["eye"]); er = L * .011
        if eye_glow > 0: glow(ctx, ex, ey, er * 9, "#FF3B30", eye_glow)
        ell(ctx, ex, ey, er, er); fill(ctx, CYAN if bp else ("#C81E1E" if eye_glow > .3 else "#0B0F12"), a)
        if not bp: ell(ctx, ex - er * .3, ey - er * .3, er * .3, er * .3); fill(ctx, "#ffffff", .9 * a)
    # near-side pectoral flipper
    if "pect" in S:
        px, py = P(S["pect"][0], .78); q = S["pect"][1] * L
        ctx.save(); ctx.translate(px, py); ctx.rotate(math.radians(22 * math.sin(t * speed * .5 - .5) + 16))
        poly(ctx, spline_pts([(-q * .08, -q * .05), (-q * .06, q * .35), (-q * .3, q * .8), (-q * .56, q), (-q * .3, q * .96), (q * .06, q * .68), (q * .2, q * .12)], 5, True)); paintp(dc); ctx.restore()
    ctx.restore()
    return P


def _top(ctx, S, x, y, scale, t, angle, speed, a):
    """Top-down shadow of the animal gliding below the surface (Mode 2). Blurred = deep; draw it inside soft()."""
    L = S["L"]
    def w(xn): return S["amp"] * 1.4 * L * (.5 - xn) ** 1.5 * math.sin(t * speed - (.5 - xn) * S["phase"])
    half = lambda xn: (_ip(S["bot"], xn) - _ip(S["top"], xn)) * L * .42
    xs = [.5, .44, .3, .1, -.1, -.3, -.44, -.5]
    up = [(xn * L, w(xn) - half(xn)) for xn in xs]; dn = [(xn * L, w(xn) + half(xn)) for xn in xs]
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(angle)); ctx.scale(scale, scale)
    col = "#06202B"
    if "pect" in S:
        q = S["pect"][1] * L; px = S["pect"][0] * L; fl = 10 * math.sin(t * speed * .5)
        for sg in (-1, 1):
            poly(ctx, spline_pts([(px + q * .2, sg * half(S["pect"][0]) * .8 + w(S["pect"][0])), (px - q * .2, sg * (half(S["pect"][0]) + q * .9 + fl) + w(S["pect"][0])), (px - q * .5, sg * (half(S["pect"][0]) + q * .7) + w(S["pect"][0])), (px - q * .2, sg * half(S["pect"][0]) * .8 + w(S["pect"][0]))], 5, True)); fill(ctx, col, a)
    poly(ctx, spline_pts(up + dn[::-1][:-1], 6, True)); fill(ctx, col, a)
    s = max(S["tail"][1], .12) * L; ty = w(-.5)
    poly(ctx, spline_pts([(-.48 * L, ty - 4), (-.5 * L - s * .8, ty - s * .55), (-.5 * L - s * .55, ty), (-.5 * L - s * .8, ty + s * .55), (-.48 * L, ty + 4)], 5, True)); fill(ctx, col, a)
    ctx.restore()


def school(ctx, x, y, t, n=18, seed=1, scale=.5, flip=False, spread=(320, 150), mode="full", a=1.0):
    """A loose school of small fish that breathes and drifts. Good background life and scale reference."""
    r = rng(seed)
    for i in range(n):
        ox, oy, ph = r.uniform(-1, 1) * spread[0], r.uniform(-1, 1) * spread[1], r.uniform(0, 6)
        creature(ctx, "fish", x + ox + 16 * math.sin(t * .8 + ph), y + oy + 10 * math.sin(t * 1.1 + ph * 2), scale * r.uniform(.7, 1.2), t + ph, flip=flip, speed=7, mode=mode, a=a)


def jelly(ctx, x, y, t, s=1.0, c="#E9A6C8", a=.8):
    """Pulsing jellyfish: ambient life for deep or night water."""
    p = .5 + .5 * math.sin(t * 2.2); w, h = 70 * s * (1 + .12 * p), 60 * s * (1 - .1 * p); yy = y - 14 * s * p
    for i in range(7):
        bx = x - w * .7 + i * w * .23; pts = [(bx + 9 * s * math.sin(t * 2 + i + k * .9), yy + 6 + k * 24 * s) for k in range(7)]
        poly(ctx, spline_pts(pts, 4), False); stroke(ctx, c, 2.4 * s, a * .55)
    poly(ctx, spline_pts([(x - w, yy + 8), (x - w * .8, yy - h * .7), (x, yy - h), (x + w * .8, yy - h * .7), (x + w, yy + 8), (x + w * .5, yy + 14), (x, yy + 6), (x - w * .5, yy + 14)], 6, True)); fill(ctx, c, a * .75)
    glow(ctx, x, yy - h * .4, w * 1.6, c, .35)


# ---------------------------------------------------------------------- people and boats
SKIN, SUIT, TANK = "#E3B58C", "#1F2A33", "#F0B429"


def diver(ctx, x, y, t, s=1.0, flip=False, look=0.0, a=1.0):
    """Side-view scuba diver, finning. Emit bubbles() from the returned mouth point every breath."""
    k = math.sin(t * 3.2); ctx.save(); ctx.translate(x, y + 5 * math.sin(t * 1.4)); ctx.scale(-s if flip else s, s); ctx.rotate(math.radians(-6 + look))
    for i, ph in enumerate((0, math.pi)):           # legs + fins
        ka = 16 * math.sin(t * 3.2 + ph); ctx.save(); ctx.translate(-70, 6); ctx.rotate(math.radians(ka))
        rrect(ctx, -110, -11, 116, 22, 11); fs(ctx, SUIT, INK, 2.6, a)
        ctx.translate(-104, 0); ctx.rotate(math.radians(ka * .9)); poly(ctx, [(4, -9), (-70, -24), (-78, 20), (4, 9)]); fs(ctx, "#F0B429" if i else "#D99A1E", INK, 2.6, a); ctx.restore()
    rrect(ctx, -84, -44, 92, 26, 12); fs(ctx, TANK, INK, 2.6, a)                                    # tank
    rrect(ctx, -86, -24, 150, 46, 22); fs(ctx, SUIT, INK, 2.8, a)                                   # torso
    ctx.save(); ctx.translate(40, 8); ctx.rotate(math.radians(24 + 8 * k)); rrect(ctx, 0, -9, 78, 18, 9); fs(ctx, SUIT, INK, 2.6, a)
    ell(ctx, 84, 0, 11, 10); fs(ctx, SKIN, INK, 2.4, a); ctx.restore()                              # arm + hand
    ell(ctx, 84, -8, 27, 27); fs(ctx, SUIT, INK, 2.8, a)                                            # hood
    rrect(ctx, 84, -24, 30, 24, 8); fs(ctx, "#9FD8E8", INK, 2.6, a)                                 # mask
    rrect(ctx, 96, 0, 22, 12, 5); fs(ctx, "#3B4750", INK, 2.2, a)                                   # regulator
    ctx.restore()
    return x + (-108 if flip else 108) * s, y - 2 * s


def floater(ctx, x, surf_y, t, s=1.0, panic=0.0, a=1.0):
    """Person treading water seen from the side: head above the surface, body below. panic 0..1 speeds the limbs."""
    sp = 3 + 5 * panic; bob = 7 * math.sin(t * 2.2); ctx.save(); ctx.translate(x, surf_y + bob); ctx.scale(s, s)
    for sg, ph in ((-1, 0), (1, math.pi)):
        ctx.save(); ctx.translate(sg * 12, 120); ctx.rotate(math.radians(sg * 10 + 20 * math.sin(t * sp + ph))); rrect(ctx, -10, 0, 20, 96, 10); fs(ctx, "#27485C", INK, 2.6, a); ctx.restore()
        ctx.save(); ctx.translate(sg * 30, 34); ctx.rotate(math.radians(sg * (58 + 22 * math.sin(t * sp + ph)))); rrect(ctx, -8, 0, 16, 82, 8); fs(ctx, SKIN, INK, 2.6, a); ctx.restore()
    rrect(ctx, -32, 20, 64, 112, 26); fs(ctx, "#D9483B", INK, 2.8, a)
    ell(ctx, 0, -6, 27, 29); fs(ctx, SKIN, INK, 2.8, a)
    ctx.new_path(); ctx.arc(0, -12, 28, math.pi * 1.02, math.pi * 1.98); ctx.close_path(); fs(ctx, "#2B2118", INK, 2.4, a)
    ctx.restore(); ripples(ctx, x, surf_y + 2, t, 2, 1.4, 150 * s, .14, .5)


def swimmer_top(ctx, x, y, t, s=1.0, heading=0.0, a=1.0):
    """Bird's-eye swimmer doing front crawl, with rings spreading on the surface (Mode 2)."""
    ripples(ctx, x, y, t, 3, 1.8, 260 * s, 1, .45)
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(heading)); ctx.scale(s, s)
    for sg, ph in ((-1, 0), (1, math.pi)):
        ctx.save(); ctx.translate(-70, sg * 13); ctx.rotate(math.radians(sg * 4 + 9 * math.sin(t * 6 + ph))); rrect(ctx, -92, -9, 96, 18, 9); fs(ctx, SKIN, INK, 2.6, a); ctx.restore()
        st = math.sin(t * 3 + ph); ctx.save(); ctx.translate(38, sg * 30); ctx.rotate(math.radians(sg * (8 + 70 * (st * .5 + .5))))
        rrect(ctx, 0, -8, 30 + 62 * (.5 + .5 * math.cos(t * 3 + ph)), 16, 8); fs(ctx, SKIN, INK, 2.6, a); ctx.restore()
    rrect(ctx, -72, -32, 128, 64, 30); fs(ctx, "#D9483B", INK, 2.8, a)
    ell(ctx, 74, 0, 25, 24); fs(ctx, "#2B2118", INK, 2.8, a)
    ctx.restore()


def boat(ctx, x, surf_y, t, s=1.0, kind="fishing", flip=False, a=1.0):
    """Boat riding the surface. kind: dinghy | fishing | ship | canoe. Draw AFTER ocean() so the hull sits in the water."""
    bob = 6 * math.sin(t * 1.7 + x * .01); rock = 2.2 * math.sin(t * 1.3 + x * .01)
    ctx.save(); ctx.translate(x, surf_y + bob); ctx.rotate(math.radians(rock)); ctx.scale(-s if flip else s, s)
    if kind == "canoe":
        poly(ctx, spline_pts([(-170, -22), (-110, 10), (0, 18), (110, 10), (170, -22), (100, -8), (0, -4), (-100, -8)], 5, True)); fs(ctx, "#7A4E2B", INK, 2.8, a)
    elif kind == "dinghy":
        poly(ctx, spline_pts([(-150, -34), (-130, 12), (0, 20), (130, 12), (165, -34), (0, -24)], 5, True)); fs(ctx, "#E06B3A", INK, 2.8, a)
    elif kind == "ship":
        poly(ctx, [(-330, -70), (-290, 26), (280, 26), (350, -70)]); fs(ctx, "#283845", INK, 3, a)
        ctx.rectangle(-330, -70, 680, 14); fs(ctx, "#B6402F", INK, 2.4, a)
        ctx.rectangle(-180, -150, 250, 80); fs(ctx, "#E9E3D2", INK, 2.8, a); ctx.rectangle(-60, -214, 56, 64); fs(ctx, "#B6402F", INK, 2.8, a)
        for i in range(5): ctx.rectangle(-160 + i * 46, -128, 26, 22); fs(ctx, "#8FC6D6", INK, 2, a)
    else:
        poly(ctx, [(-210, -52), (-176, 22), (160, 22), (232, -52)]); fs(ctx, "#2F5D73", INK, 3, a)
        ctx.rectangle(-210, -52, 442, 12); fs(ctx, "#F1E9D6", INK, 2.2, a)
        ctx.rectangle(-110, -122, 130, 70); fs(ctx, "#F1E9D6", INK, 2.8, a); ctx.rectangle(-92, -106, 44, 30); fs(ctx, "#8FC6D6", INK, 2, a)
        ctx.move_to(60, -52); ctx.line_to(60, -190); stroke(ctx, INK, 4, a)
    ctx.restore()
    return x, surf_y + bob


# ====================================================================== MODE 2: top-down water
def ocean_top(ctx, t, pal="ocean", cam=(0, 0)):
    """Looking straight down at open water: gradient, drifting caustic net and glints."""
    p = PAL[pal]; ctx.set_source(rad(W * .5, H * .45, 100, W * .75, [(0, p[2]), (.55, p[3]), (1, p[4])])); ctx.rectangle(0, 0, W, H); ctx.fill()
    for i in range(13):
        pts = [(x, i * 96 - 40 + 30 * math.sin((x + cam[0]) * .007 + t * .9 + i * 1.9) + 18 * math.sin((x + cam[0]) * .019 - t * 1.3 + i)) for x in range(-40, W + 80, 40)]
        poly(ctx, pts, False); stroke(ctx, p[5], 2.4, .085)
    r = rng(8)
    for i in range(40):
        gx, gy, ph = r.uniform(0, W), r.uniform(0, H), r.uniform(0, 6); k = max(0, math.sin(t * 2.2 + ph)) ** 6
        ctx.move_to(gx - 16, gy); ctx.line_to(gx + 16, gy); stroke(ctx, "#ffffff", 2.4, .5 * k)


# ====================================================================== MODE 3: amber wireframe size comparison
_WF = dict(   # polylines in a 0..1 (length) by 0..h box, y down; real length in metres for the label
    autorickshaw=(2.7, .6, [[(.02, .5), (.07, .3), (.2, .27), (.31, .04), (.88, .04), (.97, .2), (.98, .5), (.02, .5)], [(.36, .1), (.34, .3), (.6, .3), (.6, .1), (.36, .1)], [(.64, .1), (.64, .5)], [(.2, .27), (.26, .4), (.22, .5)], [(.64, .3), (.97, .3)]], [(.13, .5, .09), (.82, .5, .09)]),
    car=(3.85, .4, [[(0, .33), (.03, .2), (.2, .17), (.33, .02), (.68, .02), (.83, .17), (.98, .22), (1, .33), (0, .33)], [(.36, .05), (.34, .17), (.52, .17), (.52, .05), (.36, .05)], [(.55, .05), (.55, .17), (.78, .17), (.67, .05), (.55, .05)], [(.52, .17), (.52, .33)]], [(.19, .33, .075), (.8, .33, .075)]),
    suv=(4.45, .41, [[(0, .34), (.02, .17), (.2, .14), (.3, .01), (.82, .01), (.96, .15), (1, .34), (0, .34)], [(.33, .04), (.3, .14), (.5, .14), (.5, .04), (.33, .04)], [(.53, .04), (.53, .14), (.8, .14), (.78, .04), (.53, .04)]], [(.18, .34, .085), (.8, .34, .085)]),
    bus=(11.0, .3, [[(0, .26), (0, .03), (.02, 0), (.98, 0), (1, .04), (1, .26), (0, .26)]] + [[(.04 + i * .092, .04), (.04 + i * .092, .13), (.115 + i * .092, .13), (.115 + i * .092, .04), (.04 + i * .092, .04)] for i in range(10)], [(.14, .26, .04), (.8, .26, .04)]),
    coach=(23.5, .17, [[(0, .15), (0, .01), (1, .01), (1, .15), (0, .15)]] + [[(.03 + i * .06, .04), (.03 + i * .06, .09), (.07 + i * .06, .09), (.07 + i * .06, .04), (.03 + i * .06, .04)] for i in range(16)], [(.08, .15, .015), (.13, .15, .015), (.87, .15, .015), (.92, .15, .015)]),
    bike=(2.1, .55, [[(.18, .4), (.38, .18), (.62, .18), (.82, .4)], [(.38, .18), (.3, .08), (.22, .08)], [(.62, .18), (.72, .06), (.78, .06)], [(.4, .2), (.5, .38), (.62, .2)]], [(.18, .4, .15), (.82, .4, .15)]),
    human=(1.7, 3.3, [[(.5, .55), (.5, 1.9)], [(.1, .95), (.5, .75), (.9, .95)], [(.5, 1.9), (.2, 3.3)], [(.5, 1.9), (.8, 3.3)]], [(.5, .3, .26)]),
    pitch=(20.12, .16, [[(0, 0), (1, 0), (1, .15), (0, .15), (0, 0)], [(.06, 0), (.06, .15)], [(.94, 0), (.94, .15)], [(.0, .06), (.02, .06)], [(1, .06), (.98, .06)]], []),
)
WIRE_M = {k: v[0] for k, v in _WF.items()}   # real lengths in metres: verify with a search before saying a number


def wireframe(ctx, kind, x, y, length_px, u=1.0, t=0.0, c=AMBER, a=1.0):
    """Glowing amber line drawing of a familiar object, drawn on over u. (x,y) = left end of its ground line."""
    m, hgt, lines, wheels = _WF[kind]; s = length_px; pulse_ = .85 + .15 * math.sin(t * 3)
    def glowline(pts, uu, close=False):
        q = part(dense([(x + px * s, y - (hgt - py) * s) for px, py in pts], 10), uu)
        if len(q) > 1:
            poly(ctx, q, False); stroke(ctx, c, 12, .14 * a * pulse_, keep=True); stroke(ctx, c, 3.6, a)
    for i, l in enumerate(lines): glowline(l, stagger(u, i, len(lines), .35))
    for i, (wx, wy, wr) in enumerate(wheels):
        uu = stagger(u, i, max(1, len(wheels)), .4)
        if uu > 0:
            ctx.new_path(); ctx.arc(x + wx * s, y - (hgt - wy) * s, wr * s, -math.pi / 2, -math.pi / 2 + TAU * uu); stroke(ctx, c, 12, .14 * a, keep=True); stroke(ctx, c, 3.6, a)
            ctx.new_path(); ctx.arc(x + wx * s, y - (hgt - wy) * s, wr * s * .35, 0, TAU * uu); stroke(ctx, c, 2.4, a)
    return hgt * s


def dim_bar(ctx, x0, x1, y, label, u=1.0, c=AMBER, size=44, a=1.0):
    """Engineering dimension line with end ticks and a centred label, e.g. '~3.8 M LONG  *  UP TO 500 KG'."""
    e = ease_out(u); mx = (x0 + x1) / 2; xa, xb = lerp(mx, x0, e), lerp(mx, x1, e)
    ctx.move_to(xa, y); ctx.line_to(xb, y); stroke(ctx, c, 3, a)
    for xx in (xa, xb): ctx.move_to(xx, y - 16); ctx.line_to(xx, y + 16); stroke(ctx, c, 3, a)
    w = text_w(ctx, label, "cond", size, True, track=.04)
    w = min(w, (x1 - x0) * 1.6);
    text(ctx, typed(label, seg(u, .35, 1)), mx - w / 2, y + size + 22, size, c, "cond", True, a=a, track=.04, shadow=("#000000", 0, 3, .5))


# ====================================================================== MODE 4: navy blueprint HUD
def hud_bg(ctx, t, title=None, sub=None, u=1.0, grid=60):
    """Engineering sheet: navy field, square grid, four corner brackets, a slow scan line and an optional title block."""
    src(ctx, NAVY); ctx.paint()
    ctx.set_source(rad(W / 2, H / 2, 100, W * .7, [(0, "#12354A", .9), (1, "#12354A", 0)])); ctx.rectangle(0, 0, W, H); ctx.fill()
    for i in range(0, W + grid, grid):
        ctx.move_to(i, 0); ctx.line_to(i, H); stroke(ctx, "#5FA8C8", 1, .22 if (i // grid) % 4 == 0 else .09)
    for j in range(0, H + grid, grid):
        ctx.move_to(0, j); ctx.line_to(W, j); stroke(ctx, "#5FA8C8", 1, .22 if (j // grid) % 4 == 0 else .09)
    sy = (t * 140) % (H + 300) - 150
    ctx.set_source(lin(0, sy - 120, 0, sy, [(0, CYAN, 0), (1, CYAN, .07)])); ctx.rectangle(0, sy - 120, W, 120); ctx.fill()
    m, l = 54, 74 * ease_out(u)
    for cx, cy, sx, sy_ in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
        ctx.move_to(cx + sx * l, cy); ctx.line_to(cx, cy); ctx.line_to(cx, cy + sy_ * l); stroke(ctx, "#ffffff", 5, .95, cap="square")
    if title:
        text(ctx, typed(title, seg(u, 0, .6)), 104, 132, 58, "#ffffff", "cond", True, track=.06)
        if sub: text(ctx, typed(sub, seg(u, .3, 1)), 106, 176, 28, CYAN, "mono", a=.9, track=.05)
        ctx.move_to(104, 196); ctx.line_to(104 + 420 * ease_out(u), 196); stroke(ctx, AMBER, 4)


def callout(ctx, p, q, label, sub=None, u=1.0, c="#ffffff", size=34, side=1):
    """Anatomy pointer: dot on the subject (p), elbow leader to q, then a typed label (+ small sub line). side=-1 puts text left."""
    if u <= 0: return
    e = ease_out(seg(u, 0, .45)); ex = q[0]; elbow = (p[0] + (q[0] - p[0]) * .55, q[1])
    path = part([p, elbow, (ex, q[1])], e)
    ell(ctx, p[0], p[1], 7 + 10 * (1 - e), 7 + 10 * (1 - e)); stroke(ctx, AMBER, 3, 1 - e * .3); ell(ctx, p[0], p[1], 5, 5); fill(ctx, AMBER)
    if len(path) > 1: poly(ctx, path, False); stroke(ctx, c, 2.4, .9)
    tu = seg(u, .4, 1); al = "left" if side > 0 else "right"; tx = ex + 14 * side
    text(ctx, typed(label, tu), tx, q[1] + size * .34, size, c, "cond", True, align=al, track=.04)
    if sub: text(ctx, typed(sub, seg(u, .6, 1)), tx, q[1] + size * .34 + size * .95, size * .66, CYAN, "mono", align=al, a=.9)


def counter(ctx, x, y, w, h, title, v0, v1, u, fmt="{:,.0f}", c=AMBER, unit=None, a=1.0):
    """Stat card with a rolling number. Put two side by side for a comparison (e.g. deaths per year)."""
    e = back_out(seg(u, 0, .35)); ctx.save(); ctx.translate(x + w / 2, y + h / 2); k = max(.05, .9 + .1 * e); ctx.scale(k, k); ctx.translate(-w / 2, -h / 2)
    al = a * seg(u, 0, .2)
    rrect(ctx, 0, 0, w, h, 14); fill(ctx, "#0D2A3D", .92 * al, keep=True); stroke(ctx, c, 3, al)
    text(ctx, title, w / 2, 54, 30, "#ffffff", "cond", True, align="center", a=al, track=.08, max_w=w - 40)
    text(ctx, count(v0, v1, seg(u, .2, 1), fmt), w / 2, h * .68, h * .42, c, "display", align="center", a=al, max_w=w - 40)
    if unit: text(ctx, unit, w / 2, h - 26, 26, CYAN, "mono", align="center", a=al * .9, max_w=w - 30)
    ctx.restore()


def donut(ctx, cx, cy, r, frac, label, u=1.0, c=AMBER, sub=None):
    """Live donut chart filling to frac (0..1) with the percentage counting up in the middle."""
    e = ease_out(seg(u, .1, 1)); ell(ctx, cx, cy, r, r); stroke(ctx, "#1E4A63", r * .28, seg(u, 0, .15))
    ctx.new_path(); ctx.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + TAU * frac * e); stroke(ctx, c, r * .28, 1, cap="butt")
    text(ctx, f"{frac * e * 100:.0f}%", cx, cy + r * .17, r * .5, "#ffffff", "display", align="center", a=seg(u, 0, .2))
    text(ctx, typed(label, seg(u, .3, .9)), cx, cy + r + 62, 32, "#ffffff", "cond", True, align="center", track=.06)
    if sub: text(ctx, sub, cx, cy + r + 98, 22, CYAN, "mono", align="center", a=seg(u, .6, 1))


def stages(ctx, labels, u, y=760, active=None, c=AMBER):
    """Three (or more) progression cards joined by arrows, lighting up one by one."""
    n = len(labels); w = min(440, (W - 240) / n - 40); x0 = (W - (n * w + (n - 1) * 60)) / 2
    for i, lab in enumerate(labels):
        uu = stagger(u, i, n, .8); x = x0 + i * (w + 60); on = active is None or i <= active
        if uu <= 0: continue
        ctx.save(); k = max(.05, back_out(seg(uu, 0, .6))); ctx.translate(x + w / 2, y + 60); ctx.scale(k, k); ctx.translate(-w / 2, -60)
        rrect(ctx, 0, 0, w, 120, 12); fill(ctx, "#0D2A3D", .95, keep=True); stroke(ctx, c if on else "#3B6077", 3)
        text(ctx, f"0{i + 1}", 22, 44, 30, c if on else "#3B6077", "mono")
        text(ctx, lab, w / 2, 86, 36, "#ffffff", "cond", True, align="center", max_w=w - 36, a=1 if on else .5); ctx.restore()
        if i < n - 1 and uu > .7: arrow(ctx, [(x + w + 8, y + 60), (x + w + 52, y + 60)], c, 6, seg(uu, .7, 1), head=3.4)


def reticle(ctx, x, y, r, t, lock=0.0, c="#ffffff", label=None):
    """Target evaluation reticle [ + ]: hunts loosely, then snaps and turns amber as lock goes 0 -> 1."""
    e = ease_out(lock); rr = r * (1.5 - .5 * e); col = mix(c, AMBER, e); ox = (1 - e) * 26 * noise1(t * 2.3, 1); oy = (1 - e) * 26 * noise1(t * 2.1, 2)
    ctx.save(); ctx.translate(x + ox, y + oy); ctx.rotate((1 - e) * .6 + t * .15 * (1 - e))
    for k in range(4):
        ctx.save(); ctx.rotate(k * math.pi / 2); ctx.move_to(rr, -rr * .35); ctx.line_to(rr, -rr); ctx.line_to(rr * .35, -rr); stroke(ctx, col, 5, 1, cap="square"); ctx.restore()
    ctx.move_to(-14, 0); ctx.line_to(14, 0); ctx.move_to(0, -14); ctx.line_to(0, 14); stroke(ctx, col, 3)
    ctx.restore()
    if label and lock > .5: text(ctx, typed(label, seg(lock, .5, 1)), x + r + 26, y + 10, 32, AMBER, "mono")


def stamp(ctx, x, y, label, t, t0, c=CRIMSON, angle=-9, size=110, a=1.0):
    """Tilted rubber stamp that slams in with overshoot (MYTH / SACH / CONFIRMED). Pair with the 'stamp' sound at t0."""
    d = t - t0
    if d < 0: return
    k = max(.05, 1 + 1.6 * (1 - ease_out(clamp(d / .16), 4))) * (1 + .05 * math.exp(-d * 9) * math.sin(d * 40)); al = a * clamp(d / .08)
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.radians(angle)); ctx.scale(k, k)
    w = text_w(ctx, label, "display", size, track=.05) + size * .7; h = size * 1.45
    rrect(ctx, -w / 2, -h / 2, w, h, 12); stroke(ctx, c, size * .09, al * .92)
    rrect(ctx, -w / 2 + size * .13, -h / 2 + size * .13, w - size * .26, h - size * .26, 8); stroke(ctx, c, size * .03, al * .8)
    text(ctx, label, 0, size * .36, size, c, "display", align="center", a=al * .92, track=.05)
    r = rng(len(label) * 7 + int(x))                      # worn ink: knock little gaps out of the stamp
    ctx.set_operator(cairo.OPERATOR_DEST_OUT)
    for _ in range(46):
        ell(ctx, r.uniform(-w / 2, w / 2), r.uniform(-h / 2, h / 2), r.uniform(2, 9), r.uniform(1, 4)); fill(ctx, "#000", .55)
    ctx.restore()


# ====================================================================== MODE 5: journal card
def journal(ctx, t, lines, u, date=None, underline=None, ink_u=0.0, title=None, tilt=-1.6, sketch=None):
    """Old expedition notebook on a dark desk. lines = list of strings, written on over u (0..1).
    underline=(line_index, 'exact phrase') draws a crimson ink line under that phrase as ink_u goes 0 -> 1.
    sketch(ctx) optionally draws a small ink drawing in the page's bottom-right corner (page is 1460 x 860; keep the sketch right of x=900, below y=520)."""
    ctx.set_source(rad(W / 2, H / 2, 200, W * .75, [(0, "#3A2B20"), (1, "#120C08")])); ctx.rectangle(0, 0, W, H); ctx.fill()
    for i in range(18):                                   # desk wood grain
        yy = i * 64 + 20 * noise1(i, 3); poly(ctx, [(x, yy + 8 * noise1(x * .004 + i, 5)) for x in range(0, W + 80, 80)], False); stroke(ctx, "#000000", 3, .12)
    pw, ph = 1460, 860; drift = 6 * math.sin(t * .4)
    ctx.save(); ctx.translate(W / 2, H / 2 + drift * .4); ctx.rotate(math.radians(tilt + .15 * math.sin(t * .3))); k = 1 + .02 * smooth(u); ctx.scale(k, k); ctx.translate(-pw / 2, -ph / 2)
    drop_shadow(ctx, 0, 0, pw, ph, 6, 34, .6, 18)
    ctx.rectangle(0, 0, pw, ph); fill(ctx, CREAM)
    ctx.set_source(lin(0, 0, pw, ph, [(0, "#ffffff", .25), (.5, "#ffffff", 0), (1, "#8A6A3A", .22)])); ctx.rectangle(0, 0, pw, ph); ctx.fill()
    r = rng(4)
    for _ in range(26): ell(ctx, r.uniform(0, pw), r.uniform(0, ph), r.uniform(6, 60), r.uniform(4, 30)); fill(ctx, "#8A6A3A", .035)   # foxing
    for j in range(9): ctx.move_to(70, 250 + j * 72); ctx.line_to(pw - 70, 250 + j * 72); stroke(ctx, "#8FA7B5", 1.4, .55)
    ctx.move_to(150, 40); ctx.line_to(150, ph - 40); stroke(ctx, CRIMSON, 1.8, .5)
    if date: text(ctx, date, pw - 80, 150, 44, "#5A4632", "serif", italic=True, align="right")
    if title: text(ctx, title, 180, 154, 62, "#2B2118", "sc")
    total = sum(len(l) for l in lines) or 1; n = int(total * clamp(u)); y = 238; marks = {}
    for i, l in enumerate(lines):
        show = l[:max(0, n)]; n -= len(l)
        sz = fit(ctx, l, pw - 270, "serif", 64, italic=True)
        text(ctx, show, 180, y, sz, "#2B2118", "serif", italic=True); marks[i] = y
        if underline and underline[0] == i and ink_u > 0 and underline[1] in l:
            x0 = 180 + text_w(ctx, l[:l.index(underline[1])], "serif", sz, italic=True); x1 = x0 + text_w(ctx, underline[1], "serif", sz, italic=True)
            brush(ctx, [(x0 - 4, y + 16), ((x0 + x1) / 2, y + 21), (x1 + 8, y + 14)], CRIMSON, 10, ease_io(ink_u), taper=.2, seed=2)
        y += 72
    if sketch:
        ctx.save(); ctx.translate(40, 30); sketch(ctx); ctx.restore()
    ctx.restore()
