"""Documentary (evidence board) video engine for TruFact.

Story JSON (7 cards = 7 beats, thesis lines, vintage insert) + Hindi voice timing
  -> one continuous camera over a board of pinned evidence, red marks, strings, stamps, a sepia silent-film insert
     (TechCM engine in empire_engine/, python + pycairo + ffmpeg, offline)
  -> 1080x1920 (9:16) Short: the 16:9 film sits on a blurred copy of itself, headline on top, English captions below.

Same two entry points as the old atlas/empire modules, so generate.py / run_daily.py need no other change:
    make_story(script, starts, speech, total, brand)   and   render_video(story, web, work, voice_wav, out_mp4, procs, log=...)
"""
import os, sys, math, json
import real_photo
from pathlib import Path

os.environ["TECHCM_W"], os.environ["TECHCM_H"] = "1080", "1920"      # the engine renders true 9:16, no blur padding
import empire_video as ev            # shared pieces: engine loader, captions, 9:16 layout

ROLES = ev.ROLES
MOODS = ev.MOODS
SETTINGS = ev.SETTINGS
KINDS = ("photo", "polaroid", "doc", "news", "note")
BOARDS = ("map", "paper", "dossier", "cork", "chalk", "digital")
HATS = ("fedora", "cap", "turban")
WIDTH = dict(photo=520, polaroid=520, doc=720, news=640, note=480)
ZOOM = dict(photo=1.5, polaroid=1.45, doc=1.15, news=1.2, note=1.7)
CX, CY = 1600, 2844                       # centre of the portrait board (3200 x 5688)
SLOTS = [(1000, 800), (2200, 1500), (1000, 2200), (2200, 2900), (1000, 3600), (2200, 4300), (1600, 5000)]
ROTS = [-5, 3, -3, 6, -4, 4, 2]


def _s(v, n, upper=False):
    v = " ".join(str(v or "").split())[:n].strip()
    return v.upper() if upper else v


def _lines(v, k, n):
    if isinstance(v, str): v = [v]
    return [_s(x, n) for x in (v or []) if _s(x, n)][:k]


