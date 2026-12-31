"""Houses, walls and everything that stands about in a mission, as models New Vegas can draw and collide with."""
import io
import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np
from PIL import Image

from ..classic.nif import Skin
from ..classic.paint import Look, Painter
from ..classic.shape import Pile, lay
from ..classic.source import FRAME, M
from ..classic.thin import thin
from ..classic.town import yaw_of
from .stuffs import BRIGHTEST, GAMMA, Stuff, archives, held_back, norm

BLOCK = 16 * M                            # the side of the squares into which houses are cut
LIKENESS = .05                            # how much the proportions of two copies may differ and still share one model
SMALL = .45                               # metres. Nothing smaller stops anybody
LEAFY = 160, 900                          # triangles of a tuft, and of a bush or tree for each metre
TUFT = 1.3                                # metres up to which a plant is a tuft
TREES = 'tree', 'saguaro', 'stump'


def owned(path):
    """A picture of the player's game as its file is."""
    held = next((archive for archive in archives() if norm(path) in archive.index), None)
    if held is None: raise FileNotFoundError(f'{path} is in none of the game\'s archives')
    return held.read(path)


def squared(source):
    """A picture whose sides are no powers of two, as a PNG that the painter brings to such sides. The game shows the others white."""
    made = io.BytesIO()
    Image.open(source).convert('RGBA').save(made, 'PNG')
    return source.stem + '.png', made.getvalue()


def sparser(surface, most):
    """The largest blades of a tuft, as many as ``most`` triangles allow. A blade is whatever hangs together."""
    v, n, uv, c, t = surface
    if len(t) <= most: return surface
    _, spot = np.unique(np.round(v, 2), axis=0, return_inverse=True)
    corners = spot.reshape(-1)[t]
    blade = np.arange(corners.max() + 1)
    while True:
        low = blade[corners].min(1)
        before = blade.copy()
        for side in range(3): np.minimum.at(blade, corners[:, side], low)
        blade = blade[blade]
        if (blade == before).all(): break
    owner = blade[corners[:, 0]]
    area = np.bincount(owner, np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1))
    many = np.bincount(owner)
    order = np.argsort(-area)
    kept = order[np.cumsum(many[order]) <= most]
    return v, n, uv, c, t[np.isin(owner, kept)] if len(kept) else t


