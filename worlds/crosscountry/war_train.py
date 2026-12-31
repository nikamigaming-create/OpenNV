"""The Last Stop: a raiders' war train on the Mojave's own railway.

The locomotive and boxcars are the game's, whole. Everything bolted on is cut from other models in the
player's own New Vegas archive. Coordinates are the railway's: +Y is the way it runs, +X right, the top
of the rail is the ground.
"""
from dataclasses import replace
import io
from pathlib import Path

import numpy as np

from worlds import nif_shapes
from . import gyro, railway, salvage
from .drivable_pickup import hull
from .records import P, rec, sub
from .salvage import rotation

ENGINE = 'vehicles/nvtrainengine/nvtrainengine.nif'
BOXCAR = 'vehicles/boxcar.nif'
LOADER = ('vehicles/frontloader/frontloader01.nif', 'Frontload01:1')
SCRAP = ('architecture/megaton/metalscrapdoor01.nif', 'MetalScrapDoor01:42')
RAIL = ('landscape/roads/guardrailstraight.nif', 'GR_straight:0')
BAGS = ('clutter/sandbag/sandbag_straight01.nif', 'Low_Bunker01:0')
CORNER = ('clutter/sandbag/sandbag_90degrees.nif', 'Low_Bunker02:0')
CAGE = 'architecture/paradisefalls/paradisedressing/cagedskeleton01.nif'
DEN = 'clutter/enclaveencampment/deathclawcage.nif'
LAMP = 'architecture/megaton/megatonspotlight01.nif'
STAIRS = ('clutter/aircraftservice/aircraftserviceloader.nif', 'AircraftServiceLoader:0')
BOARDS = ('architecture/doornoenter/doorbarricade.nif', 'DoorBarricade:0')
TYRE = ('clutter/junk/tire03.nif', 'Tire03:0')

ROOF = 322.                            # the walk along the top of a boxcar
SIDE = 131.                            # half its width
CAB = 118.                             # half the locomotive's


class Yard(gyro.Shed):
    """Bolts things to one car."""
    def whole(self, file, *names):
        return [self.stock.shape(file, name) for name in names]

    def plates(self, side, x, ys, z, lean=0.):
        """Scrap doors along a flank, never two at the same height."""
        door = self.stock.shape(*SCRAP)
        for i, y in enumerate(ys):
            self.bolt(door, (side * x, y, z + (-9, 5, -2, 11)[i % 4]), yaw=180 if i % 2 else 0, pitch=(-3, 4, -1, 6)[i % 4], roll=side * lean)

    def nest(self, y, z, length=300., gun=True, wide=84):
        """A ring of sandbags with somebody's minigun over the front."""
        bags = self.stock.shape(*BAGS)
        for side, yaw in ((-1, 180), (1, 0)):
            self.bolt(bags, (side * wide, y, z - 8), yaw=yaw)
        self.bolt(bags, (0, y + length / 2, z), yaw=-90, scale=.62)
        if gun:
            parts = [self.stock.shape(gyro.MINIGUN, f'##Minigun{part}:0') for part in ('Gun', 'Barrel')]
            self.bolt(parts, (0, y + length / 2 + 6, z + 60), origin=(0, 0, 0), yaw=90, scale=1.5)
            self.bolt('post', (0, y + length / 2 + 6, z), scale=.62)

    def gibbet(self, side, y, z, reach=52.):
        """A caged skeleton on an arm out over the ballast."""
        cage = self.whole(CAGE, 'RibsArmHead15:0', 'RibsArmHead15:1', 'CagedSkeleton01:17')
        out = side * (SIDE + reach)
        self.tube((side * 60, y, z), (out, y, z + 34), 6)
        self.tube((side * 60, y, z + 60), (out, y, z + 34), 4)
        self.tube((side * 60, y, z - 4), (side * 60, y, z + 62), 6)
        self.bolt(cage, (out, y, z + 34), origin=(0, 0, 292), scale=.8)

    def fenders(self, side, ys, z):
        """Tyres on ropes: what a tug has, so a pickup may be bumped into politely."""
        tyre = self.stock.shape(*TYRE)
        for i, y in enumerate(ys):
            self.bolt(tyre, (side * (SIDE - 3), y, z - (0, 14, 6)[i % 3]), origin=(0, 0, 0), roll=90, scale=1.35)
            self.tube((side * (SIDE + 2), y, z + 22), (side * (SIDE - 8), y, ROOF - 14), 2)