def make_story(script, starts, speech, total, brand="TruFact"):
    base = ev.make_story({**script, "route": [{"name": "x", "lat": 0, "lon": 0}], "counter": {"value": 1, "unit": "x", "label": "x"},
                          "take_lines": ["x", "x"]}, starts, speech, total, brand)       # reuse title lines, date chip, captions, timing
    cards = []
    for i in range(7):
        c = (script.get("cards") or [{}] * 7)[i] if i < len(script.get("cards") or []) else {}
        kind = c.get("kind") if c.get("kind") in KINDS else ("photo" if i % 2 == 0 else "doc")
        d = {"kind": kind, "tag": _s(c.get("tag"), 22, True), "stamp": _s(c.get("stamp"), 10, True),
             "circle": _s(c.get("circle"), 30), "underline": _s(c.get("underline"), 30)}
        if kind in ("photo", "polaroid"):
            d["hat"] = c.get("hat") if c.get("hat") in HATS else ""
            d["art"] = c.get("art") if c.get("art") in ROLES else ""
            d["caption"] = _s(c.get("caption"), 24)
            d["img"] = c.get("img") or ""
        elif kind == "doc":
            d.update(title=_s(c.get("title"), 22, True), date=_s(c.get("date"), 16, True), lines=_lines(c.get("lines"), 3, 28) or ["TOP SECRET"])
        elif kind == "news":
            d.update(date=_s(c.get("date"), 24, True), headline=_s(c.get("headline"), 40), lines=_lines(c.get("lines"), 2, 30))
        else:
            d.update(lines=_lines(c.get("lines"), 3, 13) or ["Why?"])
        pl = c.get("place") if isinstance(c.get("place"), dict) else {}
        try:
            la, lo = float(pl.get("lat")), float(pl.get("lon"))
            d["place"] = {"name": _s(pl.get("name"), 16, True), "lat": la, "lon": lo} if -90 <= la <= 90 and -180 <= lo <= 180 and pl.get("name") else None
        except Exception: d["place"] = None
        cards.append(d)
    y = ev._num(script.get("year"), 0) or 1000
    board = script.get("board") if script.get("board") in BOARDS else "paper"
    region = None
    r = script.get("region")
    try:
        lo0, la0, lo1, la1 = [float(x) for x in r]
        if lo1 - lo0 >= 3 and la1 - la0 >= 3 and -180 <= lo0 < lo1 <= 180 and -90 <= la0 < la1 <= 90: region = [lo0, la0, lo1, la1]
    except Exception: pass
    if region:
        lo0, la0, lo1, la1 = region; clat = (la0 + la1) / 2; k = math.cos(math.radians(clat))
        need_lat = (lo1 - lo0) * k / (1800 / 4688)                       # the portrait map rectangle is 1800 x 4688 board units
        if need_lat > la1 - la0: m = (need_lat - (la1 - la0)) / 2; la0, la1 = max(-85, la0 - m), min(85, la1 + m)
        else:
            need_lon = (la1 - la0) * (1800 / 4688) / k; m = (need_lon - (lo1 - lo0)) / 2; lo0, lo1 = max(-179, lo0 - m), min(179, lo1 + m)
        region = [lo0, la0, lo1, la1]
    if board == "map" and not region: board = "paper"
    ins = script.get("insert") if isinstance(script.get("insert"), dict) else {}
    base.update({"cards": cards, "board": board, "region": region, "year": int(y), "year_sub": _s(script.get("year_sub"), 34, True),
                 "believed": _s(script.get("believed"), 34), "truth": _s(script.get("truth"), 26),
                 "end_title": _s(script.get("end_title"), 18, True) or _s(script["title_lines"][1], 18, True),
                 "insert": {"hero": ev._pick(ins.get("hero_role"), ROLES, "soldier"), "foe": ev._pick(ins.get("foe_role"), ROLES, "soldier"),
                            "mood": ev._pick(ins.get("mood"), MOODS, "dusk"), "setting": ev._pick(ins.get("setting"), SETTINGS, "town"),
                            "inter": (_lines(ins.get("intertitle"), 2, 24) + ["", ""])[:2]}})
    for k in ("route", "counter", "take", "arrow_label", "trick_label", "battle", "years", "hero", "foe", "mood", "setting", "marcher"): base.pop(k, None)
    return base


