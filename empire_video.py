"""Empire-style video engine for TruFact (replaces the Low-Poly Atlas engine).

Story (route places with lat/lon, years, counter, English captions) + Hindi voice timing
  -> animated parchment-map film drawn by the TechCM Empire engine (empire_engine/, python + pycairo + ffmpeg, offline)
  -> 1080x1920 vertical Short: the 16:9 film sits on a blurred copy of itself, title on top, English captions below.

Same two entry points as the old atlas.py, so generate.py / run_daily.py need no other change:
    make_story(script, starts, speech, total, brand)   and   render_video(story, web, work, voice_wav, out_mp4, procs, log=...)
"""
import os, sys, math, json, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE / "empire_engine"
FPS = 30
ROLES = {"archer", "british", "chola", "janissary", "king", "knight", "maratha", "merchant", "mongol", "mughal", "peasant", "queen", "rajput", "scholar", "soldier", "sultan"}
MOODS = {"day", "dawn", "dusk", "night", "storm"}
SETTINGS = {"ottoman", "mughal", "temple", "europe", "town"}
MARCHERS = {"horse", "ship", "banner"}


# ------------------------------------------------------------------ small helpers
def _hav(a, b):
    """great-circle distance in km between (lat, lon) pairs"""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _year_label(y):
    y = int(round(y))
    return f"{abs(y)} BC" if y < 0 else str(y)


def caption_groups(text, t0, t1, maxc=24):
    words = text.split(); groups, cur = [], []
    for w in words:
        if cur and (len(" ".join(cur + [w])) > maxc or len(cur) >= 4): groups.append(cur); cur = []
        cur.append(w)
    if cur: groups.append(cur)
    tot = sum(len(" ".join(g)) + 3 for g in groups); out, t = [], t0
    for g in groups:
        d = (t1 - t0) * (len(" ".join(g)) + 3) / tot; out.append([round(t, 3), round(t + d, 3), " ".join(g)]); t += d
    return out


def _pick(v, allowed, default):
    v = str(v or "").strip().lower()
    return v if v in allowed else default


def _num(v, default):
    try: return float(v)
    except Exception: return default


# ------------------------------------------------------------------ story
def make_story(script, starts, speech, total, brand="TruFact"):
    """script: the model's JSON. starts/speech: seconds per beat (7 story beats + 1 follow card)."""
    clean = lambda t, m: str(t).strip()[:m]
    route = [{"name": clean(p["name"], 16), "date": clean(p.get("date", ""), 16).upper(), "lat": float(p["lat"]), "lon": float(p["lon"])} for p in script["route"]]
    cnt = script["counter"]
    b = script.get("battle") or {}
    bl = route[-1]
    battle = {"name": clean(b.get("name") or bl["name"], 16).upper(), "lat": _num(b.get("lat"), bl["lat"]), "lon": _num(b.get("lon"), bl["lon"])}
    if not (-90 <= battle["lat"] <= 90 and -180 <= battle["lon"] <= 180): battle["lat"], battle["lon"] = bl["lat"], bl["lon"]
    y0 = int(_num(script.get("year_from"), 0)) or None
    y1 = int(_num(script.get("year_to"), 0)) or None
    if y0 is None and y1 is None: y0 = y1 = 1000
    y0 = y0 if y0 is not None else y1
    y1 = y1 if y1 is not None else y0
    battle["year"] = _year_label(y1)
    s = [float(x) for x in starts]; sp = [float(x) for x in speech]
    caps = []
    for i, bt in enumerate(script["beats"]): caps += caption_groups(bt["english"], s[i] + 0.02, s[i] + sp[i] - 0.02)
    caps += caption_groups(f"Follow {brand} for a new story every day", s[7] + 0.02, s[7] + sp[7] - 0.02)
    val = float(cnt["value"])
    return {
        "title": [clean(script["title_lines"][0], 18), clean(script["title_lines"][1], 18)],
        "date_chip": clean(script["date_chip"], 34).upper(), "brand": brand,
        "route": route, "battle": battle, "years": [y0, y1],
        "counter": {"value": val, "unit": clean(cnt["unit"], 10).upper(), "label": clean(cnt["label"], 30).upper(), "about": bool(cnt.get("about", True))},
        "arrow_label": clean(script.get("arrow_label", ""), 26).upper(), "trick_label": clean(script.get("trick_label", ""), 26).upper(),
        "take": [clean(script["take_lines"][0], 22), clean(script["take_lines"][1], 22)],
        "hero": _pick(script.get("hero_role"), ROLES, "soldier"), "foe": _pick(script.get("foe_role"), ROLES, "soldier"),
        "mood": _pick(script.get("mood"), MOODS, "dusk"), "setting": _pick(script.get("setting"), SETTINGS, "town"),
        "marcher": _pick(script.get("marcher"), MARCHERS, "horse"),
        "s": [round(x, 3) for x in s], "sp": [round(x, 3) for x in sp], "D": round(float(total), 3), "caps": caps,
    }


