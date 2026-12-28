"""What is written on the map, and its roads: letters on dark steel plates, coloured bands with a dark edge. Metres, in the table's own place."""
import math, numpy as np
from boss_kit import box, lathe, move, turn, put
from shapes import letters, rod, swept, merge
from land import lay
KT, UP, MIDX, MIDY = .5, .4375, -.10, -.05
EYE = np.array((0., -3.05, 1.80))                                             # between the rail and the step
FONT = 'framd.ttf'
DARK, RED, STEEL, POST = (.21, .235, .22), (.42, .065, .04), (.62, .60, .55), (.22, .20, .18)
CREAM, SKY = (1., .93, .76), (.72, .92, 1.)
# lines, middle of the plate (x, y), height of its capitals, paint, letters
LABELS = [(('THE LONG HAUL',), (-.52, -.80), .088, RED, CREAM), (('VAULT 13',), (-2.70, -.48), .070, DARK, CREAM), (('ARROYO',), (-2.42, 1.22), .076, DARK, CREAM), (('THE MOJAVE',), (-2.20, .16), .070, DARK, CREAM),
    (('BROTHERHOOD', 'OF THE MIDWEST'), (-.30, .55), .062, DARK, CREAM), (('BUNKER',), (.52, .92), .054, DARK, CREAM), (('KENNEL',), (.06, -.06), .054, DARK, CREAM), (('MOUNTAINS',), (1.42, .50), .054, DARK, CREAM), (('BAYOU',), (.50, -1.06), .058, DARK, CREAM),
    (('MEXICO',), (-1.78, -1.42), .062, DARK, CREAM), (('CAPITAL', 'WASTELAND'), (2.40, .42), .064, DARK, CREAM), (('EAST COAST',), (2.46, -.56), .064, DARK, CREAM), (('FLORIDA',), (2.44, -1.34), .064, DARK, CREAM)]
