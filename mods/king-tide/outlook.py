"""Pictures of a land as the game would show it, made without the game: real pictures on every wall, fog, night, and water that mirrors.

Round the eye stand the things themselves, two squares to each side. Past them stands only what lies in the far tiles, as in the game. So
a house that is missing far away, or looks different there, is missing here too.

python outlook.py <mod folder> <world> <picture> <width> [day] <x,y,z:x,y,z:degrees>...    eye, what it looks at, how wide it sees. Units.
"""
import io
import math
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).parent), str(REPO / 'worlds/inspector'), str(REPO / 'worlds')]
import nif_shapes
import scene as scenes
from rays import GLASS, LEAF, WATER, Rays

GAMES = [Path('D:/TTW/Installed')]
CELL, LOADED, BIGGEST = 4096, 2, 512            # a square, how many of them stand round the traveller's own, pixels kept of a picture
NEVER_AWAY = 0x10000                            # the mark of things that the game draws from any distance
SEE_THROUGH = .35                               # how solid a place of a picture with holes must be
NIGHT = dict(sky=(50, 73, 92), high=(9, 17, 33), fog=(50, 73, 92), sun=(146, 176, 222), shade=(70, 92, 124), clear=600., thick=92000., rise=.62, tone=np.array((1.23, 1.25, 1.3)))
DAY = dict(sky=(186, 198, 206), high=(92, 132, 176), fog=(178, 190, 196), sun=(255, 236, 205), shade=(120, 128, 142), clear=1500., thick=92000., rise=.7)
SUN = np.array((.52, -.42, .74)) / np.linalg.norm((.52, -.42, .74))


class Pictures:
    """The pictures of all walls, each read once and kept small."""

    def __init__(self, files):
        self.files, self.numbers, self.kept = files, {}, []

    def number(self, name):
        name = nif_shapes.norm(name)
        if name not in self.numbers:
            self.numbers[name] = len(self.kept)
            self.kept.append(self._read(name))
        return self.numbers[name]

    def _read(self, name):
        raw = self.files.read(name) if name else None
        if raw is None: return np.full((4, 4, 4), 200, 'u1')
        try: picture = Image.open(io.BytesIO(raw)).convert('RGBA')
        except Exception: return np.full((4, 4, 4), 160, 'u1')
        picture.thumbnail((BIGGEST, BIGGEST), Image.Resampling.BOX)
        return np.asarray(picture)

    def at(self, number, uv):
        picture = self.kept[number]
        high, wide = picture.shape[:2]
        uv = np.nan_to_num(uv)
        x, y = np.floor(uv[:, 0] % 1 * wide).astype(int) % wide, np.floor(uv[:, 1] % 1 * high).astype(int) % high
        return picture[y, x].astype(float) / 255


class Models:
    """The visible shapes of models: corners, places on the picture, shade, the picture, and what kind of skin it is."""

    def __init__(self, files, pictures, folder):
        self.files, self.pictures, self.folder, self.kept = files, pictures, folder, {}
        folder.mkdir(parents=True, exist_ok=True)

    def get(self, path):
        if path not in self.kept: self.kept[path] = self._read(path)
        return self.kept[path]

    def _read(self, path):
        raw = self.files.read(path)
        if raw is None: return None
        import hashlib
        kept = self.folder / f'{hashlib.sha1(raw).hexdigest()}.pickle'
        if not kept.exists():
            try: shapes = nif_shapes.read_stream(io.BytesIO(raw))
            except Exception as trouble: print('cannot read', path, trouble); return None
            kept.write_bytes(pickle.dumps([(s['v'], s['t'], s['uv'], s['col'], s['mat']) for s in shapes if not s['hidden']]))
        corners, uvs, shades, skins, kinds, glows = [], [], [], [], [], []
        for v, t, uv, colour, mat in pickle.loads(kept.read_bytes()):
            if not len(t): continue
            uv = np.zeros((len(v), 2)) if uv is None else uv
            colour = np.ones((len(v), 4)) if colour is None else colour
            corners.append(v[t]), uvs.append(uv[t]), shades.append(colour[t])
            skins.append(np.full(len(t), self.pictures.number(mat['tex'][0] if mat['tex'] else '')))
            # A skin that lets its background through is a holed one here as well: nearly solid places hide, the others do not.
            kinds.append(np.full(len(t), (LEAF if mat['cutoff'] is not None or mat['blend'] else 0) | (1 if mat['double'] or mat['blend'] else 0), 'u1'))
            glow = max(mat['emissive']) if mat['unlit'] or max(mat['emissive']) > .3 else 0.
            glows.append(np.full(len(t), 1. if mat['unlit'] else glow))
        if not corners: return None
        return tuple(map(np.concatenate, (corners, uvs, shades, skins, kinds, glows)))


