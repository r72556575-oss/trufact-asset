"""Sound for TechCM films, made in code: synthesized effects, ambience beds, simple music beds, real CC0 foley
samples (assets/sfx.json), voiceover ducking and a measurable mix report. Needs numpy + ffmpeg only.

Every recipe is called by name from film.cue(t, "name", **kw) or film.bed("name", t0, t1, gain).
"""
import math, subprocess, wave
from pathlib import Path

import numpy as np

from .core import unpack
from .film import ffmpeg

SR = 44100
_cache = {}


# ---------------------------------------------------------------- building blocks
def _t(dur): return np.arange(int(dur * SR)) / SR


def band(sig, lo=0, hi=SR / 2, soft=0.25):
    """FFT band-pass with soft shoulders (no scipy needed)."""
    n = len(sig); F = np.fft.rfft(sig); f = np.fft.rfftfreq(n, 1 / SR); m = np.ones_like(f)
    if lo > 0: m *= np.clip((f - lo * (1 - soft)) / (lo * soft + 1e-9), 0, 1)
    if hi < SR / 2: m *= np.clip((hi * (1 + soft) - f) / (hi * soft + 1e-9), 0, 1)
    return np.fft.irfft(F * m, n)


def noise(dur, lo=20, hi=16000, seed=0):
    return band(np.random.default_rng(seed).standard_normal(int(dur * SR)), lo, hi)


def tone(freq, dur, shape="sine"):
    f = np.full(int(dur * SR), freq, float) if np.isscalar(freq) else np.asarray(freq, float)
    ph = np.cumsum(f) * math.tau / SR
    if shape == "saw": return sum(np.sin(ph * k) / k for k in range(1, 9)) * .6
    if shape == "tri": return np.sin(ph) + np.sin(ph * 3) / 9
    return np.sin(ph)


def sweep(f0, f1, dur, curve=1.0):
    return f0 + (f1 - f0) * np.linspace(0, 1, int(dur * SR)) ** curve


def env(n, a=.005, r=.2, hold=0.0, curve=2.0):
    """Attack / hold / release envelope over n samples (times in seconds)."""
    e = np.zeros(n); na = max(1, int(a * SR)); nh = int(hold * SR); nr = max(1, n - na - nh)
    e[:na] = np.linspace(0, 1, na)[:len(e[:na])]
    e[na:na + nh] = 1
    tail = np.linspace(1, 0, nr) ** curve; e[na + nh:na + nh + nr] = tail[:len(e[na + nh:na + nh + nr])]
    return e


def bell_env(n, peak=0.5, sharp=2.0):
    x = np.linspace(0, 1, n)
    return np.where(x < peak, (x / peak) ** sharp, ((1 - x) / (1 - peak)) ** sharp)


def reverb(sig, decay=1.2, wet=.3, seed=5, dark=4000):
    ir = noise(decay, 150, dark, seed) * np.exp(-np.linspace(0, 6, int(decay * SR)))
    n = len(sig) + len(ir); out = np.fft.irfft(np.fft.rfft(sig, n) * np.fft.rfft(ir, n), n)
    out *= (np.abs(sig).max() + 1e-9) / (np.abs(out).max() + 1e-9)
    dry = np.zeros(n); dry[:len(sig)] = sig
    return dry * (1 - wet * .5) + out * wet


def norm(sig, peak=1.0):
    return sig * (peak / (np.abs(sig).max() + 1e-9))


def loop_to(sig, n, xf=0.5):
    """Tile a bed to n samples with crossfades so the loop point cannot be heard."""
    x = int(xf * SR); L = len(sig) - x; out = np.zeros(n + len(sig)); f = np.linspace(0, 1, x); pos = 0
    while pos < n:
        s = sig.copy(); s[:x] *= f; s[-x:] *= f[::-1]; out[pos:pos + len(s)] += s; pos += L
    return out[:n]


