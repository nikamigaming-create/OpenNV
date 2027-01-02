"""Teeth, claws, beaks and eyes: hard things that are made apart from the skin and share one small picture.

The picture has a strip for every kind of thing. Along a strip it goes from root to tip, or from the middle of an eye to its rim.
"""
import numpy as np

SIZE, STRIPS = 256, 8


class Pieces:
    """Collects the hard things. Each point knows one bone that it follows."""
    def __init__(self):
        self.points, self.uv, self.faces, self.bones, self.many = [], [], [], [], 0

    def add(self, points, uv, faces, bone):
        self.points.append(np.asarray(points, 'f4'))
        self.uv.append(np.asarray(uv, 'f4'))
        self.faces.append(np.asarray(faces, 'i4') + self.many)
        self.bones += [bone] * len(points)
        self.many += len(points)

    def spike(self, line, radii, strip, bone, sides=8, flat=1., aside=None):
        """A tooth, a claw or a horn along a line, pointed at its end. ``flat``: its thickness as a share of its width."""
        line = np.asarray(line, float)
        way = np.gradient(line, axis=0)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        first = np.asarray((1., 0, 0) if aside is None else aside)
        first = first - way * (way @ first)[:, None]
        first /= np.linalg.norm(first, axis=1, keepdims=True)
        second = np.cross(way, first)
        turn = np.linspace(0, 2 * np.pi, sides + 1)
        ring = np.cos(turn)[None, :, None] * first[:, None] + flat * np.sin(turn)[None, :, None] * second[:, None]
        points = line[:, None] + np.asarray(radii)[:, None, None] * ring
        along = np.linspace(.03, .97, len(line))
        uv = np.stack(np.broadcast_arrays((strip + .15 + .7 * turn[None] / (2 * np.pi)) / STRIPS, along[:, None]), -1)
        self.add(points.reshape(-1, 3), uv.reshape(-1, 2), lattice(len(line), sides + 1), bone)

    def eye(self, middle, out, size, strip, bone, sides=18, rows=8):
        """Half a ball that looks along ``out``. Its pupil stands upright."""
        out = np.asarray(out, float) / np.linalg.norm(out)
        ahead = np.cross(out, (0, 0, 1.))
        ahead /= np.linalg.norm(ahead)
        above = np.cross(ahead, out)
        turn, open_ = np.meshgrid(np.linspace(0, 2 * np.pi, sides + 1), np.linspace(0, 1.75, rows))
        x, y = np.sin(open_) * np.cos(turn), np.sin(open_) * np.sin(turn)
        points = np.asarray(middle) + size * (np.cos(open_)[..., None] * out + x[..., None] * ahead + y[..., None] * above)
        # An eye is drawn flat, as it is seen from the front, in a square at the start of its strip.
        flat = open_ / 1.75
        uv = np.stack([(strip + .5 + .46 * flat * np.cos(turn)) / STRIPS, (.5 + .46 * flat * np.sin(turn)) / STRIPS], -1)
        self.add(points.reshape(-1, 3), uv.reshape(-1, 2), lattice(rows, sides + 1)[:, ::-1], bone)

    def save(self, path):
        points, faces = np.concatenate(self.points), np.concatenate(self.faces)
        np.savez(path, points=points, uv=np.concatenate(self.uv), faces=faces, bones=np.array(self.bones))
        return len(faces)


def lattice(rows, columns):
    first = (np.arange(rows - 1)[:, None] * columns + np.arange(columns - 1)).ravel()
    return np.r_[np.c_[first, first + 1, first + columns], np.c_[first + 1, first + columns + 1, first + columns]]


def picture(strips):
    """strips: {number: function (across 0..1, along 0..1) -> (colour, gloss)}."""
    along, across = (np.indices((SIZE * 2, SIZE * 2)) + .5) / (SIZE * 2)
    colour, gloss = np.zeros((SIZE * 2, SIZE * 2, 3), 'f4'), np.full((SIZE * 2, SIZE * 2), .5, 'f4')
    for number, draw in strips.items():
        on = (across * STRIPS).astype(int) == number
        colour[on], gloss[on] = draw(across[on] * STRIPS - number, along[on])
    return np.uint8(np.clip(colour, 0, 1) * 255), np.uint8(np.clip(gloss, 0, 1) * 255)


def bone_strip(root, tip, stain, seed=3):
    """Ivory or horn: stained at its root, clean at its tip, with fine lines along it."""
    lines = np.random.default_rng(seed).random(64)

    def draw(across, along):
        t = along[:, None]
        streak = np.interp(across * 63, np.arange(64), lines)[:, None]
        tone = np.float32(root) * (1 - t) + np.float32(tip) * t
        dirt = np.clip(1 - t * 3.2, 0, 1) * (.5 + .5 * streak)
        return tone * (1 - dirt * .7) + np.float32(stain) * dirt * .7 - .05 * (streak - .5), .55 + .3 * along
    return draw


def eye_strip(iris, rim, white, slit):
    """An eye from the front. ``slit``: width of the pupil against its height."""
    def draw(across, along):
        x, y = (across - .5) / .46, (along * STRIPS - .5) / .46
        far = np.hypot(x, y)[:, None]
        spokes = .5 + .5 * np.sin(np.arctan2(y, x) * 34 + np.sin(np.arctan2(y, x) * 11) * 2)[:, None]
        t = np.clip((far - .12) / .34, 0, 1)
        tone = np.float32(iris) * (1 - t) * (.75 + .35 * spokes) + np.float32(rim) * t
        tone = np.where(far > .50, np.float32(white), np.where(far > .46, .02, tone))
        pupil = np.hypot(x / slit, y)[:, None] < .30
        return np.where(pupil, .008, tone), np.full(len(across), .98)
    return draw
