"""Real-world geography, offline: coastlines, big lakes, rivers, countries (India drawn with its official outline)
and Indian states, from Natural Earth (public domain), bundled as text in assets/geo.json.

    P = Proj((20, 28, 48, 46), (0, 0, 1920, 1080))     # lon0, lat0, lon1, lat1 -> screen rect
    land(ctx, P); fill(ctx, "#d8c49a")                 # every coastline in view as one path
    x, y = P.xy(28.98, 41.01)                          # Istanbul
"""
import gzip, json, math

from .core import ASSETS, poly

_D = None


def data():
    global _D
    if _D is None:
        import base64
        _D = json.loads(gzip.decompress(base64.b64decode(json.loads((ASSETS / "geo.json").read_text())["gz_b64"])))
        _D["_bb"] = {}
    return _D


def _bbox(ring):
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


class Proj:
    """Flat map projection fitted to a lon/lat box. The box is grown to fill the rect, keeping true shapes at its latitude."""

    def __init__(self, box, rect=(0, 0, 1920, 1080)):
        lon0, lat0, lon1, lat1 = box; x, y, w, h = rect
        self.k = math.cos(math.radians((lat0 + lat1) / 2)); self.cx, self.cy = (lon0 + lon1) / 2, (lat0 + lat1) / 2
        self.s = min(w / ((lon1 - lon0) * self.k), h / (lat1 - lat0)); self.ox, self.oy = x + w / 2, y + h / 2
        self.rect = rect
        self.box = (self.cx - w / 2 / self.s / self.k, self.cy - h / 2 / self.s, self.cx + w / 2 / self.s / self.k, self.cy + h / 2 / self.s)

    def xy(self, lon, lat):
        return self.ox + (lon - self.cx) * self.k * self.s, self.oy - (lat - self.cy) * self.s

    def pts(self, ring):
        return [self.xy(a, b) for a, b in ring]

    def km(self, km):
        """Screen pixels for a distance in kilometres (for scale bars and radii)."""
        return km / 111.32 * self.s

    def sees(self, bb, pad=2.0):
        b = self.box
        return not (bb[2] < b[0] - pad or bb[0] > b[2] + pad or bb[3] < b[1] - pad or bb[1] > b[3] + pad)


def _rings(P, rings, key):
    d = data(); bbs = d["_bb"].setdefault(key, [_bbox(r) for r in rings])
    return [r for r, bb in zip(rings, bbs) if P.sees(bb)]


def land(ctx, P):
    """Add all visible land to the current path (then fill / stroke / clip it)."""
    for r in _rings(P, data()["land"], "land"): poly(ctx, P.pts(r))


def lakes(ctx, P):
    for r in _rings(P, data()["lakes"], "lakes"): poly(ctx, P.pts(r))


def rivers(P, names=None):
    """Visible rivers as lists of screen points. names=['Ganges','Indus','Nile','Danube',...] to pick some."""
    out = []
    for r in data()["rivers"]:
        if names and r["n"] not in names: continue
        if P.sees(_bbox(r["p"])): out.append(P.pts(r["p"]))
    return out


def region(names):
    """Lon/lat rings for modern countries and/or Indian states, e.g. region(['Turkey','Greece']) or region(['Maharashtra']).
    Use as an approximate territory shape, and say in the video that borders are approximate."""
    d = data(); out = []
    for n in ([names] if isinstance(names, str) else names):
        if n in d["countries"]: out += d["countries"][n]
        elif n in d["india_states"]: out += d["india_states"][n]
        else:
            import difflib
            near = difflib.get_close_matches(n, list(d["countries"]) + list(d["india_states"]), 4, .5)
            raise KeyError(f"'{n}' is not in the map data. Close names: {near}. List them all with geo.names() / geo.names('india_states').")
    return out


def names(kind="countries"):
    return sorted(data()[kind]) if kind != "rivers" else sorted({r["n"] for r in data()["rivers"] if r["n"]})


def box_of(rings, pad=0.15):
    """A lon/lat box around some rings, padded: Proj(box_of(region(['India'])))."""
    bb = [_bbox(r) for r in rings]; x0, y0, x1, y1 = min(b[0] for b in bb), min(b[1] for b in bb), max(b[2] for b in bb), max(b[3] for b in bb)
    px, py = (x1 - x0) * pad, (y1 - y0) * pad
    return x0 - px, y0 - py, x1 + px, y1 + py