def sample(name, pitch=1.0, lowpass=None):
    """A real recording from the bundled set (e.g. 'footstep-wood-001', 'impactmetal-heavy-002', 'dooropen-1')."""
    key = (name, pitch, lowpass)
    if key not in _cache:
        try: p = unpack("sfx") / (name + ".ogg")
        except Exception:                      # recordings missing: fall back to a synthesized knock so the mix still builds
            _cache[key] = impact(.5, .25) if "step" not in name else impact(.35, .12); return _cache[key]
        if not p.exists(): raise KeyError(f"no recording named '{name}'. Have: {sorted(x.stem for x in unpack('sfx').glob('*.ogg'))[:200]}")
        raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(int(SR / pitch)), "-"],
                             capture_output=True).stdout
        s = np.frombuffer(raw, np.float32).astype(float)
        _cache[key] = band(s, 0, lowpass) if lowpass and len(s) else s
    return _cache[key]


# ---------------------------------------------------------------- effect recipes (mono arrays)
def whoosh(dur=.55, lo=250, hi=5000, gain=1.0, seed=1):
    """Camera move / card slide. Longer + lower = heavier."""
    n = int(dur * SR); a, b = noise(dur, lo, lo * 3, seed), noise(dur, hi / 3, hi, seed + 1); x = np.linspace(0, 1, n)
    return (a * (1 - x) + b * x) * bell_env(n, .55, 2.2) * .7 * gain


def swish(dur=.22, **k): return whoosh(dur, 900, 9000, .6)


def impact(weight=1.0, dur=.7):
    """Low hit under a slam, stamp or cut."""
    n = int(dur * SR)
    return (tone(sweep(95, 38, dur, .4), dur) * env(n, .002, dur, curve=3) + noise(dur, 80, 1800, 3) * env(n, .001, .09) * .5) * weight


def boom(dur=2.2, weight=1.0):
    n = int(dur * SR)
    return (tone(sweep(60, 30, dur, .5), dur) * env(n, .004, dur, curve=2.5) + noise(dur, 30, 220, 4) * env(n, .01, dur, curve=3) * .6) * weight


def riser(dur=2.0, gain=.7):
    """Tension build into a reveal. End it exactly on the reveal frame."""
    n = int(dur * SR); x = np.linspace(0, 1, n)
    return (noise(dur, 400, 9000, 6) * x ** 2.2 * .5 + tone(sweep(110, 440, dur, 2), dur, "saw") * x ** 3 * .25) * gain


def tick(freq=2400, gain=.5):
    n = int(.03 * SR); return tone(freq, .03) * env(n, .001, .03) * gain


def keys(n=12, rate=22, seed=2, gain=.5):
    """Typewriter / HUD type-on: one click per character at rate chars/sec."""
    r = np.random.default_rng(seed); out = np.zeros(int((n / rate + .2) * SR))
    for i in range(n):
        c = (noise(.035, 1500, 7000, int(r.integers(1e6))) * env(int(.035 * SR), .001, .03) + tone(190, .035) * env(int(.035 * SR), .001, .03) * .6)
        p = int((i / rate + r.uniform(-.006, .006)) * SR); p = max(0, p); out[p:p + len(c)] += c * r.uniform(.6, 1)
    return out * gain


def stamp(weight=1.0):
    return impact(weight * .9, .5)[:int(.5 * SR)] + np.pad(noise(.12, 900, 5000, 8) * env(int(.12 * SR), .001, .1), (0, int(.38 * SR))) * .8


def scratch(dur=.5, gain=.5, seed=9):
    """Marker circle / underline being drawn."""
    n = int(dur * SR); w = .6 + .4 * np.sin(np.linspace(0, dur * 40, n) + np.random.default_rng(seed).uniform(0, 6))
    return noise(dur, 1800, 6500, seed) * w * bell_env(n, .3, 1.2) * gain


def paper(dur=.3, gain=.45, seed=11): return noise(dur, 1200, 7000, seed) * bell_env(int(dur * SR), .35, 1.5) * gain


def shutter(gain=.6):
    c = noise(.02, 2000, 9000, 12) * env(int(.02 * SR), .001, .02)
    return np.concatenate([c, np.zeros(int(.07 * SR)), c * .8]) * gain