def engine(yard):
    # The plough: the whole bucket of a loader, a size up.
    tool = yard.stock.shape(*LOADER)
    yard.bolt(tool.component(354, (0, -244.4, 55.8)), (0, 742, 8), yaw=180, scale=1.3)
    for side in (-1, 1):
        for x, z in ((44, 40), (84, 84)):
            yard.tube((side * x, 610, z + 16), (side * x, 716, z), 9)
    yard.bolt('horn', (0, 676, 128), scale=3.2, yaw=180)
    skull = yard.stock.shape('clutter/raiderdressing/skullbloody.nif', 'SkullBloody:0')
    for x in (-62, -38, 38, 62):
        yard.bolt(skull, (x, 660 - abs(x) * .3, 84), yaw=x / 3, scale=1.7)
    yard.tube((-74, 652, 98), (74, 652, 98), 2)                        # one rope through all four
    for side in (-1, 1):
        yard.plates(side, CAB, range(-560, 420, 104), 96)
        rail = yard.stock.shape(*RAIL)
        for y in range(-470, 380, 242):
            yard.bolt(rail, (side * (CAB + 16), y, 62), yaw=90 + side * 90, scale=1.)
        yard.bolt(yard.whole(LAMP, *(f'MegatonSpotLight01:{i}' for i in range(3))), (side * 58, 420, 312), yaw=0, scale=.62)
        yard.gibbet(side, 250, 318, 34)
        yard.bolt('harpoon', (side * 70, 330, 308), yaw=90, scale=1.2)
        for i in range(6):                                             # straight pipes, by somebody who liked noise
            yard.bolt(yard.cut(gyro.BIKE, *gyro.PIPES[side > 0]), (side * 84, -160 - 58 * i, 296), yaw=90, pitch=-62, scale=2.1)
    yard.nest(40, 314, wide=66)


def gunner(yard):
    """The gun car: two nests, back to back, and all the road signs of Nevada."""
    yard.nest(330, ROOF)
    yard.nest(-300, ROOF, gun=False)
    for side in (-1, 1):
        yard.plates(side, SIDE + 5, range(-480, 500, 98), 92)
        yard.fenders(side, (-420, -140, 150, 430), 84)
    rail = yard.stock.shape(*RAIL)
    for side in (-1, 1):
        for y in (-372, -124, 124, 372):
            yard.bolt(rail, (side * (SIDE + 11), y, 206), yaw=90 + side * 90)
            for z in (270, 296):
                yard.tube((side * (SIDE - 14), y, z), (side * (SIDE + 34), y, z), 4)


def den(yard):
    """The pet car. Nobody remembers whose idea it was. Nobody goes up to ask."""
    cage = yard.whole(DEN, 'DeathClawCage:0', 'DeathClawCage:1')
    cage += yard.whole(DEN.replace('.nif', 'door.nif'), 'Bars:1', 'Door1:0', 'Door1:1', 'Door2:0', 'Door2:1')
    yard.bolt(cage, (0, 40, ROOF), origin=(0, -45, -4))
    boards = yard.stock.shape(*BOARDS)
    for side in (-1, 1):
        for y in (-420, -210, 210, 420):
            yard.bolt(boards, (side * (SIDE - 4), y, 100), yaw=0 if side > 0 else 180, scale=1.02)
        for y in (-330, 330):
            yard.gibbet(side, y, ROOF - 6)
        for y in (-150, -10, 130):                                     # the cage is lashed down, more or less
            yard.tube((side * 98, y + 40, ROOF + 6), (side * (SIDE - 2), y + 40, ROOF - 26), 4)
    for x, y in ((-60, -330), (0, -350), (55, -320), (10, 400)):
        yard.bolt('drum', (x, y, ROOF), scale=1.)