# ------------------------------------------------------------------ the film
def _engine():
    sp = str(ENGINE / "scripts")
    if sp not in sys.path: sys.path.insert(0, sp)
    import techcm
    return techcm


def build_film(story, work, voice_wav=None):
    _engine()
    from techcm import (Film, Cam, seg, smooth, lerp, clamp, text, typed, flash, pulse, rrect, fs, ell, stroke)
    from techcm import empire as em

    D = story["D"]; s = story["s"]; route = story["route"]; n = len(route)
    film = Film(finish="empire", fade_in=.5, fade_out=.9, workdir=Path(work))
    lonlat = [(p["lon"], p["lat"]) for p in route]
    bt = story["battle"]
    # geography -> camera
    lons = [p[0] for p in lonlat] + [bt["lon"]]; lats = [p[1] for p in lonlat] + [bt["lat"]]
    clon, clat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    lon_span, lat_span = max(lons) - min(lons), max(lats) - min(lats)
    k_aspect = math.cos(math.radians(clat)) * 1080 / 1920
    wfit = max(lon_span * 1.55, lat_span * 1.55 / max(k_aspect, .2), 6.0)
    wfit = min(wfit, 150.0)
    blon, blat = bt["lon"], bt["lat"]
    fx, fy = clon * .4 + blon * .6, clat * .4 + blat * .6
    mcam = em.MapCam([(0, clon, clat, min(wfit * 1.7, 170)),
                      (s[1] + .2, clon, clat, wfit * 1.15, "io"),
                      (s[2], clon, clat, wfit * 1.05, "io"),
                      (s[4], clon, clat, wfit * 1.05),
                      (s[5], fx, fy, wfit * 1.0, "io"),
                      (s[6], blon * .85 + clon * .15, blat * .85 + clat * .15, wfit * .85, "io"),
                      (s[7], clon, clat, min(wfit * 1.8, 170), "io"),
                      (D + 1, clon, clat, min(wfit * 1.8, 170))])

    # route progress as a function of film time: first part in beats 1-2, a pause for the story scene, the rest in beats 4-5
    dist = [0.0]
    for i in range(1, n): dist.append(dist[-1] + _hav((route[i - 1]["lat"], route[i - 1]["lon"]), (route[i]["lat"], route[i]["lon"])))
    total_d = max(dist[-1], 1.0); frac = [d / total_d for d in dist]
    u1 = min(frac, key=lambda f: abs(f - .4)); u1 = u1 if 0 < u1 < 1 else .4
    a1, b1, a2, b2 = s[1] + .2, s[2] - .15, s[4] + .2, s[5] - .3

    def route_u(T):
        if T < s[2]: return u1 * smooth(seg(T, a1, b1))
        if T < s[4]: return u1
        return lerp(u1, 1.0, smooth(seg(T, a2, b2)))

    pop = []
    for i, f in enumerate(frac):
        if i == 0: pop.append(.6); continue
        T = 0.0
        while T < D and route_u(T) < f - .015: T += .05
        pop.append(min(T, D - .5))
    battle_t = s[5] + .15
    battle_at_end = abs(blon - route[-1]["lon"]) < .4 and abs(blat - route[-1]["lat"]) < .4     # the battle label names the last place already
    y0, y1 = story["years"]
    cnt = story["counter"]
    sides = ["t", "b"]
    PAPER = "#F3E7C6"

    def draw_map(ctx, T, final=False):
        P = mcam.proj(T)
        em.parchment(ctx); em.basemap(ctx, P, T)
        for i, p in enumerate(route):
            kind = "capital" if i == 0 else ("fort" if i == n - 1 else "dot")
            side = sides[i % 2] if i not in (0, n - 1) else ("t" if i == 0 else "b")
            nm = "" if (i == n - 1 and battle_at_end) else p["name"].title()
            em.city(ctx, P, p["lon"], p["lat"], nm, seg(T, pop[i], pop[i] + .7), kind, side, 46)
        u = 1.0 if final else route_u(T)
        if u > 0:
            pts = em.route(ctx, P, lonlat, em.RED, u, width=11)
            if not final: em.marcher(ctx, pts, u, T, story["marcher"], .3)
        em.battle(ctx, P, blon, blat, T, battle_t, bt["name"], bt["year"], size=46)
        em.frame(ctx); em.compass(ctx, 1760, 905, 70, T)
        if not final:
            yr = lerp(y0, y1, route_u(T))
            em.year_plate(ctx, _year_label(yr), label="ROUTE APPROXIMATE", u=seg(T, .5, 1.1))
            c0 = s[5] + .5
            if T > c0:
                al = seg(T, c0, c0 + .5); val = cnt["value"] * smooth(seg(T, c0, c0 + 1.5))
                x, y, w, h = 90, 790, 600, 190
                ctx.save(); rrect(ctx, x, y, w, h, 8); fs(ctx, PAPER, em.INK, 3, al); rrect(ctx, x + 9, y + 9, w - 18, h - 18, 5); stroke(ctx, em.INK, 1.4, al)
                shown = f"{'~' if cnt['about'] else ''}{int(round(val)):,} {cnt['unit']}"
                text(ctx, shown, x + w / 2, y + 108, 84, em.RED, "title", align="center", a=al, max_w=w - 50)
                text(ctx, cnt["label"], x + w / 2, y + 156, 30, em.INK, "sc", align="center", a=al, track=.18, max_w=w - 44)
                ctx.restore()

    # ---- scene plan: map -> story scene -> map -> victory scene -> brand map
    @film.scene(0, s[2], name="map open")
    def map_a(ctx, t, S): draw_map(ctx, S.T)

    cam_b = Cam([(0, 960, 540, 1.0, 0), (s[4] - s[2], 1010, 525, 1.12, 0, "io")], hand=6).shake(s[3] - s[2] + .08, 18, .5)
    GROUND = {"day": "#B89B62", "dawn": "#A98B6A", "dusk": "#9C8256", "night": "#6E5E48", "storm": "#7D6B52"}[story["mood"]]
    skyc = "#7E6748"

    @film.scene(s[2], s[4], name="the problem and the trick", trans="wipe", td=.7)
    def scene_b(ctx, t, S):
        trick_t = s[3] - s[2] + .08
        cam_b.apply(ctx, t, .3); em.backdrop(ctx, t, story["mood"], 800, GROUND); ctx.identity_matrix()
        cam_b.apply(ctx, t, .6); em.skyline(ctx, 1400, 640, .7, story["setting"], skyc, .55); ctx.identity_matrix()
        cam_b.apply(ctx, t)
        em.army(ctx, 1500, 935, 10, t, story["foe"], rows=2, gap=96, s=.62, march=False, flip=True, banner=em.BLUE)
        em.army(ctx, 480, 945, 8, t, story["hero"], rows=2, gap=104, s=.66, march=False, banner=em.RED)
        em.figure(ctx, 930, 1015, 1.15, t, story["hero"], "point" if t >= trick_t else "stand")
        em.smoke(ctx, 1380, 640, t, trick_t, 2.0, drift=20, c="#5E5448")
        ctx.identity_matrix()
        flash(ctx, .45 * pulse(t, trick_t, .03, .3), "#FFE9B0")
        if story["arrow_label"]:
            text(ctx, typed(story["arrow_label"], seg(t, .3, 1.3)), 110, 150, 70, "#F7EED6", "title", a=1 - seg(t, trick_t - .2, trick_t + .2), shadow=("#2A1A0C", 0, 5, .7), max_w=1500)
        if story["trick_label"]:
            text(ctx, typed(story["trick_label"], seg(t, trick_t + .1, trick_t + 1.1)), 110, 150, 70, em.GOLD, "title", shadow=("#2A1A0C", 0, 5, .7), max_w=1500)

    @film.scene(s[4], s[6], name="march and battle", trans="wipe", td=.7)
    def map_c(ctx, t, S): draw_map(ctx, S.T)

    cam_d = Cam([(0, 960, 540, 1.0, 0), (s[7] - s[6], 990, 530, 1.1, 0, "io")], hand=6)

    @film.scene(s[6], s[7], name="victory", trans="fade", td=.6)
    def scene_d(ctx, t, S):
        cam_d.apply(ctx, t, .3); em.backdrop(ctx, t, "dawn", 800, "#A98B6A"); ctx.identity_matrix()
        cam_d.apply(ctx, t, .6); em.skyline(ctx, 1380, 640, .7, story["setting"], skyc, .5); ctx.identity_matrix()
        cam_d.apply(ctx, t)
        em.army(ctx, 1250, 945, 9, t, story["hero"], rows=2, gap=100, s=.6, march=False, banner=em.RED)
        em.figure(ctx, 760, 1015, 1.25, t, story["hero"], "raise")
        em.flag(ctx, 1000, 330, 1.3, t, em.RED)
        ctx.identity_matrix()
        text(ctx, story["take"][0], 960, 190, 92, "#F7EED6", "title", align="center", a=seg(t, .2, .8), shadow=("#2A1A0C", 0, 5, .7), max_w=1700)
        text(ctx, story["take"][1], 960, 310, 92, em.GOLD, "title", align="center", a=seg(t, .9, 1.5), shadow=("#2A1A0C", 0, 5, .7), max_w=1700)

    @film.scene(s[7], D, name="follow card", trans="fade", td=.6)
    def map_e(ctx, t, S):
        draw_map(ctx, S.T, final=True)
        em.title_card(ctx, story["brand"].upper(), "A NEW STORY EVERY DAY", seg(t, .15, 1.3), y=540)

    # ---- sound
    film.bed("epic", 0, D, .5).bed("wind", 0, s[2], .45).bed("battle", s[2], s[4], .5).bed("wind", s[4], s[6], .4)
    film.cue(.3, "whoosh", dur=.9, lo=150, hi=1500).cue(.5, "drum")
    for i, T in enumerate(pop):
        if T < D - .6: film.cue(T, "pop", gain=.8)
    film.cue(a1, "ink", dur=max(.8, b1 - a1), gain=.5).cue(a2, "ink", dur=max(.8, b2 - a2), gain=.5)
    if story["marcher"] == "horse": film.cue(a2, "hooves", dur=max(1.0, b2 - a2))
    else: film.cue(a2, "whoosh", dur=max(1.0, b2 - a2), lo=120, hi=900)
    film.cue(s[2] - .1, "whoosh", dur=.6).cue(s[2] + .3, "drums", n=4, gap=.5)
    film.cue(s[3] + .08, "horn").cue(s[3] + .08, "impact", weight=.8)
    film.cue(s[4] - .1, "whoosh", dur=.6)
    film.cue(battle_t, "swords").cue(battle_t, "impact").cue(s[5] + .5, "ink", dur=1.4, gain=.4)
    film.cue(s[6] - .1, "whoosh", dur=.5).cue(s[6] + .2, "horn", gain=.8)
    film.cue(s[7] + .1, "paper").cue(s[7] + .2, "drum")
    if voice_wav: film.voice(str(Path(voice_wav).resolve()))
    return film