def bubbles(n=7, dur=.9, seed=3, gain=.45):
    r = np.random.default_rng(seed); out = np.zeros(int((dur + .2) * SR))
    for _ in range(n):
        d = r.uniform(.04, .09); f0 = r.uniform(350, 900); b = tone(sweep(f0, f0 * 1.8, d), d) * env(int(d * SR), .004, d)
        p = int(r.uniform(0, dur) * SR); out[p:p + len(b)] += b * r.uniform(.4, 1)
    return band(out, 200, 3000) * gain


def splash(weight=1.0):
    return (noise(.9, 500, 9000, 13) * env(int(.9 * SR), .004, .9, curve=2.5) * .7 + np.pad(impact(.7, .4), (0, int(.5 * SR)))[:int(.9 * SR)]) * weight


def sonar(freq=880, gain=.5): return reverb(tone(freq, .12) * env(int(.12 * SR), .002, .12), 2.2, .55, dark=3000) * gain


def blip(freq=1300, gain=.35):
    a = tone(freq, .045) * env(int(.045 * SR), .002, .04); return np.concatenate([a, tone(freq * 1.34, .06) * env(int(.06 * SR), .002, .05)]) * gain


def data(dur=.6, seed=4, gain=.3):
    """HUD numbers ticking / readout chatter."""
    r = np.random.default_rng(seed); out = np.zeros(int(dur * SR)); p = 0
    while p < len(out) - 2000:
        b = tone(r.choice([900, 1200, 1500, 1800, 2400]), .022) * env(int(.022 * SR), .001, .02); out[p:p + len(b)] += b; p += int(r.uniform(.03, .06) * SR)
    return out * gain


def lock(gain=.4):
    """Target reticle locking on: three rising beeps."""
    return np.concatenate([np.concatenate([tone(f, .06) * env(int(.06 * SR), .002, .05), np.zeros(int(.05 * SR))]) for f in (880, 1100, 1480)]) * gain


def heartbeat(gain=.8):
    a = impact(.8, .25)[:int(.25 * SR)]; return np.concatenate([a, np.zeros(int(.03 * SR)), a * .7]) * gain


def sword(seed=1, gain=.5):
    r = np.random.default_rng(seed); d = .7; n = int(d * SR)
    ring = sum(tone(f * r.uniform(.97, 1.03), d) * np.exp(-np.linspace(0, k, n)) for f, k in ((1250, 7), (2930, 9), (4120, 11), (5710, 14), (7900, 18)))
    return (ring * .25 + noise(d, 2500, 12000, seed) * env(n, .001, .05)) * gain


def swords(n=4, seed=2, gain=.5):
    r = np.random.default_rng(seed); out = np.zeros(int((n * .22 + 1) * SR))
    for i in range(n):
        s = sword(seed + i, 1); p = int((i * .22 + r.uniform(0, .08)) * SR); out[p:p + len(s)] += s * r.uniform(.5, 1)
    return out * gain


def hooves(dur=2.0, bpm=150, gain=.5, seed=6):
    """Gallop: da-da-DUM pattern."""
    r = np.random.default_rng(seed); out = np.zeros(int((dur + .3) * SR)); beat = 60 / bpm; t = 0
    while t < dur:
        for off, g in ((0, .7), (.13, .8), (.26, 1)):
            h = (tone(sweep(140, 70, .07), .07) + noise(.07, 300, 2500, int(r.integers(1e6))) * .6) * env(int(.07 * SR), .001, .07)
            p = int((t + off * beat * 2) * SR); out[p:p + len(h)] += h[:len(out) - p] * g * r.uniform(.7, 1)
        t += beat * 2
    return out[:int(dur * SR)] * gain * np.minimum(1, np.linspace(0, 6, int(dur * SR))) * np.minimum(1, np.linspace(6, 0, int(dur * SR)))


def cannon(weight=1.0):
    return reverb(boom(1.2, 1) + np.pad(noise(.25, 400, 6000, 15) * env(int(.25 * SR), .001, .25), (0, int(.95 * SR))), 2.0, .4, dark=1800) * weight


