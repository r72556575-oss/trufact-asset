"""Style 2 - DOCUMENTARY (evidence board): one continuous camera gliding over a big board of pinned photos,
documents, clippings and maps, with red string, marker circles, underlines, typed tape labels and stamps
that land on the spoken words. Plus screen beats: year card, thesis line, glitch end title.

    B = Board("cork")                                    # cork | map | paper | dossier | chalk | digital
    p = B.card("photo", 1200, 900, 520, rot=-4, t0=1.0, image="face.jpg", caption="THE AGENT")
    d = B.card("doc", 2100, 950, 640, rot=3, t0=4.0, title="TOP SECRET", lines=["...", "..."])
    B.circle(d, 1, t0=6.2, phrase="midnight")            # exact: measured from the card's own text layout
    B.string(p, d, t0=7.0);  B.tag(p, "CODENAME: FOX", t0=2.0);  B.stamp(d, "DENIED", t0=9.0)
    cam = B.cam([(t, x, y, zoom, rot), ...]);  in the scene:  B.draw(ctx, t, cam)     # 5000 x 4100 world
"""
import math, shutil, subprocess, tempfile
from pathlib import Path

from . import geo
from .core import *  # noqa: F401,F403
from .core import cairo
from .water import stamp as _stamp

RED = "#D0312D"
WW, WH = (5000, 4100) if W >= H else (3200, 5688)      # portrait (9:16) boards are tall
SURF = dict(cork=("#8A6238", "#6E4B28"), map=("#16282A", "#0F1D1F"), paper=("#EAE3D2", "#D9CFB8"), dossier=("#2A2B2E", "#1B1C1E"),
            chalk=("#1E2A24", "#141C18"), digital=("#0B0D10", "#050608"))