# ------------------------------------------------------------------ vertical Short: captions + layout
def _ass_time(t):
    cs = int(round(t * 100)); h, r = divmod(cs, 360000); m, r = divmod(r, 6000); sec, c = divmod(r, 100)
    return f"{h}:{m:02d}:{sec:02d}.{c:02d}"


def write_ass(story, path, full=False):
    cream, dark, red = "&H00D6EEF7", "&H000C1A2A", "&H002D31D0"
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            f"Style: Title,Anton,150,{cream},{cream},{dark},&H00000000,0,0,0,0,100,100,2,0,1,9,4,8,40,40,150,1\n"
            f"Style: Chip,Barlow Condensed,64,{cream},{cream},{dark},&H00000000,-1,0,0,0,100,100,4,0,1,6,2,8,40,40,500,1\n"
            + (f"Style: Cap,Barlow Condensed,92,{cream},{cream},{dark},&H00000000,-1,0,0,0,100,100,1,0,1,8,3,2,90,90,380,1\n" if full else
               f"Style: Cap,Barlow Condensed,100,{cream},{cream},{dark},&H00000000,-1,0,0,0,100,100,1,0,1,8,3,8,40,40,1380,1\n") +
            f"Style: Brand,Barlow Condensed,56,{cream},{cream},{dark},&H00000000,-1,0,0,0,100,100,6,0,1,5,2,2,40,40,110,1\n\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    ev = []
    D = story["D"]
    t_end = min(D - .3, 5.2) if full else D - .3            # full-screen picture: the headline only opens the video
    if not full: ev.append(f"Dialogue: 0,{_ass_time(.25)},{_ass_time(t_end)},Title,,0,0,0,,{{\\fad(300,400)}}{story['title'][0].upper()}\\N{{\\c{red}}}{story['title'][1].upper()}")
    if not full: ev.append(f"Dialogue: 0,{_ass_time(.8)},{_ass_time(t_end)},Chip,,0,0,0,,{{\\fad(300,400)}}{story['date_chip']}")
    for a, b, t in story["caps"]:
        ev.append(f"Dialogue: 1,{_ass_time(a)},{_ass_time(b)},Cap,,0,0,0,,{t.replace(chr(10), ' ').upper()}")
    if not full: ev.append(f"Dialogue: 0,{_ass_time(D - 3.0)},{_ass_time(D - .2)},Brand,,0,0,0,,{{\\fad(300,300)}}{story['brand'].upper()}")
    Path(path).write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


