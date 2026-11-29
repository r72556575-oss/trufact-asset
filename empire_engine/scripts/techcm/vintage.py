"""Vintage 2D silent-film insert: for the dramatic moment no photo exists for (an attack, a chase, an escape).
Wrap any scene so it plays on twos in sepia with flicker, scratches, dust, gate weave and a heavy vignette, and
bracket it with iris transitions and an intertitle card. Draw the action with the empire kit (figures, horses,
ships, forts, maps) or the stickman rig: they take the grade well.

    @film.scene(40, 48, trans="iris", td=.8)
    @silent()                                   # 12 fps steps; silent(fps=30) for the one impact moment
    def chase(ctx, t, S): ...
    @film.scene(48, 51, trans="cut")
    def card(ctx, t, S): intertitle(ctx, ["He never reached", "the border."], t)
"""
import math

from .core import *  # noqa: F401,F403
from .core import cairo

SEPIA, INK = "#E2D0AC", "#34261A"


def film_damage(ctx, t, fi, amount=1.0, seed=0):
    """Flicker, vertical scratches, dust specks and a heavy vignette. Call last in the scene."""
    k = int(t * 12); r = rng(k * 7 + seed)
    flash(ctx, .07 * amount * abs(noise1(k * 1.7, 3)), "#000000" if k % 2 else "#FFF4D6")
    for _ in range(r.randrange(0, 3)):
        x = r.uniform(0, W); ctx.move_to(x, 0); ctx.line_to(x + r.uniform(-6, 6), H); stroke(ctx, "#F6ECD2" if r.random() > .4 else "#1A120A", r.uniform(1, 2.6), .35 * amount)
    for _ in range(r.randrange(2, 9)):
        ell(ctx, r.uniform(0, W), r.uniform(0, H), r.uniform(2, 9), r.uniform(2, 7)); fill(ctx, "#1A120A", r.uniform(.25, .6) * amount)
    if r.random() < .12: ctx.move_to(r.uniform(0, W), r.uniform(0, H)); ctx.rel_curve_to(40, 20, 60, 90, 20, 160); stroke(ctx, "#1A120A", 2, .5 * amount)
    vignette(ctx, .85, "#120B05", .32)


def silent(fps=12, tone="#C9A66B", strength=.9, damage=1.0):
    """Decorator: turn a normal scene into an old film print. Time is stepped to `fps` (12 = animate on twos)."""
    def wrap(fn):
        def scene(ctx, t, S):
            ts = math.floor(t * fps) / fps; k = int(t * 12)
            ctx.save(); ctx.translate(2.5 * noise1(k * 1.3, 1), 3.5 * noise1(k * 1.1, 2))       # gate weave
            fn(ctx, ts, S); ctx.restore()
            grade(ctx, tone, strength, "color"); grade(ctx, "#F1E3C2", .22, "multiply")
            film_damage(ctx, t, S.fi, damage)
        scene.__name__ = getattr(fn, "__name__", "silent"); return scene
    return wrap


def boil(t, fps=12):
    """Seed that changes 12 times a second: pass as seed= to hand_line / hand_circle / brush so ink lines 'boil'."""
    return int(t * fps)


def sepia_paper(ctx, t=0.0):
    src(ctx, SEPIA); ctx.paint()
    ctx.set_source(rad(W / 2, H / 2, 200, W * .7, [(0, "#fff", .18), (1, "#6B4A22", .25)])); ctx.rectangle(0, 0, W, H); ctx.fill()


def intertitle(ctx, lines, t, sub=None, tone="#E9DDBF"):
    """Black title card with a double border and red corner dots, like a 1920s film. Text fades up line by line."""
    src(ctx, "#0E0B08"); ctx.paint(); k = int(t * 12); ctx.save(); ctx.translate(2 * noise1(k, 1), 3 * noise1(k, 2))
    for m, lw in ((70, 5), (92, 1.6)): ctx.rectangle(m, m, W - 2 * m, H - 2 * m); stroke(ctx, tone, lw, .9)
    for cx, cy in ((70, 70), (W - 70, 70), (70, H - 70), (W - 70, H - 70)): ell(ctx, cx, cy, 13, 13); fill(ctx, "#D0312D")
    n = len(lines); y0 = H / 2 - (n - 1) * 62 + (0 if not sub else -30)
    for i, l in enumerate(lines): text(ctx, l, W / 2, y0 + i * 124, 96, tone, "serif", align="center", a=seg(t, .2 + i * .35, .7 + i * .35), max_w=W - 320)
    if sub: text(ctx, sub, W / 2, y0 + n * 124, 44, tone, "serif", italic=True, align="center", a=seg(t, .4 + n * .35, 1 + n * .35) * .85)
    ctx.restore(); film_damage(ctx, t, 0, .8, seed=5)