def drum(weight=1.0): return reverb(tone(sweep(110, 62, .5, .3), .5) * env(int(.5 * SR), .002, .5, curve=3) + noise(.5, 100, 900, 16) * env(int(.5 * SR), .001, .08) * .5, 1.4, .3, dark=1500) * weight


def drums(n=4, gap=.5, weight=1.0):
    out = np.zeros(int((n * gap + 2.2) * SR)); d = drum(weight)
    for i in range(n): p = int(i * gap * SR); out[p:p + len(d)] += d * (1.0 if i == n - 1 else .75)
    return out


def bell(freq=440, gain=.4, dur=2.5):
    n = int(dur * SR); return sum(tone(freq * m, dur) * np.exp(-np.linspace(0, k, n)) * a for m, k, a in ((1, 5, 1), (2.76, 7, .5), (5.4, 9, .3), (8.93, 12, .18))) * gain


def horn(dur=2.2, freq=98, gain=.5):
    n = int(dur * SR); return reverb(band(tone(freq, dur, "saw"), 60, 900) * env(n, .35, .5, hold=dur - .9), 1.8, .35, dark=1500) * gain


def crowd(dur=3.0, gain=.4, seed=7):
    n = int(dur * SR); lfo = .6 + .4 * np.sin(np.linspace(0, dur * 5, n)) * np.sin(np.linspace(0, dur * 1.7, n) + 1)
    return noise(dur, 250, 1800, seed) * lfo * bell_env(n, .35, 1.2) * gain


def thunder(dur=3.5, gain=.8, seed=8):
    n = int(dur * SR); r = np.random.default_rng(seed); e = np.exp(-np.linspace(0, 4, n)) * (1 + .6 * np.sin(np.linspace(0, 30, n) + r.uniform(0, 6)))
    return noise(dur, 25, 300, seed) * e * gain


