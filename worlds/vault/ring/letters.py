"""The big words, as letters off a sign on the Strip: red enamel on sheet metal, a cream edge, and a row of bulbs: python letters.py <picture.png> draws them.
The letters are laid out in strokes.py. A word is one picture; the pieces it breaks into are cut out of it.
"""
import re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2, numpy as np
import cast                                                              # finds the builder
import build as b
from strokes import GAP, SPACE, STEM, STROKES, TALL

WORDS = ('BAM', 'KRUMP', 'DONK', 'FWOOSH', 'RESOLVE IT', 'NOTED', 'NOT NOTED', 'CONCLUDE IT', 'SECOND CHILDHOOD', 'RECONCILED')

SIDE = 1024
DEEP = 3.                                                                # how thick the sheet metal letters are
RED, SIDES, CREAM, TIN, RUST, WARM = (np.array(k) for k in ((.66, .075, .05), (.40, .06, .04), (.90, .80, .58), (.42, .41, .38), (.30, .14, .06), (1., .80, .42)))

def cloudy(seed, size):
    return cv2.resize(np.random.default_rng(seed).random((max(2, SIDE // size),) * 2).astype('f4'), (SIDE, SIDE), interpolation=cv2.INTER_CUBIC)
def soft(picture, size): return cv2.GaussianBlur(picture, (0, 0), size)
def eroded(mask, by): return (cv2.distanceTransform(mask, cv2.DIST_L2, 5) > by).astype(np.uint8)

class Sign:
    """A word laid out and painted. ``scale`` is pixels to a unit; x runs right and z up from the lower left corner of the picture."""
    EDGE = 14                                                            # pixels left free around it

    def __init__(self, word):
        wide = sum(SPACE if k == ' ' else STROKES[k][0] + GAP for k in word) - GAP
        self.word, self.wide = word, wide
        self.scale = min((SIDE - 2 * self.EDGE) / wide, 40.)
        at = 0.
        self.mask = np.zeros((SIDE, SIDE), np.uint8)
        self.letters, self.bulbs = [], []
        for letter in word:
            if letter == ' ':
                at += SPACE
                continue
            width, strokes = STROKES[letter]
            own = np.zeros_like(self.mask)
            strokes = [np.array(s, float) + (at, 0) for s in strokes]
            for s in strokes: cv2.polylines(own, [np.round(self.seen(s) * 16).astype(int)], False, 1, round(STEM * self.scale), cv2.LINE_8, 4)
            low, high = self.seen(np.array([(at, 0), (at + width, TALL)]))
            own[:int(high[1])] = own[int(low[1]):] = 0
            own[:, :max(0, int(low[0]))] = own[:, int(high[0]) + 1:] = 0
            self.mask |= own
            self.letters.append(own)
            self._string(strokes, own)
            at += width + GAP
        self._paint()

    def seen(self, points): return np.c_[points[:, 0] * self.scale + self.EDGE, SIDE - self.EDGE - points[:, 1] * self.scale]

    def _string(self, strokes, own):
        """Bulbs along the strokes, none too near an edge or to another one."""
        deep = cv2.distanceTransform(own, cv2.DIST_L2, 5) / self.scale
        for s in strokes:
            way = np.r_[0, np.cumsum(np.hypot(*np.diff(s, axis=0).T))]
            for t in np.linspace(0, way[-1], max(2, int(way[-1] / .55))):
                p = np.array([np.interp(t, way, s[:, 0]), np.interp(t, way, s[:, 1])])
                x, y = self.seen(p[None])[0].astype(int)
                if 0 <= x < SIDE and 0 <= y < SIDE and deep[y, x] > 1.25 and all(np.hypot(*(p - q)) > 2.05 for q in self.bulbs): self.bulbs.append(p)

    def _paint(self):
        s, mask = self.scale, self.mask
        face = eroded(mask, .72 * s)
        inside = cv2.distanceTransform(mask, cv2.DIST_L2, 5) / s
        rough = .35 * cloudy(3, 40) + .40 * cloudy(4, 13) + .25 * cloudy(6, 5)
        dirt = cloudy(5, 90)
        shine = np.zeros((SIDE, SIDE), 'f4')
        core = np.zeros_like(shine)
        for x, y in self.seen(np.array(self.bulbs)):
            cv2.circle(shine, (round(x), round(y)), round(.55 * s), 1., -1)
            cv2.circle(core, (round(x), round(y)), round(.46 * s), 1., -1, cv2.LINE_AA)
        # the edge stands over the enamel and shades it
        glow = soft(shine, 1.0 * s) * 1.5 + soft(shine, 2.6 * s) * 1.2
        shaded = 1 - .55 * soft((1 - face).astype('f4'), .35 * s) * face
        paint = np.where(face[..., None] > 0, RED, CREAM) * (.72 + .5 * dirt)[..., None] * shaded[..., None]
        # light from above on the edge's rounding
        up = soft(face.astype('f4'), .10 * s)
        paint += (np.roll(up, 2, 0) - np.roll(up, -2, 0))[..., None] * .22
        chipped = np.clip((rough - .69 + .24 * np.exp(-inside * 2.2)) * 11, 0, 1)[..., None] * (mask[..., None] > 0)
        paint = paint * (1 - chipped) + TIN * (.6 + .7 * rough)[..., None] * chipped
        run = chipped[..., 0].copy()
        for k in range(1, 6): run = np.maximum(run, np.roll(run, int(.35 * s * k), 0) * (1 - .17 * k))
        runs = (np.clip(cv2.blur(run, (3, max(3, int(1.6 * s)))) * 1.1 - .25, 0, .55) * (1 - chipped[..., 0]))[..., None]
        paint = paint * (1 - runs) + RUST * runs
        paint = paint * (.50 + .95 * glow[..., None] * WARM) + (glow[..., None] * WARM) * .10
        # the socket
        for x, y in self.seen(np.array(self.bulbs)):
            cv2.circle(paint, (round(x), round(y)), round(.62 * s), (.10, .05, .03), max(1, round(.12 * s)), cv2.LINE_AA)
        paint = paint * (1 - core[..., None]) + np.array((1., .93, .74)) * core[..., None]
        paint[-10:, -10:] = 1                                            # for whatever takes its colour from the mesh alone
        self.picture = np.clip(paint, 0, 1)

    def broken(self):
        """The pieces it breaks into: rough cells around a few points in every letter. A piece never has a hole."""
        warp = np.stack([soft(cloudy(11, 24), 2) - .5, soft(cloudy(12, 24), 2) - .5], -1) * 1.9 * self.scale
        grid = np.stack(np.meshgrid(np.arange(SIDE), np.arange(SIDE)), -1).astype('f4') + warp
        out = []
        for k, own in enumerate(self.letters):
            chance = np.random.default_rng(100 + k)
            spots = np.argwhere(eroded(own, .9 * self.scale))[:, ::-1]
            for _ in range(200):
                seeds = [spots[chance.integers(len(spots))]]
                while len(seeds) < 7:
                    far = np.min([np.hypot(*(spots - q).T) for q in seeds], 0)
                    seeds.append(spots[chance.choice(np.argsort(far)[-len(far) // 6:])])
                near = np.argmin([((grid - q) ** 2).sum(-1) for q in seeds], 0)
                cut = []
                whole = True
                for cell in range(len(seeds)):
                    outlines, inner = cv2.findContours(((near == cell) & (own > 0)).astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
                    if any(h[3] >= 0 and cv2.contourArea(o) > 4 for o, h in zip(outlines, inner[0] if inner is not None else ())):
                        whole = False
                        break
                    cut += [cv2.approxPolyDP(o, .9, True)[:, 0].astype(float) for o, h in zip(outlines, inner[0] if inner is not None else ()) if h[3] < 0 and cv2.contourArea(o) > .25 * self.scale ** 2]
                if whole: break
            else: raise ValueError(f'{self.word}: letter {k} will not break without a hole')
            out += cut
        return out

def filled(p):
    """Triangles of a cornered outline that runs anticlockwise as seen from the front, one ear after the other."""
    left, out = list(range(len(p))), []
    area = lambda a, c, d: (c[0] - a[0]) * (d[1] - a[1]) - (c[1] - a[1]) * (d[0] - a[0])
    while len(left) > 3:
        best = None
        for k in range(len(left)):
            i, j, m = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, c, d = p[i], p[j], p[m]
            size = area(a, c, d)
            if size <= 1e-9: continue
            q = p[[n for n in left if n not in (i, j, m)]]
            if len(q) and ((area(a, c, q.T) >= -1e-9) & (area(c, d, q.T) >= -1e-9) & (area(d, a, q.T) >= -1e-9)).any(): continue
            sharp = size / (np.hypot(*(d - a)) ** 2 + 1e-9)
            if best is None or sharp > best[0]: best = sharp, k, (i, j, m)
        if best is None: break                                           # what is left has no area
        out.append(best[2])
        left.pop(best[1])
    return out + ([tuple(left)] if len(left) == 3 else [])

def pieces(sign):
    """One mesh for each piece, the word's middle at 0, standing on 0, and read from -y."""
    skin = b.nif.Skin(b.art(f'Word{sign.word}'.replace(' ', '_')), b.art('flat_n'))
    middle = sign.wide / 2
    plain = np.array([(SIDE - 5) / SIDE] * 2)
    out = []
    for outline in sign.broken():
        seen = outline[::-1] if cv2.contourArea(outline.astype('f4'), True) > 0 else outline                          # anticlockwise in the room, where up is up
        p = np.c_[(seen[:, 0] - sign.EDGE) / sign.scale - middle, (SIDE - sign.EDGE - seen[:, 1]) / sign.scale]
        if (p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum() < 0: p, seen = p[::-1], seen[::-1]
        n = len(p)
        front, back = -DEEP / 2, DEEP / 2
        fan = filled(p)
        v, uv, c, t = [], [], [], []
        def add(points, at, colours, faces):
            start = sum(map(len, v))
            v.append(points)
            uv.append(at)
            c.append(colours)
            t.extend([[start + k for k in f] for f in faces])
        add(np.c_[p[:, 0], np.full(n, front), p[:, 1]], (seen + .5) / SIDE, np.ones((n, 3)), fan)
        add(np.c_[p[:, 0], np.full(n, back), p[:, 1]], np.tile(plain, (n, 1)), np.tile(TIN * .6, (n, 1)), [(i, m, j) for i, j, m in fan])
        for k in range(n):
            a, d = p[k], p[(k + 1) % n]
            out_ = np.array((d[1] - a[1], a[0] - d[0]))
            out_ /= np.hypot(*out_) + 1e-9
            light = .70 + .30 * out_[1] - .10 * out_[0]
            add(np.array([(a[0], front, a[1]), (a[0], back, a[1]), (d[0], back, d[1]), (d[0], front, d[1])]), np.tile(plain, (4, 1)), np.array([SIDES * light, SIDES * light * .7, SIDES * light * .7, SIDES * light]), [(0, 1, 2), (0, 2, 3)])
        for q in sign.bulbs:
            x, y = sign.seen(q[None])[0]
            if cv2.pointPolygonTest(outline.astype('f4'), (float(x), float(y)), False) < 0: continue
            a = np.arange(10) * np.pi / 5
            ring = lambda r, out_: np.c_[q[0] - middle + r * np.cos(a), np.full(10, front - out_), q[1] + r * np.sin(a)]
            add(np.r_[ring(.46, 0), ring(.36, .38), [(q[0] - middle, front - .55, q[1])]], np.tile(plain, (21, 1)), np.r_[np.tile((1, .74, .34), (10, 1)), np.tile((1, .92, .66), (10, 1)), [(1, 1, .92)]], [f for k in range(10) for f in ((k, (k + 1) % 10, 10 + (k + 1) % 10), (k, 10 + (k + 1) % 10, 10 + k), (10 + k, 10 + (k + 1) % 10, 20))])
        v = np.concatenate(v)
        out.append(b.nif.Mesh(skin, v, np.tile((0., -1, 0), (len(v), 1)), np.concatenate(uv), np.c_[np.concatenate(c).clip(0, 1), np.ones(len(v))], np.array(t)))
    return out

def file(word): return 'Word' + word.replace(' ', '_')

def missing():
    """Words that a blow would throw into the room and that nobody has built."""
    return {word for source in ('fight.hpp', 'fighters.hpp') for word in re.findall(r'"([A-Z]{3,})"', Path(__file__).with_name(source).read_text(encoding='utf8'))} - set(WORDS)

def written(meshes, pictures, older):
    if missing(): raise SystemExit(f'No letters for {missing()}: add them to WORDS in letters.py')
    new = [(word, meshes, pictures) for word in WORDS if older(meshes / f'{file(word)}.nif', Path(__file__)) or not (pictures / f'{file(word)}.dds').exists()]
    if new:
        with ProcessPoolExecutor(4) as hands: list(hands.map(_write, new))

def _write(what):
    word, meshes, pictures = what
    b.FOLDER = 'FCRing'
    sign = Sign(word)
    (pictures / f'{file(word)}.dds').write_bytes(b.dds(np.dstack([sign.picture * 255, np.full((SIDE, SIDE), 255.)])))
    (meshes / f'{file(word)}.nif').write_bytes(b.model('FCRing' + file(word), [b.Piece([piece], bright=True) for piece in pieces(sign)]))

def drawn(path):
    rows = []
    for word in WORDS:
        sign = Sign(word)
        rgb = sign.picture * sign.mask[..., None] + .16 * (1 - sign.mask[..., None])
        shown = (rgb[..., ::-1] * 255).astype(np.uint8).copy()
        cut = sign.broken()
        if word in ('KRUMP',): cv2.polylines(shown, [o.astype(int) for o in cut], True, (255, 255, 0), 1)
        high = int(TALL * sign.scale + 2 * sign.EDGE)
        rows.append(cv2.resize(shown[-high:], (900, int(high * 900 / SIDE)), interpolation=cv2.INTER_AREA))
        print(word, len(cut), 'pieces', len(sign.bulbs), 'bulbs')
    half = len(rows) // 2
    join = lambda some: np.vstack([np.pad(r, ((0, 12), (0, 12), (0, 0))) for r in some])
    a, c = join(rows[:half]), join(rows[half:])
    tall = max(len(a), len(c))
    cv2.imwrite(path, np.hstack([np.pad(k, ((0, tall - len(k)), (0, 0), (0, 0))) for k in (a, c)]))

if __name__ == '__main__': drawn(sys.argv[1])