def load_image(path, w, h):
    """Any image file -> cairo surface, cover-cropped to w x h (uses PIL if present, otherwise ffmpeg)."""
    path = str(path); w, h = int(w), int(h)
    if not path.lower().endswith(".png") or True:
        tmp = Path(tempfile.gettempdir()) / f"techcm_img_{abs(hash((path, w, h)))}.png"
        if not tmp.exists():
            ff = shutil.which("ffmpeg")
            subprocess.run([ff, "-y", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-frames:v", "1", str(tmp)], check=True)
        return cairo.ImageSurface.create_from_png(str(tmp))


def archival(ctx, w, h, tone="#E6D7B4", strength=1.0):
    """Grade whatever is already drawn in (0,0,w,h) like an old silver print: drop the colour, warm it, darken the edges."""
    ctx.save(); ctx.rectangle(0, 0, w, h); ctx.clip()
    ctx.set_operator(cairo.OPERATOR_HSL_SATURATION); src(ctx, "#808080", strength); ctx.paint()
    ctx.set_operator(cairo.OPERATOR_MULTIPLY); src(ctx, tone, .9); ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER); ctx.set_source(rad(w / 2, h / 2, min(w, h) * .3, max(w, h) * .75, [(0, "#000", 0), (1, "#1A120A", .45)])); ctx.paint()
    r = rng(int(w + h))
    for _ in range(int(w * h / 900)): ell(ctx, r.uniform(0, w), r.uniform(0, h), 1.2, 1.2); fill(ctx, "#fff" if r.random() > .5 else "#000", .12)
    ctx.restore()


def silhouette(ctx, w, h, hat=None, bg="#8C8676", c="#1E1B18"):
    """Anonymous bust for a person card when no real, licensed photo was supplied. hat: None | cap | fedora | turban."""
    ctx.set_source(lin(0, 0, 0, h, [(0, shade(bg, .15)), (1, shade(bg, -.25))])); ctx.rectangle(0, 0, w, h); ctx.fill()
    cx = w / 2; ell(ctx, cx, h * .40, w * .19, h * .2); fill(ctx, c)
    poly(ctx, spline_pts([(cx - w * .46, h), (cx - w * .4, h * .76), (cx - w * .14, h * .62), (cx, h * .66), (cx + w * .14, h * .62), (cx + w * .4, h * .76), (cx + w * .46, h)], 5)); fill(ctx, c)
    if hat == "fedora": ell(ctx, cx, h * .27, w * .33, h * .035); fill(ctx, c); rrect(ctx, cx - w * .17, h * .13, w * .34, h * .15, w * .06); fill(ctx, c)
    elif hat == "cap": ctx.new_path(); ctx.arc(cx, h * .30, w * .2, math.pi, TAU); fill(ctx, c); rrect(ctx, cx, h * .285, w * .3, h * .03, 6); fill(ctx, c)
    elif hat == "turban": poly(ctx, spline_pts([(cx - w * .22, h * .32), (cx - w * .24, h * .18), (cx, h * .1), (cx + w * .25, h * .18), (cx + w * .22, h * .32)], 5)); fill(ctx, c)
    text(ctx, "?", cx, h * .47, h * .16, shade(bg, -.1), "display", align="center", a=.5)


class Card:
    """A pinned item. World position (x,y) is its centre. Use .anchor(u,v) / .line(i) / .phrase(i,'text') for exact marks."""

    def __init__(self, kind, x, y, w, h, rot, t0, surf, lines, pin, from_):
        self.kind, self.x, self.y, self.w, self.h, self.rot, self.t0, self.surf, self._lines, self.pin, self.from_ = kind, x, y, w, h, rot, t0, surf, lines, pin, from_

    def anchor(self, u=0.0, v=0.0):
        """Normalised card coords (-0.5..0.5 each way; (0,-0.46) = top pin, (0.5,0) = right edge) -> world point."""
        r = math.radians(self.rot); dx, dy = u * self.w, v * self.h
        return self.x + dx * math.cos(r) - dy * math.sin(r), self.y + dx * math.sin(r) + dy * math.cos(r)

    def _loc(self, px, py):
        return self.anchor(px / self.w - .5, py / self.h - .5)

    def line(self, i, y_pad=8):
        """World endpoints just under text line i (for an underline that hugs the baseline)."""
        x0, y0, x1, y1 = self._lines[i][1:5]
        return self._loc(x0, y1 + y_pad), self._loc(x1, y1 + y_pad)

    def phrase(self, i, words, y_pad=8):
        txt, x0, y0, x1, y1, px = self._lines[i]; k = txt.index(words)
        a, b = x0 + px(txt[:k]), x0 + px(txt[:k + len(words)])
        return self._loc(a, y1 + y_pad), self._loc(b, y1 + y_pad), self._loc((a + b) / 2, (y0 + y1) / 2), (b - a) / 2, (y1 - y0) / 2


class Board:
    def __init__(self, surface="cork", seed=1, region=None, finale=None):
        """region=(lon0,lat0,lon1,lat1) lays a real map into the board (use with surface='map'); then B.geo(lon,lat) -> world."""
        self.surface, self.seed, self.cards, self.tags, self.strings, self.marks, self.stamps, self.routes = surface, seed, [], [], [], [], [], []
        self.finale = finale; self._bg = None
        self.P = geo.Proj(region, (700, 500, WW - 1400, WH - 1000)) if region else None

    def geo(self, lon, lat):
        return self.P.xy(lon, lat)

    def cam(self, keys, hand=5.0, seed=1):
        """The board's camera: keys [(t, x, y, zoom, rot_deg[, ease])] in board coordinates (5000 x 4100). Zoom .34 shows it all."""
        return Cam(keys, hand, seed, bounds=(0, 0, WW, WH))

    # ---- background (built once per process at half size)
    def _background(self):
        if self._bg: return self._bg
        s, c = layer(WW // 2, WH // 2, alpha=False); c.scale(.5, .5); a, b = SURF[self.surface]; r = rng(self.seed)
        c.set_source(rad(WW / 2, WH / 2, 400, WW * .7, [(0, a), (1, b)])); c.paint()
        n = dict(cork=5200, dossier=2600, chalk=2200, map=1500, paper=1200, digital=300)[self.surface]
        for _ in range(n):
            x, y = r.uniform(0, WW), r.uniform(0, WH)
            if self.surface == "cork": ell(c, x, y, r.uniform(2, 9), r.uniform(2, 6)); fill(c, r.choice(("#3E2A14", "#B58A55", "#5A3C1E")), r.uniform(.15, .5))
            elif self.surface == "chalk": c.move_to(x, y); c.line_to(x + r.uniform(-90, 90), y + r.uniform(-12, 12)); stroke(c, "#DDE6DF", r.uniform(4, 16), r.uniform(.008, .03))
            else: ell(c, x, y, r.uniform(20, 160), r.uniform(20, 120)); fill(c, "#ffffff" if r.random() > .5 else "#000000", r.uniform(.006, .02))
        if self.surface in ("paper", "map", "digital"):
            col = dict(paper="#8FA7B5", map="#7FB8B0", digital="#3C6E8C")[self.surface]
            for i in range(0, WW, 100): c.move_to(i, 0); c.line_to(i, WH); stroke(c, col, 2, .18 if i % 500 else .32)
            for j in range(0, WH, 100): c.move_to(0, j); c.line_to(WW, j); stroke(c, col, 2, .18 if j % 500 else .32)
        if self.P:
            c.save(); geo.land(c, self.P); fill(c, "#8FA79A" if self.surface == "map" else "#C9B98F", .5 if self.surface == "map" else .8, keep=True); stroke(c, "#D8E6DC" if self.surface == "map" else "#3A2A1C", 3, .7); c.restore()
            for rv in geo.rivers(self.P): poly(c, rv, False); stroke(c, "#5E8F9E", 3, .5)
        self._bg = s; return s

    # ---- building
    def card(self, kind, x, y, w, rot=0.0, t0=0.0, image=None, draw=None, caption=None, title=None, lines=None, headline=None,
             date=None, h=None, grade=True, pin="pin", from_=(0, 260), size=None, hat=None):
        """kind: photo | polaroid | doc | note | news | map.  image=path or draw=fn(ctx,w,h) fills a picture area.
        doc/note/news take title/headline + lines (strings). Returns the Card."""
        m = 26
        if kind in ("photo", "polaroid", "map"):
            ih = h or w * (.78 if kind != "polaroid" else .9); H_ = ih + (m * 2 if kind != "polaroid" else m + 150)
        else:
            fs_ = size or (58 if kind == "note" else 34); H_ = h or (150 + (len(lines or []) + (2.6 if headline else 0)) * fs_ * 1.5)
        k = 2  # supersample so close-ups stay sharp
        s, c = layer(w * k, H_ * k); c.scale(k, k); tracked = []
        paper = dict(photo="#F1ECDD", polaroid="#F4F1E8", map="#F1ECDD", doc="#EFE7D2", note="#F2DE7A", news="#E4DDCB")[kind]
        c.rectangle(0, 0, w, H_); fill(c, paper)
        c.set_source(lin(0, 0, w, H_, [(0, "#fff", .25), (.5, "#fff", 0), (1, "#6B4A22", .16)])); c.rectangle(0, 0, w, H_); c.fill()
        if kind in ("photo", "polaroid", "map"):
            iw = w - 2 * m; c.save(); c.translate(m, m); c.rectangle(0, 0, iw, ih); c.clip()
            if image: c.scale(1 / k, 1 / k); c.set_source_surface(load_image(image, iw * k, ih * k), 0, 0); c.paint(); c.scale(k, k)
            elif draw: draw(c, iw, ih)
            else: silhouette(c, iw, ih, hat)
            if grade: archival(c, iw, ih)
            c.restore(); c.rectangle(m, m, iw, ih); stroke(c, "#2A1E14", 1.5, .5)
            if kind == "polaroid" and caption: text(c, caption, w / 2, ih + m + 96, 62, "#2B2118", "hand", align="center", max_w=w - 50)
        else:
            font_ = dict(doc="type", note="hand", news="serif")[kind]; col = "#1E1A16"; yy = 78
            if kind == "doc":
                dw = text_w(c, date, "type", fs_ * .8) + 30 if date else 0
                if title: text(c, title, m + 14, yy, fs_ * 1.25, RED, "type", track=.06, max_w=w - 2 * m - 28 - dw); yy += fs_ * 1.9
                c.move_to(m, yy - fs_ * 1.0); c.line_to(w - m, yy - fs_ * 1.0); stroke(c, col, 2, .6)
                if date: text(c, date, w - m - 10, 76, fs_ * .8, col, "type", align="right", a=.8)
            if kind == "news":
                text(c, date or "", m, 44, 22, col, "sc", a=.8); c.move_to(m, 56); c.line_to(w - m, 56); stroke(c, col, 3)
                for hl in wrap(c, headline or "", w - 2 * m, "serif", fs_ * 1.7, True):
                    text(c, hl, m, yy + fs_ * .9, fs_ * 1.7, col, "serif", True); yy += fs_ * 1.9
                yy += fs_ * .7
            for ln in (lines or []):
                sz = fit(c, ln, w - 2 * m - 28, font_, fs_); text(c, ln, m + 14, yy, sz, col, font_)
                tw = text_w(c, ln, font_, sz)
                tracked.append((ln, m + 14, yy - sz * .78, m + 14 + tw, yy + sz * .12, (lambda f, z: (lambda sub: text_w(c, sub, f, z)))(font_, sz))); yy += fs_ * 1.5
            if kind == "news":
                r = rng(int(w))
                for j in range(int((H_ - yy - 20) / 16)): c.rectangle(m, yy + j * 16, (w - 2 * m) * r.uniform(.7, 1), 6); fill(c, col, .28)
        self._ctx = c
        cd = Card(kind, x, y, w, H_, rot, t0, s, tracked, pin, from_); self.cards.append(cd); return cd

    def _pt(self, p):
        return p.anchor(0, -.46) if isinstance(p, Card) else p

    def tag(self, where, label, t0, offset=(70, -90), hold=7.0, c="#111111"):
        """Black tape label typed on in screen space, with a red leader to a pin at `where` (Card or world point)."""
        self.tags.append((where, label, t0, offset, hold, c)); return self

    def string(self, a, b, t0, dur=0.8, sag=40, ua=(0, -.46), ub=(0, -.46)):
        """Red thread between two cards / world points, drawn on, with pins. ua/ub pick the card anchors."""
        A = a.anchor(*ua) if isinstance(a, Card) else a; Bp = b.anchor(*ub) if isinstance(b, Card) else b
        self.strings.append((A, Bp, t0, dur, sag)); return self

    def circle(self, card, line=None, t0=0.0, dur=0.45, phrase=None, at=None, rx=None, ry=None, pad=(26, 16)):
        """Marker circle. Around text: circle(card, line_index, t0, phrase='words'). Anywhere: circle(None, t0=.., at=(x,y), rx=.., ry=..)."""
        if at is None:
            if phrase: _, _, at, hx, hy = card.phrase(line, phrase, 0)
            else:
                txt, x0, y0, x1, y1, _ = card._lines[line]; at = card._loc((x0 + x1) / 2, (y0 + y1) / 2); hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
            rx, ry = hx + pad[0], hy + pad[1]
        self.marks.append(("circle", at, rx, ry, card.rot if card else 0, t0, dur)); return self

    def underline(self, card, line, t0, dur=0.4, phrase=None, kind="line"):
        """Red underline (kind='line') or translucent highlighter swipe (kind='hi') exactly under/over the text."""
        if phrase: A, Bp = card.phrase(line, phrase, 8 if kind == "line" else -14)[:2]
        else: A, Bp = card.line(line, 8 if kind == "line" else -14)
        self.marks.append((kind, A, Bp, 0, 0, t0, dur)); return self

    def stamp(self, where, label, t0, angle=-10, size=120, c=RED, u=(.12, .1)):
        p = where.anchor(*u) if isinstance(where, Card) else where
        self.stamps.append((p, label, t0, angle, size, c)); return self

    def route(self, pts, t0, dur=2.0, c=RED):
        self.routes.append((pts, t0, dur, c)); return self

    # ---- drawing
    def draw(self, ctx, t, cam, dim=0.0):
        """Everything on the board at time t through cam. dim 0..1 darkens the board (use under year/thesis cards)."""
        cx, cy, z, rot = cam.state(t); view = math.hypot(W, H) / 2 / z + 500
        ctx.save(); cam.apply(ctx, t)
        ctx.save(); ctx.scale(2, 2); ctx.set_source_surface(self._background(), 0, 0); ctx.get_source().set_filter(cairo.FILTER_BILINEAR); ctx.paint(); ctx.restore()
        for pts, t0, dur, c in self.routes: dashes(ctx, spline_pts(pts, 10), c, 7, seg(t, t0, t0 + dur), (26, 18))
        for cd in self.cards:
            if t < cd.t0 or math.dist((cd.x, cd.y), (cx, cy)) > view + max(cd.w, cd.h): continue
            d = t - cd.t0; e = back_out(clamp(d / .55), 1.4); al = clamp(d / .2)
            ox, oy = cd.from_[0] * (1 - e), cd.from_[1] * (1 - e); sw = (1 - ease_out(clamp(d / .9))) * 7 * math.sin(d * 9)
            ctx.save(); ctx.translate(cd.x + ox, cd.y + oy); ctx.rotate(math.radians(cd.rot + sw)); k = 1 + .06 * (1 - e); ctx.scale(k, k)
            drop_shadow(ctx, -cd.w / 2, -cd.h / 2, cd.w, cd.h, 4, 26, .5 * al, 14 + 20 * (1 - e))
            ctx.translate(-cd.w / 2, -cd.h / 2); ctx.scale(.5, .5); ctx.set_source_surface(cd.surf, 0, 0); ctx.get_source().set_filter(cairo.FILTER_BILINEAR); ctx.paint_with_alpha(al); ctx.restore()
            if cd.pin and d > .35:
                px, py = cd.anchor(0, -.46)
                if cd.pin == "tape": ctx.save(); ctx.translate(px, py - 6); ctx.rotate(math.radians(cd.rot - 3)); ctx.rectangle(-70, -22, 140, 44); fill(ctx, "#E8DFC0", .78); ctx.restore()
                else: self._pin(ctx, px, py)
        for A, Bp, t0, dur, sag in self.strings:
            u = ease_io(seg(t, t0, t0 + dur))
            if u <= 0: continue
            mid = ((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2 + sag); pts = [lerp(lerp(A, mid, s / 24), lerp(mid, Bp, s / 24), s / 24) for s in range(25)]
            q = part(pts, u)
            if len(q) > 1:
                poly(ctx, [(p[0] + 5, p[1] + 9) for p in q], False); stroke(ctx, "#000", 5, .28); poly(ctx, q, False); stroke(ctx, RED, 5)
            self._pin(ctx, *A)
            if u >= 1: self._pin(ctx, *Bp)
        for kind, A, b1, b2, rot, t0, dur in self.marks:
            u = seg(t, t0, t0 + dur)
            if u <= 0: continue
            if kind == "circle": hand_circle(ctx, A[0], A[1], b1, b2, RED, 7, ease_out(u, 2), math.radians(rot), seed=int(A[0]) % 97)
            elif kind == "line": brush(ctx, [A, lerp(A, b1, .5), b1], RED, 9, ease_out(u, 2), taper=.15, seed=int(A[0]) % 97)
            else: brush(ctx, [A, lerp(A, b1, .5), b1], "#F2D024", 44, ease_out(u, 2), a=.42, taper=.05, seed=3, press=.08)
        for p, label, t0, angle, size, c in self.stamps: _stamp(ctx, p[0], p[1], label, t, t0, c, angle, size)
        ctx.restore()
        if dim > 0: flash(ctx, dim * .78, "#000000")
        for where, label, t0, off, hold, c in self.tags:          # tags live in screen space: always sharp, never rotated
            fin = self.finale is not None and t >= self.finale
            al = min(seg(t, t0, t0 + .15), 1 - seg(t, t0 + hold, t0 + hold + .6)) if not fin else seg(t, self.finale, self.finale + .5)
            if t < t0 or al <= 0: continue
            wx, wy = self._pt(where); sx, sy = cam.to_screen(t, wx, wy)
            if not (-200 < sx < W + 200 and -200 < sy < H + 200): continue
            tx, ty = sx + off[0], sy + off[1]; shown = typed(label, (t - t0) * 22 / max(1, len(label))) if not fin else label
            w = text_w(ctx, label, "mono", 34) + 36
            ctx.move_to(sx, sy); ctx.line_to(tx + (0 if off[0] >= 0 else w), ty + 26); stroke(ctx, RED, 3, al); ell(ctx, sx, sy, 7, 7); fill(ctx, RED, al)
            ctx.rectangle(tx, ty, w, 52); fill(ctx, c, .92 * al); text(ctx, shown, tx + 18, ty + 38, 34, "#F4F1E8", "mono", a=al)

    def _pin(self, ctx, x, y):
        ell(ctx, x + 5, y + 8, 13, 9); fill(ctx, "#000", .35); ell(ctx, x, y, 13, 13); fill(ctx, RED); ell(ctx, x, y, 13, 13); stroke(ctx, "#7A1512", 2)
        ell(ctx, x - 4, y - 4, 4, 4); fill(ctx, "#fff", .7)


# ====================================================================== screen beats
def year_card(ctx, year, t, t0, dur=2.2, sub=None):
    """Dim + warm flash + big serif year rolling up between two rules. Draw after B.draw(..., dim=...)."""
    d = t - t0
    if d < 0 or d > dur: return
    al = min(seg(d, 0, .25), 1 - seg(d, dur - .4, dur)); flash(ctx, .8 * al, "#0A0806"); flash(ctx, .35 * pulse(d, 0, .04, .5), "#FFD9A0")
    ctx.save(); ctx.rectangle(0, H / 2 - 150, W, 300); ctx.clip()
    off = (1 - ease_out(seg(d, 0, .5), 4)) * 220
    text(ctx, str(year), W / 2, H / 2 + 90 + off, 270, "#F3E9D2", "title", align="center", a=al); ctx.restore()
    w = 560 * ease_out(seg(d, .1, .7))
    for yy in (H / 2 - 160, H / 2 + 160): ctx.move_to(W / 2 - w, yy); ctx.line_to(W / 2 + w, yy); stroke(ctx, RED, 5, al)
    if sub: text(ctx, typed(sub, seg(d, .5, 1.3)), W / 2, H / 2 + 230, 40, "#F3E9D2", "mono", align="center", a=al, track=.1)


def thesis(ctx, old, new, t, t0, dur=5.0):
    """The film's argument: a mono line types on, gets struck in red, and the serif answer lands with a red full stop."""
    d = t - t0
    if d < 0 or d > dur: return
    al = min(seg(d, 0, .3), 1 - seg(d, dur - .5, dur)); flash(ctx, .86 * al, "#0A0806")
    sz = fit(ctx, old, W - 400, "mono", 50); w = text_w(ctx, old, "mono", sz); x0 = W / 2 - w / 2
    text(ctx, typed(old, seg(d, .2, 1.4)), x0, H / 2 - 60, sz, "#CFC8B8", "mono", a=al)
    su = ease_io(seg(d, 1.7, 2.1));
    if su > 0: brush(ctx, [(x0 - 10, H / 2 - 74), (x0 + w / 2, H / 2 - 70), (x0 + w + 10, H / 2 - 78)], RED, 10, su, a=al, taper=.1)
    k = max(.05, .9 + .1 * back_out(seg(d, 2.3, 2.8))); ctx.save(); ctx.translate(W / 2, H / 2 + 90); ctx.scale(k, k)
    sz2 = fit(ctx, new + ".", W - 300, "title", 96); w2 = text_w(ctx, new, "title", sz2)
    text(ctx, new, -w2 / 2, 0, sz2, "#F3E9D2", "title", a=al * seg(d, 2.3, 2.6)); text(ctx, ".", w2 / 2 + 4, 0, sz2, RED, "title", a=al * seg(d, 2.7, 2.8)); ctx.restore()


def end_title(ctx, title, t, t0, sub=None):
    """Red serif title on black. Add glitch_post(t0) to the film's finish to tear it for a few frames."""
    d = t - t0
    if d < 0: return
    flash(ctx, seg(d, 0, .15), "#050505"); jx = 14 * noise1(d * 40, 2) * (1 - seg(d, 0, .5))
    text(ctx, title, W / 2 + jx, H / 2 + 30, 150, RED, "title", align="center", a=seg(d, .05, .2), max_w=W - 240)
    if sub: text(ctx, sub, W / 2, H / 2 + 120, 38, "#CFC8B8", "mono", align="center", a=seg(d, .6, 1.1), track=.12)


def glitch_post(times, dur=0.35):
    """Film(finish=dict(..., post=glitch_post([t_title, ...]))): RGB split + torn rows for a few frames at each time."""
    def post(ctx, surf, T, fi):
        for t0 in times:
            if t0 <= T < t0 + dur: rgb_split(surf, int(14 * (1 - (T - t0) / dur)) + 2, 5, fi)
    return post