RAISED = {'ARROYO': .20}                               # on taller posts, clear of the name before them
def heights(land):
    """How high the land stands in the round of a point: land is a list of its points in metres."""
    cell = {}
    for p in land: k = (int(p[0] // .04), int(p[1] // .04)); cell[k] = max(cell.get(k, 0.), p[2])
    def at(x, y, r=0):
        i, j = int(x // .04), int(y // .04); return max(cell.get((i + a, j + b), .42) for a in range(-r, r + 1) for b in range(-r, r + 1))
    return at
class Pile:
    def __init__(self): self.rows, self.t, self.n = [], [], 0
    def add(self, vf, m, colour, tile=.5):
        """Flat-shaded faces; the paint's picture lies straight on each plate."""
        v, f = vf; v = np.asarray(v, float); w = put(m, v)
        for q in f:
            p, l = w[list(q)], v[list(q)]; n = np.zeros(3)
            for k in range(1, len(q) - 1): n += np.cross(p[k] - p[0], p[k + 1] - p[0])
            L = np.linalg.norm(n)
            if L < 1e-12: continue
            self.rows.append(np.c_[p * 70, np.tile(n / L, (len(q), 1)), l[:, 0] / tile + m[0, 3], (l[:, 2] + l[:, 1]) / tile + m[1, 3], np.tile(colour, (len(q), 1))]); self.t += [(self.n, self.n + k, self.n + k + 1) for k in range(1, len(q) - 1)]; self.n += len(q)
    def out(self): return np.vstack(self.rows).astype('f4'), np.array(self.t)
def labels(land):
    high = heights(land); plate, text = Pile(), Pile()
    for lines, (x, y), cap, paint, ink in LABELS:
        made = [letters(line, FONT, cap, .007, spacing=1.06) for line in lines]; wide = max(np.ptp(v[:, 0]) for v, _ in made); step = cap * 1.36; w, h = wide + cap * .95, cap + step * (len(lines) - 1) + cap * .72
        yaw = .55 * math.atan2(-x, y - EYE[1]); c, s = math.cos(yaw), math.sin(yaw); foot = max(high(x + c * u, y + s * u, 1) for u in np.linspace(-w / 2, w / 2, 9)) + RAISED.get(lines[0], 0.); lean = math.atan2(EYE[2] - foot, math.hypot(x, y - EYE[1])) + math.radians(6)
        m = move(x, y, foot + .022) @ turn('Z', math.degrees(yaw)) @ turn('X', -math.degrees(lean)); plate.add(box(w, .010, h, .003), m @ move(0, .005, h / 2), paint)
        e = .009
        for a, b, dx, dz in ((w, e, 0, e / 2), (w, e, 0, h - e / 2), (e, h, -w / 2 + e / 2, h / 2), (e, h, w / 2 - e / 2, h / 2)): plate.add(box(a, .008, b, .002), m @ move(dx, -.003, dz), STEEL)
        for sx in (-1, 1):
            for z in (e * 2.2, h - e * 2.2): plate.add(lathe([(.0055, 0), (.004, .003), (0, .004)], 7, 0, 1), m @ move(sx * (w / 2 - e * 2.2), 0, z) @ turn('X', 90), STEEL)
            top = put(m, np.array([[sx * w * .34, .012, h * .55]]))[0]; g = high(top[0], top[1]) - .03; plate.add(rod((top[0], top[1], g), tuple(top), .006, 6), np.eye(4), POST)
        for i, (v, f) in enumerate(made): text.add((v, f), m @ move(0, -.0005, cap * .36 + step * (len(lines) - 1 - i)), ink)
    return plate.out(), text.out()
ROADS = {'Run1': ((1., .36, .05), .0128, [[(-114.05, 35.19), (-106.65, 35.08), (-101.83, 35.2), (-95.99, 36.15), (-90.2, 38.4)], [(-90.2, 38.4), (-86, 38.1), (-81.63, 38.35)]]),
    'Run2': ((.12, .75, 1.), .0128, [[(-114.05, 35.19), (-113.2, 37.6), (-111.9, 40.8), (-111.5, 44.2), (-108.5, 45.8), (-102.5, 46.8), (-96.8, 46.7), (-93.3, 45.0), (-91.2, 42.6), (-90.2, 38.4)], [(-90.2, 38.4), (-88.0, 41.2), (-84.3, 41.0), (-80.2, 40.4), (-77.3, 38.85)]]),
    'Run3': ((.45, 1., .25), .0128, [[(-114.05, 35.19), (-112.0, 33.4), (-106.4, 32.1), (-102.3, 31.0), (-98.5, 29.5), (-95.4, 30.0), (-90.6, 30.3), (-90.05, 35.15), (-90.2, 38.4)], [(-112.0, 33.4), (-111.0, 31.5)], [(-98.5, 29.5), (-99.3, 27.6)], [(-90.2, 38.4), (-86.8, 36.2), (-84.0, 36.0), (-81.63, 38.35)]]),
    'Steady': ((1., .36, .05), .0105, [[(-122.3, 37.7), (-119.8, 36.6), (-118.2, 34.6), (-115.6, 35.8), (-114.05, 35.19)], [(-81.63, 38.35), (-79.2, 38.5), (-77.3, 38.85)], [(-122.3, 37.7), (-121.6, 40.5), (-121.4, 43)]])}
def line(places, dense=26):
    """The same smooth way as on the old map, now in metres."""
    q = np.stack(lay(*np.array(places).T), 1); rows = []
    for i in range(len(q) - 1):
        p = [q[max(0, i - 1)], q[i], q[i + 1], q[min(len(q) - 1, i + 2)]]
        for t in np.linspace(0, 1, dense, endpoint=i == len(q) - 2): rows.append(.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3))
    return np.array(rows) * KT + (MIDX, MIDY)
def roads(land):
    """For each run: dark edge, coloured band, and the ways the trucks take on top of it."""
    high = heights(land); out = {}
    for name, (colour, half, ways) in ROADS.items():
        edge, core, tops = Pile(), Pile(), []
        for way in ways:
            p = line(way); d = np.gradient(p, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; s = np.c_[-d[:, 1], d[:, 0]]; wide = half + .0095
            z = np.array([max(high(*(a + b * k)) for k in (-wide, -wide / 2, 0, wide / 2, wide)) for a, b in zip(p, s)]); z = np.convolve(np.pad(z, 2, 'edge'), (.1, .2, .4, .2, .1), 'valid'); z = np.maximum(z, np.array([high(*a) for a in p])) + .002; tops.append(np.c_[p, z + .008])
            section = lambda rows: [[(*(a + b * u), h + k) for u, k in rows] for a, b, h in zip(p, s, z)]
            edge.add(swept(section([(-wide, -.05), (-wide, .003), (-half - .001, .0055), (half + .001, .0055), (wide, .003), (wide, -.05)])), np.eye(4), (.10, .095, .09)); core.add(swept(section([(-half, .0), (-half * .85, .0078), (half * .85, .0078), (half, .0)])), np.eye(4), colour)
        out[name] = (edge.out(), core.out(), tops)
    return out
