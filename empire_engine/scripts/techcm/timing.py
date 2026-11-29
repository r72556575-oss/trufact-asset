"""Voiceover timing: find where every sentence of the script is spoken, so pictures and sounds land on the words.

  python3 scripts/align.py vo.mp3 script.txt        -> prints a table and writes timing.json
In a film file:  T = Timing.load("timing.json");  T[4].start;  T.at("Constantinople")
"""
import json, re, shutil, subprocess, sys
from pathlib import Path


def _ff():
    from .film import ffmpeg
    return ffmpeg()


def duration(path):
    if shutil.which("ffprobe"):
        o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
        try: return float(o.strip())
        except ValueError: pass
    e = subprocess.run([_ff(), "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", e).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def silences(path, noise_db=-35, d=0.2):
    e = subprocess.run([_ff(), "-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={d}", "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", e)]; en = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", e)]
    return list(zip(st, en + [None] * (len(st) - len(en))))


def sentences(text):
    text = re.sub(r"<[^>]+>|\[[^\]]+\]", " ", text)                   # drop <break/> and [tags]
    parts = re.split(r"(?<=[.!?।…])\s+|\n+", text)
    return [p.strip() for p in parts if re.search(r"\w", p)]


def weight(s):
    """Rough spoken length of a sentence: syllables for Roman text, letters for Devanagari, extra for digits and pauses."""
    w = 0
    for word in s.split():
        if re.search(r"[ऀ-ॿ]", word): w += max(1, len(re.findall(r"[ऄ-हक़-ॡ]", word)) - len(re.findall("्", word)))
        elif re.search(r"\d", word): w += 2 * len(re.findall(r"\d", word))
        else: w += max(1, len(re.findall(r"[aeiouy]+", word.lower())))
    return w + 0.6 * len(re.findall(r"[,;:—-]", s))


def align(text, vo, noise_db=-35, d=0.2):
    """Sentence start/end times. Spreads sentences over the spoken stretches by length, then snaps starts to real pauses."""
    S = sentences(text); D = duration(vo); sil = [(a, b if b is not None else D) for a, b in silences(vo, noise_db, d)]
    if len(sil) < max(2, len(S) // 3):                                 # tight delivery: listen harder
        sil = [(a, b if b is not None else D) for a, b in silences(vo, noise_db + 3, 0.14)]
    speech, t = [], 0.0
    for a, b in sil:
        if a > t + .02: speech.append((t, a))
        t = b
    if D > t + .02: speech.append((t, D))
    tot = sum(b - a for a, b in speech) or D; W = [weight(s) for s in S]; TW = sum(W) or 1
    def spot(fr):
        x = fr * tot
        for a, b in speech:
            if x <= b - a: return a + x
            x -= b - a
        return D
    ends = [b for a, b in sil] + [speech[0][0] if speech else 0.0]; starts, c = [], 0
    for w in W:
        g = spot(c / TW); near = min(ends, key=lambda e: abs(e - g)); starts.append(round(near if abs(near - g) < 1.1 else g, 2)); c += w
    for i in range(1, len(starts)):                                    # keep order
        if starts[i] <= starts[i - 1]: starts[i] = round(starts[i - 1] + .25, 2)
    out = []
    for i, s in enumerate(S):
        nxt = starts[i + 1] if i + 1 < len(S) else D
        pause = max((b - a for a, b in sil if starts[i] < a <= nxt), default=0)
        out.append(dict(i=i, text=s, start=starts[i], end=round(nxt, 2), pause_after=round(pause, 2)))
    return dict(duration=round(D, 2), sentences=out, silences=[(round(a, 2), round(b, 2)) for a, b in sil])


class _S:
    def __init__(self, d): self.__dict__.update(d); self.dur = self.end - self.start


class Timing:
    """Loaded timing.json. T[i] = sentence i (.start .end .dur .text). T.at('phrase') = when that phrase is spoken."""

    def __init__(self, data): self.duration = data["duration"]; self.s = [_S(x) for x in data["sentences"]]
    @classmethod
    def load(cls, path): return cls(json.load(open(path, encoding="utf-8")))
    def __getitem__(self, i): return self.s[i]
    def __len__(self): return len(self.s)

    def at(self, phrase, nth=0):
        """Time a word or phrase is spoken (estimated inside its sentence by position). Sync marks, stamps and hits to this."""
        hits = [s for s in self.s if phrase.lower() in s.text.lower()]
        if not hits: raise KeyError(f"'{phrase}' is not in the script")
        s = hits[min(nth, len(hits) - 1)]; k = s.text.lower().index(phrase.lower()) / max(1, len(s.text))
        return round(s.start + (s.dur - min(s.pause_after, s.dur * .5)) * k, 2)


def main():
    if len(sys.argv) < 3: sys.exit("usage: align.py voiceover.mp3 script.txt [--out timing.json] [--noise -35] [--d 0.2]")
    a = sys.argv; opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    r = align(Path(a[2]).read_text(encoding="utf-8"), a[1], float(opt("--noise", -35)), float(opt("--d", 0.2)))
    out = opt("--out", "timing.json"); json.dump(r, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"voiceover {r['duration']}s, {len(r['sentences'])} sentences, {len(r['silences'])} pauses -> {out}")
    for s in r["sentences"]: print(f"{s['i']:>3} | {s['start']:7.2f} - {s['end']:7.2f} | pause {s['pause_after']:.2f} | {s['text'][:90]}")