def tail(yard):
    """The last car: airport stairs for boarders, theirs or anybody's."""
    yard.bolt(yard.stock.shape(*STAIRS), (0, -722, 88), yaw=180, scale=STAIR_SIZE)
    for side in (-1, 1):
        yard.tube((side * 36, -570, 292), (side * 36, -450, 292), 7)           # its landing hangs on two poles through the end wall
        yard.fenders(side, (-430, -200, 40, 280, 470), 96)
        yard.gibbet(side, 470, ROOF - 6)
    yard.nest(-60, ROOF)
    for x, y, yaw in ((-55, 250, 20), (48, 300, -35), (-20, 400, 80)):
        yard.bolt('pack', (x, y, ROOF), yaw=yaw)
    yard.bolt('khans', (0, -470, ROOF - 14), scale=1.3)


CARS = {'engine': (ENGINE, 180., engine), 'gunner': (BOXCAR, 0., gunner), 'den': (BOXCAR, 180., den), 'tail': (BOXCAR, 0., tail)}


def dressed(stock, car):
    """The rig of what is bolted to a car. The car itself comes whole from the archive."""
    yard = Yard(stock)
    CARS[car][2](yard)
    return yard.rig


def loose(stock, car, rig, gap=2.):
    """What is bolted to nothing: pieces that meet neither the car nor another piece that does."""
    from .garage_fit import Surface, disconnected, surfaces
    source, yaw, _ = CARS[car]
    turn = rotation('z', yaw)
    whole = nif_shapes.read_stream(io.BytesIO(stock.meshes.read('meshes/' + source)))
    body = np.vstack([(shape['v'] @ turn)[shape['t']] for shape in whole if not shape['hidden']])
    return [piece.label for piece in disconnected([Surface(source, body), *surfaces(rig)], gap)]


STAIR_SIZE, LANDING = 1.25, 167.       # so that the landing comes up to the roof; how high it is on the stairs themselves
SOLID = ('Low_Bunker', 'DeathClawCage', 'Barrel0', 'DuffleBag', 'Frontload')
TREAD = 14.                             # how high one step of the solid stairs is


def solids(parts, labels):
    """What a man bumps into, crouches behind or climbs: a box round each such piece, and steps under the airport stairs."""
    for mesh, label in zip(parts, labels, strict=True):
        faces = mesh.v[mesh.t]
        low, high = faces.min((0, 1)), faces.max((0, 1))
        if label.startswith('AircraftService'):
            # Up from its foot behind the train to the landing, which is the last fifth of it.
            foot, landing, top = low[1], high[1] - .2 * (high[1] - low[1]), low[2] + LANDING * STAIR_SIZE
            count = round((top - low[2]) / TREAD)
            for i in range(count):
                yield np.array((low[0], foot + (landing - foot) * i / count, low[2])), np.array((high[0], high[1], low[2] + (top - low[2]) * (i + 1) / count))
        elif label.startswith(SOLID):
            yield low, high


def cargo(root, boxes):
    """A second body for all that was bolted on: the car's own is one mesh, and takes no boxes."""
    from pyffi.formats.nif import NifFormat as nif
    own = root.collision_object
    shapes = nif.bhkListShape()
    shapes.material.material = 17
    shapes.num_sub_shapes = shapes.num_unknown_ints = len(boxes)
    shapes.sub_shapes.update_size()
    shapes.unknown_ints.update_size()
    for i, box in enumerate(boxes):
        shapes.sub_shapes[i] = hull(nif, *box)
    body = nif.bhkRigidBody()
    for name in ('unknown_int_2', 'collision_response', 'process_contact_callback_delay', 'friction', 'restitution', 'max_linear_velocity',
                 'max_angular_velocity', 'penetration_depth', 'mass', 'linear_damping', 'angular_damping'):
        setattr(body, name, getattr(own.body, name))
    for field in ('unknown_3_ints', 'unknown_6_shorts'):
        for i, value in enumerate(getattr(own.body, field)):
            getattr(body, field)[i] = value
    body.rotation.w = 1.
    body.shape = shapes
    node = nif.NiNode()
    node.name, node.flags, node.scale = b'FCCargo', root.flags, 1
    node.rotation.set_identity()
    node.collision_object = nif.bhkCollisionObject()
    node.collision_object.target, node.collision_object.flags, node.collision_object.body = node, own.flags, body
    root.add_child(node)
    return body