class Outlook:
    def __init__(self, mod, place, folder, light=NIGHT, extra=()):
        self.light, folder = light, Path(folder)
        book = scenes.Book(next(Path(mod).glob('*.esp')), (), games=GAMES)
        self.pictures = Pictures(book.files)
        self.models = Models(book.files, self.pictures, folder / 'shapes')
        (_, said), rows = book.rows(place)
        self.things = [scenes._thing(book, *row[:4]) for row in rows if row[0] == 'REFR']
        self.whole = {row[1] for row in rows if row[0] == 'REFR' and row[2] & NEVER_AWAY}
        scenes._named(book, self.things)
        self.lamps = lamps(next(Path(mod).glob('*.esp')).read_bytes(), {row[1] for row in rows}) if light is NIGHT else []
        self.things = [thing for thing in self.things if thing.model and not thing.off]
        self.water = struct.unpack('<2f', said[b'DNAM'])[1]
        self.ground, _ = scenes._land(book, said, rows)
        self.ground = np.concatenate(self.ground)
        self.soil = self.pictures.number('textures\\landscape\\dirtwasteland01.dds')
        self.tiles = list((Path(mod) / f'meshes/landscape/lod/{place}/blocks').glob('*.Level4.*.nif')) if place else []
        self.folder, self.square, self.rays = folder, None, None

    def stand(self, eye):
        """Loads what the game has loaded when somebody stands there."""
        square = tuple(int(v // CELL) for v in eye[:2])
        if square == self.square: return
        self.square, parts = square, []
        for thing in self.things:
            if max(abs(int(thing.place[axis] // CELL) - square[axis]) for axis in (0, 1)) > LOADED and thing.number not in self.whole: continue
            model = self.models.get('meshes\\' + thing.model)
            if model is None: continue
            corners = (model[0].reshape(-1, 3) @ scenes.matrix(thing.turn, thing.size) + thing.place).reshape(-1, 3, 3)
            parts.append((corners, *model[1:]))
        here = np.abs(np.floor(self.ground.mean(1)[:, :2] / CELL) - square).max(1) <= LOADED
        ground = self.ground[here]
        parts.append((ground, ground[..., :2] / 512, np.ones((len(ground), 3, 4)), np.full(len(ground), self.soil), np.zeros(len(ground), 'u1'), np.zeros(len(ground))))
        self.near = sum(len(part[0]) for part in parts)
        for tile in self.tiles: parts += self._far(tile, square)
        self.far = sum(len(part[0]) for part in parts) - self.near
        corners, self.uv, self.shade, self.skin, kinds, self.glow = map(np.concatenate, zip(*parts))
        self.rays = Rays(self.folder, corners, np.zeros(len(corners), 'i4'), kinds)

    def _far(self, tile, square):
        """What a far tile still draws: its squares that are not loaded."""
        raw = tile.read_bytes()
        west, south = (int(part[1:]) for part in tile.stem.split('.')[-2:])
        found = self.models.get(str(tile.relative_to(tile.parents[5])).replace('/', '\\'))
        corners, uv, shade, skin, kinds, glow = found
        at = raw.index(struct.pack('<I', 16) + b'\0' + struct.pack('<I', 0)) + 4
        keep, first = np.zeros(len(corners), bool), 0
        for n in range(16):
            _, start, many = struct.unpack_from('<BII', raw, at + 9 * n)
            if max(abs(west + n // 4 - square[0]), abs(south + n % 4 - square[1])) > LOADED: keep[start // 3:start // 3 + many] = True
        return [(corners[keep], uv[keep], shade[keep], skin[keep], kinds[keep], glow[keep])]

    def air(self, way):
        up = np.clip(way[:, 2:], 0, 1) ** .6
        return np.array(self.light['sky']) * (1 - up) + np.array(self.light['high']) * up

    def see(self, start, way, mirrored=False):
        """The colour that comes back along each ray."""
        light, count = self.light, len(way)
        colour, alive, begin = self.air(way), np.arange(count), np.broadcast_to(start, way.shape).astype(float).copy()
        gone = np.zeros(count)
        level = np.where(way[:, 2] < -1e-6, (self.water - begin[:, 2]) / np.minimum(way[:, 2], -1e-6), np.inf)
        level = np.where(level > 0, level, np.inf)
        for _ in range(14):
            if not len(alive): break
            far, number, _ = self.rays.cast(begin[alive], way[alive], 400000, drawn=True)
            hit = number >= 0
            reach = gone[alive] + far
            under = level[alive] < np.where(hit, reach, np.inf)
            if not mirrored and under.any():
                wet = alive[under]
                colour[wet] = self.sea(np.broadcast_to(start, way.shape)[wet] + way[wet] * level[wet][:, None], way[wet], level[wet])
            rest = hit & ~under
            rays, number, reach = alive[rest], number[rest], reach[rest]
            spot = np.broadcast_to(start, way.shape)[rays] + way[rays] * reach[:, None]
            seen, solid = self.surface(number, spot, reach)
            fog = np.clip((reach - light['clear']) / (light['thick'] - light['clear']), 0, 1) ** light['rise']
            shown = rays[solid]
            colour[shown] = (seen * (1 - fog[:, None]) + np.array(light['fog']) * fog[:, None])[solid]
            alive = rays[~solid]
            begin[alive] = spot[~solid] + way[alive] * .6
            gone[alive] = reach[~solid] + .6
        return colour

    def surface(self, number, spot, reach):
        """What the picture, the shade and the light make of the places where rays have ended."""
        corners = self.rays.corners[number].astype(float)
        a, b, c = corners[:, 0], corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]
        d = spot - a
        bb, bc, cc, db, dc = (b * b).sum(1), (b * c).sum(1), (c * c).sum(1), (d * b).sum(1), (d * c).sum(1)
        whole = np.maximum(bb * cc - bc * bc, 1e-9)
        v, w = (cc * db - bc * dc) / whole, (bb * dc - bc * db) / whole
        parts = np.stack([1 - v - w, v, w], 1)
        uv, shade = (self.uv[number] * parts[..., None]).sum(1), (self.shade[number] * parts[..., None]).sum(1)
        picture = np.ones((len(number), 4))
        for skin in np.unique(self.skin[number]):
            mine = self.skin[number] == skin
            picture[mine] = self.pictures.at(skin, uv[mine])
        normal = np.cross(b, c)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        lit = np.array(self.light['shade']) / 255 + np.array(self.light['sun']) / 255 * np.clip(normal @ SUN, 0, 1)[:, None]
        for place, shine, reach in self.lamps:
            ray = place - spot
            off = np.linalg.norm(ray, axis=1)
            close = off < reach
            if close.any(): lit[close] += shine * (np.clip(1 - off[close] / reach, 0, 1) ** 1.5 * (.35 + .65 * np.abs((ray[close] * normal[close]).sum(1)) / np.maximum(off[close], 1)))[:, None]
        glow = self.glow[number][:, None]
        colour = 255 * picture[:, :3] * np.clip(shade[:, :3], 0, 1) * np.where(glow > 0, np.maximum(lit, 1.1 * glow), lit)
        solid = (self.rays.kinds[number] & LEAF == 0) | (picture[:, 3] * np.clip(shade[:, 3], 0, 1) > SEE_THROUGH)
        return colour, solid

    def sea(self, spot, way, reach):
        """Water: what it mirrors, and what one sees through it where it is shallow."""
        x, y = spot[:, 0], spot[:, 1]
        calm = np.exp(-reach / 9000)[:, None]
        wave = lambda a, b, long, turn: np.sin((x * a + y * b) / long + turn + 1.7 * np.sin((x * b - y * a) / (long * 2.3)))
        slope = np.stack([wave(.8, .6, 31, 0) + .7 * wave(-.5, .86, 17, 2) + 1.2 * wave(.3, -.95, 83, 4), wave(-.6, .8, 27, 1) + .7 * wave(.86, .5, 19, 3) + 1.2 * wave(.95, .3, 71, 5)], 1) * .022 * calm
        normal = np.c_[-slope, np.ones(len(x))]
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        facing = np.clip(-(way * normal).sum(1), 0.02, 1)
        back = way + 2 * facing[:, None] * normal
        back[:, 2] = np.maximum(back[:, 2], .004)
        mirrored = self.see(spot + (0, 0, .5), back / np.linalg.norm(back, axis=1, keepdims=True), True)
        light = np.array(self.light['shade']) / 255
        body = np.array(WET['day' if self.light is DAY else 'night'], float)
        far, number, _ = self.rays.cast(spot, way, MURK, drawn=True)
        below = body.copy() * np.ones((len(x), 3))
        hit = number >= 0
        if hit.any():
            seen, solid = self.surface(number[hit], spot[hit] + way[hit] * far[hit][:, None], far[hit])
            clear = (np.exp(-far[hit] / (MURK * .36)) * solid)[:, None]
            below[hit] = seen * (.55, .85, .82) * clear + body * (1 - clear)
        share = (.03 + .97 * (1 - facing) ** 5)[:, None] * .92
        colour = mirrored * share + below * (1 - share)
        fog = (np.clip((reach - self.light['clear']) / (self.light['thick'] - self.light['clear']), 0, 1) ** self.light['rise'])[:, None]
        return colour * (1 - fog) + np.array(self.light['fog']) * fog

    def picture(self, eye, at, across=75., wide=960, high=540, twice=2):
        eye, at = np.asarray(eye, float), np.asarray(at, float)
        self.stand(eye)
        ahead = (at - eye) / np.linalg.norm(at - eye)
        right = np.cross(ahead, (0, 0, 1) if abs(ahead[2]) < .999 else (0, 1, 0))
        right /= np.linalg.norm(right)
        up, half = np.cross(right, ahead), math.tan(math.radians(across / 2))
        w, h = wide * twice, high * twice
        x, y = np.meshgrid((np.arange(w) + .5) / w * 2 - 1, (1 - (np.arange(h) + .5) / h * 2) * h / w)
        way = (ahead + half * (x[..., None] * right + y[..., None] * up)).reshape(-1, 3)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        rows = np.concatenate([self.see(eye, part) for part in np.array_split(way, max(1, len(way) // 400000))])
        rows = rows * self.light.get('tone', 1.)
        whole = np.clip(rows, 0, 255).reshape(h, w, 3).astype('u1')
        return Image.fromarray(whole).resize((wide, high), Image.Resampling.BOX)


def lamps(raw, here):
    """Every lamp of the plugin itself that is placed among ``here``: (place, colour, how far it reaches)."""
    import check
    kinds, found = {}, []
    for kind, form, kept in check.read(raw):
        if kind == 'LIGH': kinds[form] = np.array(tuple(kept['DATA'][8:11])) / 255 * struct.unpack('<f', kept['FNAM'])[0], struct.unpack_from('<I', kept['DATA'], 4)[0]
        elif kind == 'REFR' and form in here: found.append((struct.unpack('<I', kept['NAME'])[0], np.array(struct.unpack_from('<3f', kept['DATA']))))
    return [(at, *kinds[base]) for base, at in found if base in kinds]


WET, MURK = {'night': (12, 30, 36), 'day': (34, 66, 66)}, 700.      # the colour of deep water, and the units behind which nothing is seen in it


def main():
    mod, place, out, width, *views = sys.argv[1:]
    light = DAY if views[0] == 'day' else NIGHT
    look = Outlook(mod, place, Path(mod).parent / 'seen', light)
    shown = []
    for view in views[light is DAY:]:
        eye, at, across = view.split(':')
        shown.append(look.picture(*(tuple(map(float, v.split(','))) for v in (eye, at)), float(across), int(width), int(width) * 9 // 16))
        print(view, 'near', look.near, 'far', look.far, 'triangles', flush=True)
    columns = 2 if len(shown) > 1 else 1
    rows = (len(shown) + columns - 1) // columns
    sheet = Image.new('RGB', (shown[0].width * columns, shown[0].height * rows))
    for n, one in enumerate(shown): sheet.paste(one, (n % columns * one.width, n // columns * one.height))
    sheet.save(out, quality=88)


if __name__ == '__main__': main()