def compose_vertical(story, silent, audio, out_mp4, work, log=print, layout="blurpad"):
    """layout "full": the film is already 1080x1920, only captions are added. "blurpad": a 16:9 film centred on a blurred copy."""
    from techcm import core
    fonts = core.unpack("fonts")
    work = Path(work).resolve(); silent = Path(silent).resolve(); audio = Path(audio).resolve()      # cwd changes below, so every path must be absolute
    ass = work / "captions.ass"; write_ass(story, ass, full=(layout == "full"))
    fc = (f"[0:v]ass=captions.ass:fontsdir={fonts}[v]") if layout == "full" else ("[0:v]split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=32:3,eq=brightness=-0.12:saturation=0.9[bg];"
          "[b]scale=1080:608:flags=lanczos[fg];[bg][fg]overlay=0:656[v0];"
          f"[v0]ass=captions.ass:fontsdir={fonts}[v]")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-filter_complex", fc, "-map", "[v]", "-map", "1:a",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-t", f"{story['D']:.3f}", "-movflags", "+faststart", str(Path(out_mp4).resolve())]
    subprocess.run(cmd, cwd=str(work), check=True)
    log(f"  vertical Short written: {out_mp4}")


def render_video(story, web_dir, work, voice_wav, out_mp4, procs=3, quality=None, log=print):
    """web_dir is ignored (kept for the old atlas signature). work = scratch dir."""
    os.makedirs(work, exist_ok=True)
    json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False)
    film = build_film(story, work, voice_wav)
    log(f"  empire film: {film.frames} frames, {len(film.scenes)} scenes, {procs} jobs")
    film.render("silent.mp4", jobs=max(1, int(procs)), chunk=6.0, crf=22)
    film.audio("audio.wav")
    compose_vertical(story, Path(work) / "silent.mp4", Path(work) / "audio.wav", out_mp4, work, log)
    return out_mp4