def model(stock, car):
    """One NIF: the game's own car, made movable, with the yard's work as further children."""
    source, yaw, _ = CARS[car]
    rig = dressed(stock, car)
    turn = rotation('z', -yaw)
    parts = [replace(m, v=m.v @ turn, n=m.n @ turn) for m in rig.fixed]
    data, _ = stock.nif.check(stock.meshes.read('meshes/' + source))
    extra, _ = stock.nif.check(stock.nif.static('FCTrain' + car.title(), parts))
    root = data.roots[0]
    for child in extra.roots[0].children:
        root.add_child(child)
    bodies = [root.collision_object.body]
    boxes = [(np.minimum(*ends), np.maximum(*ends)) for ends in ((low @ turn, high @ turn) for low, high in solids(rig.fixed, [r['shape'] for r in rig.receipt]))]
    if boxes:
        bodies.append(cargo(root, boxes))
    for body in bodies:
        body.havok_col_filter.layer = body.havok_col_filter_copy.layer = 2      # a thing that is moved about
        body.motion_system, body.quality_type = 6, 2
        body.deactivator_type = body.solver_deactivation = 2
    stream = io.BytesIO()
    data.write(stream)
    _, stable = stock.nif.check(stream.getvalue())
    points = np.vstack([m.v for m in parts])
    return stable, tuple(map(int, [*np.floor(points.min(0)), *np.ceil(points.max(0))]))


IDS = {car: 0x8A0 + i for i, car in enumerate(CARS)}


def rails(game):
    """The scripts that lay the line out as numbers, a few to a row. One script for each axis: the game takes no more than 16 KB of one."""
    points = railway.western(game)
    for axis, name in enumerate('XYZ'):
        rows = ["; Written by war_train.py from the game's own track.", 'int i', 'float fPoint', 'array_var aRow', 'begin function {}']
        for at in range(0, len(points), 16):
            row = points[at:at + 16, axis]
            rows += [f'    let aRow := Ar_List {", ".join(f"{v:.1f}" for v in row)}', '    let i := 0', f'    while i < {len(row)}',
                     '        let fPoint := aRow[i]', f'        player.AuxVarSetFlt "*FCRail{name}" fPoint ({at} + i)', '        let i += 1', '    loop']
        yield name, '\n'.join(rows + [f'    player.AuxVarSetFlt "*FCRailPoints" {len(points)}', 'end', ''])


def build(folder, cars, own, game):
    """Models, scripts and records of the train, into the garage's own folder. ``cars``: each car's name and model."""
    records = b''
    for car, (raw, bounds) in cars:
        mesh = f'FCRoadCars\\train_{car}.nif'
        (folder / 'meshes' / mesh).write_bytes(raw)
        records += rec('ACTI', own | IDS[car], sub('EDID', 'FCTrain' + car.title()) + sub('OBND', P('<6h', *bounds)) + sub('MODL', mesh))
    scripts = folder / 'NVSE/user_defined_functions/FCTrain'
    scripts.mkdir(parents=True, exist_ok=True)
    begin = folder / 'NVSE/plugins/scripts'
    begin.mkdir(parents=True, exist_ok=True)
    for script in Path(__file__).with_name('train').glob('*.txt'):
        ((begin if script.name.startswith('ln_') else scripts) / script.name).write_bytes(script.read_bytes())
    for axis, script in rails(game):
        (scripts / f'Rails{axis}.txt').write_text(script, encoding='ascii')
    return records