def build_film(story, work, voice_wav=None):
    ev._engine()
    from techcm import Film, seg, smooth, lerp, clamp, text, flash, fs, rrect, ell, stroke, W, H
    from techcm import board as bd, empire as em, vintage as vt
    from techcm import FINISH

    D, s, sp = story["D"], story["s"], story["sp"]
    cards = story["cards"]
    film = Film(finish=dict(FINISH["board"], post=bd.glitch_post([s[7]])), fade_in=.6, fade_out=.9, workdir=Path(work))
    B = bd.Board(story["board"], region=story["region"], finale=s[6])
    ins = story["insert"]
    i0, i1 = s[4] + .6, max(s[5] - 1.3, s[4] + 2.6)

    # ---- cards, marks, tags, strings: one per beat, each at a fixed place on the board
    objs, pos, zooms = [], [], []
    for i, c in enumerate(cards):
        x, y = SLOTS[i]; k = c["kind"]; t0 = 1.6 if i == 0 else s[i] - .2
        kw = dict(rot=ROTS[i], t0=t0)
        if k in ("photo", "polaroid"):
            art = c.get("art")
            if art:
                def make_draw(role):
                    def draw(ctx, w, h):
                        ctx.rectangle(0, 0, w, h); fs(ctx, "#B9A98A")
                        em.backdrop(ctx, 0.0, "dusk", h * .72, "#8E7C5A")
                        em.figure(ctx, w / 2, h * .98, h / 520, 0.0, role, "stand")
                    return draw
                kw["draw"] = make_draw(art)
            else: kw["hat"] = c.get("hat") or None
            if c.get("img"):
                kw.pop("hat", None); kw["draw"] = real_photo.make_draw(c["img"])
            if k == "polaroid": kw["caption"] = c.get("caption") or None
            o = B.card(k, x, y, WIDTH[k], **kw)
        elif k == "doc": o = B.card("doc", x, y, WIDTH[k], title=c["title"], date=c["date"], lines=c["lines"], **kw)
        elif k == "news": o = B.card("news", x, y, WIDTH[k], date=c["date"], headline=c["headline"] or "Untold", lines=c["lines"], h=600, **kw)
        else: o = B.card("note", x, y, WIDTH[k], lines=c["lines"], pin="tape", **kw)
        objs.append(o); pos.append((x, y)); zooms.append(ZOOM[k])
        beat_t, dur = s[i], sp[i]
        if c["tag"]: B.tag(o, c["tag"], beat_t + .25 * dur, (70, -90))
        if k in ("doc", "news", "note"):
            lines = c["lines"]
            def find(ph):
                for li, ln in enumerate(lines):
                    if ph and ph in ln: return li
                return None
            ci = find(c["circle"]); ui = find(c["underline"])
            try:
                if ci is not None: B.circle(o, ci, beat_t + .45 * dur, phrase=c["circle"])
                if ui is not None and not (ui == ci and ui is not None and c["underline"] == c["circle"]):
                    B.underline(o, ui, beat_t + .65 * dur, phrase=c["underline"], kind="hi" if k == "news" else "line")
            except Exception: pass
        if c["place"] and story["board"] == "map" and B.P:
            pt = B.geo(c["place"]["lon"], c["place"]["lat"]); B.tag(pt, c["place"]["name"], beat_t + .35 * dur, (-260, 40) if pt[0] > CX else (50, 40))
        if i > 0:
            ax, ay = pos[i - 1]; dx, dy = x - ax, y - ay
            if abs(dx) >= abs(dy): ua, ub = ((.5, 0), (-.5, 0)) if dx > 0 else ((-.5, 0), (.5, 0))
            else: ua, ub = ((0, .5), (0, -.5)) if dy > 0 else ((0, -.5), (0, .5))
            B.string(objs[i - 1], o, beat_t + .3, ua=ua, ub=ub)
    nstamp = 0
    for i, c in enumerate(cards):
        if c["stamp"] and nstamp < 2 and c["kind"] != "note":
            B.stamp(objs[i], c["stamp"], s[i] + .8 * sp[i], angle=-12, size=(96 if len(c["stamp"]) <= 7 else 74), u=((.12 if len(c["stamp"]) <= 7 else 0.0), .30)); nstamp += 1

    # ---- the camera: overview, then a visit to each card, then the pull-out for the network reveal
    keys = [(0, CX, CY, .35, 0), (2.2, CX, CY, .36, 0)]
    last_t = 2.2
    for i in range(7):
        x, y = pos[i]; z = zooms[i]
        a = max(last_t + .3, (3.0 if i == 0 else s[i] - .1)); b = a + .9
        if i == 0: a, b = 2.3, 3.4
        keys.append((a, keys[-1][1], keys[-1][2], keys[-1][3], keys[-1][4])) if a - keys[-1][0] > .05 else None
        keys.append((b, x, y, z, -2 if i % 2 == 0 else 2, "io"))
        nxt = s[i + 1] - .4 if i < 6 else s[6] + .1
        keys.append((max(nxt, b + .6), x + (30 if i % 2 else -30), y + 20, z * 1.08, -1.5 if i % 2 == 0 else 1.5))
        last_t = keys[-1][0]
    keys.append((s[6] + 1.5, CX, CY, .35, 0, "io")); keys.append((D + 1, CX, CY, .38, 0))
    clean = []
    for k in keys:                                  # strictly increasing times
        if clean and k[0] <= clean[-1][0] + .04: continue
        clean.append(k)
    cam = B.cam(clean).shake(s[4] - .1, 10, .4)

    th_t = s[6] + 1.0; th_d = min(max(sp[6] - 1.3, 3.2), 4.6)

    @film.scene(0, i0, name="board")
    def board_a(ctx, t, S):
        B.draw(ctx, S.T, cam, dim=.9 * (1 - seg(S.T, 1.6, 2.4)))
        bd.year_card(ctx, f"{abs(story['year'])} BC" if story["year"] < 0 else story["year"], S.T, .3, 2.1, story["year_sub"] or None)

    GROUND = {"day": "#B89B62", "dawn": "#A98B6A", "dusk": "#8E7A56", "night": "#6A5A44", "storm": "#7B6A50"}[ins["mood"]]
    HZ = int(H * .56)

    @film.scene(i0, i1, name="vintage insert", trans="iris", td=.8)
    @vt.silent()
    def insert(ctx, t, S):
        em.backdrop(ctx, t, ins["mood"], HZ, GROUND, cam_x=t * 60)
        em.skyline(ctx, W * .72 - t * 18, HZ - 140, .85, ins["setting"], "#6E6048", .6)
        em.army(ctx, W - 250 - t * 10, int(H * .66), 6, t, ins["foe"], rows=2, gap=84, s=.55, march=False, flip=True, banner=em.BLUE)
        em.army(ctx, 330 + t * 28, int(H * .84), 6, t, ins["hero"], rows=2, gap=100, s=.86, march=True, flip=False, banner=em.RED)
        em.smoke(ctx, W * .62 - t * 18, HZ - 100, t, 0.8, 1.8, drift=-60, c="#C9B58C", life=1.4)

    @film.scene(i1, s[5], name="intertitle", trans="cut")
    def inter(ctx, t, S): vt.intertitle(ctx, [ln for ln in ins["inter"] if ln] or ["And then,", "everything changed."], t)

    @film.scene(s[5], s[7], name="board finale", trans="iris", td=.8)
    def board_b(ctx, t, S):
        T = S.T; B.draw(ctx, T, cam)
        if story["believed"] and story["truth"]: bd.thesis(ctx, story["believed"], story["truth"], T, th_t, th_d)

    @film.scene(s[7], D, name="end title", trans="cut")
    def end(ctx, t, S):
        T = S.T; B.draw(ctx, T, cam, dim=1.0)
        bd.end_title(ctx, story["end_title"], T, s[7], f"{story['brand'].upper()}  *  A NEW STORY EVERY DAY")

    # ---- sound
    film.bed("drone", 0, i0, .7).bed("pulse", s[1], i0, .45).bed("projector", i0, s[5], .8).bed("drone", s[5], D, .8)
    film.cue(.3, "boom", weight=.7).cue(.4, "riser", dur=1.6, gain=.4)
    for i, c in enumerate(cards):
        t0 = 1.6 if i == 0 else s[i] - .2
        film.cue(t0 + .15, "whoosh").cue(t0 + .35, "paper")
        if c["tag"]: film.cue(s[i] + .25 * sp[i], "keys", n=max(6, len(c["tag"])))
        if i > 0: film.cue(s[i] + .3, "swish")
        if c["kind"] in ("doc", "news", "note"):
            film.cue(s[i] + .45 * sp[i], "scratch", dur=.45).cue(s[i] + .65 * sp[i], "scratch", dur=.4, gain=.5)
    film.cue(i0 - .1, "riser", dur=.8, gain=.3).cue(i0 + .2, "hooves", dur=max(1.0, i1 - i0 - .4), gain=.5).cue(i1, "impact", weight=.8)
    film.cue(th_t + .1, "keys", n=22).cue(th_t + 1.9, "scratch", dur=.4).cue(th_t + 2.4, "impact", weight=.7)
    film.cue(s[7], "glitch").cue(s[7], "boom")
    if voice_wav: film.voice(str(Path(voice_wav).resolve()))
    return film


def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=print):
    os.makedirs(work, exist_ok=True)
    json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False)
    film = build_film(story, work, voice_wav)
    log(f"  documentary film: {film.frames} frames, {len(film.scenes)} scenes, {procs} jobs")
    film.render("silent.mp4", jobs=max(1, int(procs)), chunk=6.0, crf=22)
    film.audio("audio.wav")
    ev.compose_vertical(story, Path(work) / "silent.mp4", Path(work) / "audio.wav", out_mp4, work, log, layout="full")
    return out_mp4