def glitch(dur=.3, seed=5, gain=.4):
    r = np.random.default_rng(seed); n = int(dur * SR); s = np.sign(noise(dur, 200, 8000, seed)) * .3; hold = np.repeat(r.uniform(0, 1, n // 400 + 1), 400)[:n]
    return s * (hold > .45) * gain


def pop(gain=.4): return tone(sweep(500, 1100, .05), .05) * env(int(.05 * SR), .002, .05) * gain


def ding(freq=1568, gain=.3): return bell(freq, gain, 1.2)


def arrow_fly(gain=.45): return whoosh(.35, 1500, 11000, gain, 14)


def ink(dur=1.6, gain=.3): return noise(dur, 700, 5000, 17) * bell_env(int(dur * SR), .25, 1.0) * gain


def gunshot(weight=1.0):
    return reverb(noise(.18, 300, 9000, 18) * env(int(.18 * SR), .0005, .18, curve=3) + np.pad(impact(.9, .3), (0, 0))[:int(.18 * SR)], 1.6, .35, dark=2500) * weight


def step(surface="concrete", i=0, pitch=1.0): return sample(f"footstep-{surface}-00{i % 5}", pitch) * .8


def sfx(file="impactwood-medium-000", pitch=1.0, lowpass=None, gain=1.0): return sample(file, pitch, lowpass) * gain


RECIPES = {k: v for k, v in globals().items() if callable(v) and k in (
    "whoosh swish impact boom riser tick keys stamp scratch paper shutter bubbles splash sonar blip data lock heartbeat sword swords "
    "hooves cannon drum drums bell horn crowd thunder glitch pop ding arrow_fly ink gunshot step sfx").split()}


# ---------------------------------------------------------------- beds (looped ambience and music)
def _pad(freqs, dur, cut=900):
    n = int(dur * SR); s = sum(tone(f * d, dur, "saw") for f in freqs for d in (.997, 1.003))
    return band(s, 40, cut) * env(n, dur * .3, dur * .3, hold=dur * .4, curve=1)


def bed_tile(name, seed=0):
    d = 12.0; n = int(d * SR); x = np.linspace(0, d, n)
    if name == "underwater":   # deep pressure rumble + slow swell
        return norm(noise(d, 30, 260, 21) * (.7 + .3 * np.sin(x * .9)) + noise(d, 300, 900, 22) * .12 * (.5 + .5 * np.sin(x * .5 + 1)), .5)
    if name == "surface":      # open water: wind and small waves
        return norm(noise(d, 200, 3500, 23) * (.45 + .35 * np.sin(x * math.tau / 6) ** 2) + noise(d, 60, 250, 24) * .4, .45)
    if name == "wind": return norm(noise(d, 150, 1200, 25) * (.5 + .5 * np.sin(x * .7) * np.sin(x * .23 + 2)), .4)
    if name == "room": return norm(noise(d, 60, 500, 26), .12)
    if name == "air": return norm(noise(d, 500, 4000, 27), .08)
    if name == "rain": return norm(noise(d, 1500, 11000, 28) * (.85 + .15 * np.sin(x * 3)) + noise(d, 200, 900, 29) * .3, .4)
    if name == "night": return norm(noise(d, 80, 400, 30) * .5 + tone(4300, d) * (np.sin(x * 38) > .6) * (np.sin(x * 2.1) > 0) * .05, .2)
    if name == "street": return norm(noise(d, 80, 900, 31) * (.6 + .4 * np.sin(x * .4)), .25)
    if name == "battle": return norm(noise(d, 200, 1600, 32) * (.6 + .4 * np.sin(x * 2.3) * np.sin(x * .7)) + noise(d, 40, 160, 33) * .5, .45)
    if name == "fire": return norm(noise(d, 300, 2500, 34) * .4 + (np.random.default_rng(35).random(n) > .9993) * 3.0, .3)
    if name == "projector": return norm((np.sin(x * math.tau * 24) > .82) * noise(d, 900, 4500, 36) * .8 + noise(d, 3000, 9000, 37) * .15, .3)
    if name == "drone":        # dark documentary drone
        return norm(_pad([55, 82.4, 110], d, 500) + tone(55, d) * .5 * (.8 + .2 * np.sin(x * .6)), .45)
    if name == "pulse":        # ticking tension pulse, 100 bpm eighths
        out = np.zeros(n); t = tone(73.4, .16) * env(int(.16 * SR), .004, .16)
        for i in range(int(d / .3)): p = int(i * .3 * SR); out[p:p + len(t)] += t[:n - p] * (1 if i % 4 == 0 else .55)
        return norm(out + _pad([73.4, 110], d, 400) * .5, .4)
    moods = dict(warm=[[220, 277.2, 329.6], [196, 246.9, 293.7], [174.6, 220, 261.6], [196, 246.9, 293.7]],
                 sad=[[220, 261.6, 329.6], [174.6, 220, 261.6], [130.8, 196, 261.6], [196, 246.9, 293.7]],
                 tense=[[110, 164.8, 220], [116.5, 174.6, 233.1], [110, 164.8, 220], [103.8, 155.6, 207.7]],
                 hopeful=[[261.6, 329.6, 392], [196, 293.7, 392], [220, 261.6, 329.6], [174.6, 261.6, 349.2]],
                 epic=[[73.4, 110, 146.8], [87.3, 130.8, 174.6], [65.4, 98, 130.8], [98, 146.8, 196]])
    if name in moods:
        out = np.concatenate([_pad(ch, d / 4, 1400 if name != "epic" else 700) for ch in moods[name]])[:n]
        if name == "epic":
            dr = drum(1.0)
            for b in (0, 1.5, 3, 4.5, 6, 7.5, 9, 10.5, 11.25): p = int(b * SR); out[p:p + len(dr)] += dr[:n - p] * .9
        return norm(out, .4)
    raise KeyError(f"unknown bed '{name}'")


BEDS = "underwater surface wind room air rain night street battle fire projector drone pulse warm sad tense hopeful epic".split()


# ---------------------------------------------------------------- the mix
class Mix:
    def __init__(self, dur):
        self.dur = dur; self.n = int(dur * SR); self.fx = np.zeros((self.n, 2)); self.amb = np.zeros((self.n, 2)); self.vo = None; self.log = []

    def _add(self, bus, sig, t, gain=1.0, pan=0.0):
        p = int(t * SR)
        if p >= self.n or len(sig) == 0: return
        if p < 0: sig = sig[-p:]; p = 0
        sig = sig[:self.n - p]; a = (pan + 1) * math.pi / 4
        bus[p:p + len(sig), 0] += sig * gain * math.cos(a) * 1.414; bus[p:p + len(sig), 1] += sig * gain * math.sin(a) * 1.414

    def play(self, name, t, gain=1.0, pan=0.0, pitch=None, wet=0.0, **kw):
        """One effect at time t. pan -1..1. wet adds room reverb. Extra kwargs go to the recipe."""
        if name not in RECIPES: raise KeyError(f"unknown sound '{name}'. Have: {sorted(RECIPES)}")
        if pitch is not None and name in ("sfx", "step"): kw["pitch"] = pitch
        s = RECIPES[name](**kw)
        if pitch is not None and name not in ("sfx", "step"):
            idx = np.arange(0, len(s), pitch); s = np.interp(idx, np.arange(len(s)), s)
        if wet: s = reverb(s, 1.3, wet)
        self._add(self.fx, s, t, gain, pan); self.log.append((round(t, 2), name))

    def bed(self, name, t0=0.0, t1=None, gain=1.0, fade=1.0):
        t1 = self.dur if t1 is None else min(t1, self.dur); n = int((t1 - t0) * SR)
        if n <= 0: return
        if ("bed", name) not in _cache: _cache[("bed", name)] = bed_tile(name)
        s = loop_to(_cache[("bed", name)], n, 1.0); f = min(int(fade * SR), n // 2)
        s[:f] *= np.linspace(0, 1, f); s[-f:] *= np.linspace(1, 0, f)
        self._add(self.amb, s, t0, gain); self.log.append((round(t0, 2), "bed:" + name))

    def music_file(self, path, t0=0.0, gain=.25):
        raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
        self._add(self.amb, np.frombuffer(raw, np.float32).astype(float), t0, gain)

    def voice(self, path, at=0.0, gain_db=0.0):
        raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
        v = norm(np.frombuffer(raw, np.float32).astype(float), .8) * 10 ** (gain_db / 20)
        self.vo = np.zeros(self.n); p = int(at * SR); v = v[:self.n - p]; self.vo[p:p + len(v)] = v

    def master(self):
        fx, amb = self.fx.copy(), self.amb.copy()
        if self.vo is not None:      # duck effects and beds under speech so every word stays clear
            w = int(.12 * SR); e = np.convolve(np.abs(self.vo), np.ones(w) / w, "same"); k = np.clip(e / .06, 0, 1)[:, None]
            amb *= 1 - .62 * k; fx *= 1 - .30 * k
            out = fx * .55 + amb * .5 + self.vo[:, None]
        else:
            out = fx * .8 + amb * .7
        pk = np.abs(out).max() + 1e-9
        return out * min(1.0, .89 / pk) if pk > .89 else out

    def export(self, path):
        o = (np.clip(self.master(), -1, 1) * 32767).astype("<i2")
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(o.tobytes())
        return path

    def report(self):
        """Numbers to state honestly in the delivery note (the model cannot listen)."""
        def db(x): return 20 * math.log10(max(1e-9, float(np.sqrt(np.mean(np.square(x))))))
        m = self.master(); mono = m.mean(1); F = np.abs(np.fft.rfft(mono[:min(len(mono), SR * 60)])); f = np.fft.rfftfreq(min(len(mono), SR * 60), 1 / SR)
        cen = float((F * f).sum() / (F.sum() + 1e-9))
        return (f"audio: {self.dur:.1f}s | effects {len([l for l in self.log if not l[1].startswith('bed:')])} | beds {len([l for l in self.log if l[1].startswith('bed:')])} | "
                f"voice {'yes' if self.vo is not None else 'no'} | master RMS {db(m):.1f} dBFS, peak {20 * math.log10(np.abs(m).max() + 1e-9):.1f} dBFS, "
                f"fx RMS {db(self.fx):.1f}, beds RMS {db(self.amb):.1f}, spectral centroid {cen:.0f} Hz")