class Standing:
    """The models of one mission and the places where they stand."""

    def __init__(self, mission, ground, data, work):
        self.mission, self.ground, self.data = mission, ground, data
        self.models = {}                  # name: (meshes, what is solid, box)
        self.made = {}                    # what a thing is called, by its stem and its proportions
        self.places = []                  # name, (x, y, z), yaw, scale
        self.dull = {}                    # how much of each material is brighter than its picture allows
        self.left = defaultdict(int)      # what is not carried over yet
        self.painter = Painter(data)
        self.painter.folder = 'textures/FCTactics'
        self.sheet = self._sheet(work / 'pictures')

    # --- how things look
    def _sheet(self, folder):
        """The pictures and surfaces of the mission in the words of the older lands' painter."""
        folder.mkdir(parents=True, exist_ok=True)
        files = []
        for picture in self.mission.scene['Pictures']:
            if 'Owned' in picture:
                file = picture['Owned'].replace('/', '_')
                raw = owned(picture['Owned'])
            else:
                source = self.mission.scenery.folder / picture['File']
                file, raw = source.name, source.read_bytes()
                if any(side & side - 1 for side in (picture['Width'], picture['Height'])): file, raw = squared(source)
            (folder / file).write_bytes(raw)
            files.append({'file': file})
        return SimpleNamespace(pictures=folder, said={'pictures': files, 'materials': [self._material(surface) for surface in self.mission.scene['Surfaces']]})

    @staticmethod
    def _material(surface):
        named = {name: {'picture': value['Picture']} if isinstance(value, dict) else value for name, value in surface['Values'].items()}
        return {'kind': surface['Kind'], 'mode': 'cull_disabled' if surface['Sides'] == 'both' else '', 'values': named}

    def look(self, number):
        surface = self.mission.scene['Surfaces'][number]
        if 'surface' in surface['Values']: return self.painter.look(self.sheet, number)
        if surface['Kind'] != 'plain': raise ValueError(f"No way yet to draw a surface of the kind {surface['Kind']}")
        tint, glow = surface['Tint'][:3], surface['Values'].get('glow')
        glow = tuple(min(1., part) for part in glow) if glow else (0, 0, 0)
        both = surface['Sides'] == 'both'
        if 'Colour' not in surface:
            return Look(Skin(self.painter.flatcolour(tint), self.painter.flat(), glow=glow), 'box', .5, both=both)
        return Look(Skin(self.painter.plain(self.sheet, {'picture': surface['Colour']}), self.painter.flat(), glow=glow), 'uv', 1., tuple(tint), both=both)

    # --- houses
    def houses(self):
        """Every wall, roof and laid floor, cut into squares and by what it is made of."""
        names = self.mission.scenery['Building']
        rows = list(self.mission.meshes('masonry', 'ceiling'))
        points, normals, colours, stuffs = (np.concatenate([row[i] for row in rows]) for i in (0, 1, 3, 4))
        first = np.cumsum([0] + [len(row[0]) for row in rows[:-1]])
        order = np.concatenate([row[2] + base for row, base in zip(rows, first)])
        hard = np.concatenate([np.full(len(row[2]), row[5]) for row in rows])
        kind = np.rint(stuffs[order[:, 0], 0]).astype(int)
        block = np.floor(self.mission.spot(points)[order].mean(1)[:, :2] / BLOCK).astype(int)
        piles = defaultdict(Pile)
        for number in np.unique(kind):
            stuff = Stuff(names[number])
            used = np.unique(order[kind == number])
            guide = (colours[used, :3] / 255.) ** GAMMA
            light = np.zeros((len(points), 3))
            light[used] = held_back((stuff.usual + (guide - stuff.usual) * stuff.said['Guided']) * stuffs[used, 1:])
            self.dull[names[number]] = round(float((light[used] > BRIGHTEST).mean()), 3)
            stuff.write(self.data)
            skin = Skin(stuff.skin.diffuse, stuff.skin.normal, gloss=stuff.skin.gloss, shine=stuff.skin.shine)
            look = Look(skin, 'box', 1 / stuff.metres, shade='mesh', both=False)
            for solid in (True, False):
                for square in np.unique(block[(kind == number) & (hard == solid)], axis=0):
                    here = (kind == number) & (hard == solid) & (block == square).all(1)
                    keep, triangles = np.unique(order[here], return_inverse=True)
                    tones = np.column_stack((stuff.painted(light[keep]), np.ones(len(keep)))).astype('f4')
                    at = np.vstack((np.eye(3), -self._corner(square)))
                    made = lay(points[keep].astype('f8'), normals[keep], np.zeros((0, 2)), tones, triangles.reshape(-1), look, True, at, FRAME)
                    piles[tuple(square)].add(skin, made, hard=solid)
        for square, pile in sorted(piles.items()):
            name = f'house_{square[0]}_{square[1]}'.replace('-', 'm')
            if self._model(name, pile): self.places.append((name, tuple(self.mission.spot(self._corner(square))), 0., 1.))

    def _corner(self, square):
        """The middle of a block in the metres of the mission, on the ground."""
        x, y = (np.array(square) + .5) * BLOCK / M
        return self.mission.middle + (x, 0, -y)

    def _model(self, name, pile):
        meshes = pile.meshes()
        if not meshes: return False
        low, high = np.min([mesh.v.min(0) for mesh in meshes], 0), np.max([mesh.v.max(0) for mesh in meshes], 0)
        self.models[name] = meshes, pile.solid(), tuple(int(side) for side in (*np.floor(low), *np.ceil(high)))
        return True

    # --- things
    def things(self):
        """Trees, rubble, fences, furniture. Copies of nearly the same proportions share one model."""
        scene = self.mission.scene
        for group in self.mission.scenery['Groups']:
            parts = scene['Shapes'][group['Shape']]
            stem = group['Model'].split(':')[-1].split('/')[-1].split('.')[0].replace('#', '_')
            places = self.mission.places[parts[0]['Place']:parts[0]['Place'] + group['Count']]
            surfaces = [(scene['Pieces'][part['Piece']], self.look(part['Surface'])) for part in parts]
            self._copies(stem, places, surfaces, not group['Plant'] or any(tree in stem for tree in TREES), group['Plant'])

    def carvings(self):
        """Things that OpenNV cut out of the original's own pictures of them."""
        for number, carving in enumerate(self.mission.scenery['Carvings']):
            skin = Skin(self.painter.plain(self.sheet, {'picture': carving['Picture']}), self.painter.flat(), alpha=100)
            places = self.mission.scenery.array(carving['Places']).reshape(-1, 4, 3).astype('f8')
            self._copies(f'carving_{number}', places, [(carving, Look(skin))], True, False)

    def _copies(self, stem, places, surfaces, hard, leafy):
        """Stands one thing at its places. ``surfaces``: the shapes it is made of, and how each looks."""
        for place in places:
            size = np.linalg.norm(place[:3], axis=1)
            shape = np.exp(np.round(np.log(size / size.max()) / LIKENESS) * LIKENESS)
            key = stem, tuple(np.round(shape, 4))
            if key not in self.made:
                self.made[key] = f'{stem}_{sum(1 for other, _ in self.made if other == stem)}'
                self._thing(self.made[key], surfaces, shape, hard, leafy)
            flat = yaw_of((FRAME @ (place[:3] / size[:, None]).T @ FRAME.T).T)
            if flat is None:
                self.left['leaning ' + stem] += 1
                continue
            spot = self.mission.spot(place[3])
            spot[2] += self.ground.drop(spot)[0]
            self.places.append((self.made[key], tuple(spot), flat[0], float(size.max())))

    def _thing(self, name, surfaces, shape, hard, leafy):
        pile, array, made = Pile(), self.mission.scenery.array, []
        at = np.vstack((np.diag(shape), np.zeros(3)))
        for piece, look in surfaces:
            points, normals, order = array(piece['Points']).astype('f8'), array(piece['Normals']), array(piece['Order']).astype('i4')
            normals = normals / 32767. if normals.dtype.kind == 'i' else normals
            uvs = array(piece['Uvs']) if piece.get('Uvs') else np.zeros((0, 2))
            made.append((look, lay(points, normals, uvs, np.zeros((0, 4)), order, look, True, at, FRAME)))
        if leafy:
            size = max(float(np.ptp(surface[0], axis=0).max()) for _, surface in made) / M
            fewer = thin([surface for _, surface in made], LEAFY[0] if size < TUFT else int(LEAFY[1] * min(size, 3)), most=4.)
            made = [(look, sparser(surface, LEAFY[1] // 3) if size < TUFT else surface) for (look, _), surface in zip(made, fewer) if surface]
        for look, surface in made: pile.add(look.skin, surface, look.both, hard=hard)
        self._model(name, pile)
        meshes, solid, box = self.models[name]
        if max(high - low for low, high in zip(box[:3], box[3:])) < SMALL * M: self.models[name] = meshes, None, box

    def marks(self):
        """What somebody painted on a wall, a finger's breadth in front of it."""
        for number, mark in enumerate(self.mission.scenery['Marks']):
            points, normals, uvs = (self.mission.scenery.array(mark[name]).astype('f8') for name in ('Points', 'Normals', 'Uvs'))
            points = self.mission.spot(points)
            middle, normals = points.mean(0), normals @ FRAME.T
            skin = Skin(self.painter.plain(self.sheet, {'picture': mark['Picture']}), self.painter.flat(), blend=True)
            order = np.arange(len(points)).reshape(-1, 3)[:, ::-1]
            pile = Pile()
            pile.add(skin, ((points - middle + normals * .6).astype('f4'), normals.astype('f4'), uvs.astype('f4'), np.ones((len(points), 4), 'f4'), order), hard=False)
            if self._model(f'mark_{number}', pile): self.places.append((f'mark_{number}', tuple(middle), 0., 1.))

    def stand(self):
        """All of it."""
        self.houses()
        self.things()
        self.carvings()
        self.marks()
        self.left['lit surfaces'] = sum(mesh['Kind'] == 'power' for mesh in self.mission.scenery['Meshes'])
