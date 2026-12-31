"""The little gyroplane: the front of a motorcycle, a flagpole and somebody's rotor.

Every surface is cut from a model in the player's own New Vegas archive. The
motorcycle gives its saddle, tank, bars, dials, lamp, forks and pipes, never
its fat body. Flagpole is the tube of the open frame. The parked prop plane
gives the landing wheels and tailplane, the Vertibird wreck the blades and hub,
the B-29 the propeller, and the rest is what people bolt on.
Coordinates as in salvage.py: +X right, +Y forward, +Z up, ground at zero.
"""
from dataclasses import dataclass, replace
from itertools import product

import numpy as np

from . import salvage, vehicle_kits
from .salvage import rotation

BIKE = ('vehicles/motorcycle01.nif', 'Motorbike:21')
BIKE_AT = np.array((-3., 16., 0.))                 # the motorcycle stands here, turned to look ahead
BIKE_FRONT = ((140, (-42.9, 5.3, 71.6)), (52, (-44.8, 7., 74.9)), (118, (-58.4, 9.7, 67.9)))      # bars, dials, lamp
FORKS = ((132, (-53.2, 17., 46.5)), (132, (-62.4, -8.1, 53.9)))
TANK, SADDLE = (116, (-24.4, 6.2, 57.6)), (90, (16.1, 4.1, 53.8))
PIPES = ((234, (35.1, 19.1, 10.3)), (196, (34.9, -7.8, 11.7)))
BARRELS = ((96, (-11., 16.7, 17.3)), (96, (-11., -9., 17.9)))
PLANE = ('vehicles/nvsmallpropplane01.nif', 'NVSmallPropPlane01:0')
BIRD = ('vehicles/vertibirdground01.nif', 'VertibirdGround01:0')
BIRD_DARK = ('vehicles/vertibirdground01.nif', 'VertibirdGround01:1')
PROPELLER = ('vehicles/b29/b29_partprop.nif', 'B29_PartProp:0')
ENGINE = ('clutter/engineblock/engine block01.nif', 'Engine Block01:1')
POLE = ('clutter/junk/flagpole01.nif', 'FlagPole:0')
SPEED = ('clutter/signs/sign25mph01.nif', 'SpeedLimit02:0')
NO_TURN = ('clutter/signs/signnouturn01.nif', 'No U Turn01:0')
MINIGUN = 'weapons/2handhandle/minigun.nif'
CHAIR = ('furniture/navalchair01.nif', 'NavalChair01:2')

SEAT = np.array((0., 0., 62.))
NOSE_WHEEL = np.array((0., 84., 20.5))
MAIN_WHEEL = np.array((72., -38., 21.))            # and its mirror image
PROP = np.array((0., -118., 104.))
PROP_REACH = 67.
ROTOR = np.array((0., -34., 192.))
RUDDER = np.array((0., -196., 34.))
KEEL = 32.                                         # how high the long tube runs
ROTOR_LEAN = -5.                                   # degrees; a gyro's disc looks a little up at the sky ahead

# Stable order for save data. Append, never renumber.
SLOTS = {
    'motor': ('boxer', 'block', 'reactor', 'generator'),
    'rotor': ('pair', 'three', 'four'),
    'tail': ('fin', 'twin', 'signs'),
    'seat': ('saddle', 'school', 'naval', 'diner'),
    'nose': ('bare', 'skull', 'cart'),
    'arms': ('none', 'minigun', 'harpoons', 'nukes', 'dynamite'),
    'load': ('none', 'packs', 'drum', 'ammunition', 'medical', 'mail'),
    'trim': ('none', 'trophies', 'flag', 'plates', 'speakers'),
}


@dataclass(frozen=True)
class Build:
    motor: str = 'boxer'
    rotor: str = 'pair'
    tail: str = 'fin'
    seat: str = 'saddle'
    nose: str = 'bare'
    arms: str = 'none'
    load: str = 'none'
    trim: str = 'none'

    def __post_init__(self):
        for slot, values in SLOTS.items():
            if getattr(self, slot) not in values:
                raise ValueError(f'Unknown gyro {slot}: {getattr(self, slot)}')


# Name, who flies it, and what is bolted on.
RECIPES = {
    'gyro': ('Dust Devil', 'Long Haul scout', Build()),
    'gyroraider': ('Crow Bait', 'Raider spotter', Build('block', 'four', 'signs', 'school', 'skull', 'minigun', 'none', 'trophies')),
    'gyrohunter': ('Long Tooth', 'Harpoon hunter', Build('boxer', 'three', 'twin', 'saddle', 'bare', 'harpoons', 'none', 'plates')),
    'gyromedic': ('House Call', 'Followers courier', Build('generator', 'pair', 'twin', 'naval', load='medical')),
    'gyrorelay': ('Hot Air', 'Brotherhood relay', Build('reactor', 'three', 'fin', 'naval', load='ammunition', trim='speakers')),
    'gyropost': ('Air Mail', 'Mojave Express', Build('generator', 'four', 'fin', 'diner', load='mail')),
    'gyrobomber': ('Parting Gift', 'Boomer bombardier', Build('block', 'three', 'twin', 'naval', 'bare', 'nukes', 'none', 'flag')),
    'gyrocart': ('Aisle Nine', 'Scavenger, shopping', Build('boxer', 'pair', 'signs', 'diner', 'cart', load='packs')),
}


def combinations():
    for values in product(*SLOTS.values()):
        yield Build(*values)


def without(piece, *taken):
    """What is left of a model once the connected pieces ``(triangles, centre)`` are off it."""
    keep = np.ones(len(piece.t), bool)
    for count, centre in taken:
        found = []
        for group in salvage.islands(piece.v, piece.t):
            v = piece.v[np.unique(piece.t[group])]
            if len(group) == count and np.allclose((v.min(0) + v.max(0)) / 2, centre, atol=1.5):
                found.append(group)
        if len(found) != 1:
            raise ValueError(f'Expected one piece of {count} triangles at {centre}, got {len(found)}')
        keep[found[0]] = False
    vertices, index = np.unique(piece.t[keep], return_inverse=True)
    return replace(piece, v=piece.v[vertices], n=piece.n[vertices], uv=piece.uv[vertices],
                   col=None if piece.col is None else piece.col[vertices], t=index.reshape(-1, 3))


class Shed:
    def __init__(self, stock):
        self.stock = stock
        self.rig = salvage.Assembly(stock.nif)

    def cut(self, source, count, centre):
        return self.stock.shape(*source).component(count, centre, tolerance=1.5)

    def bolt(self, parts, at, *, origin=None, scale=1., yaw=0., pitch=0., roll=0., joint=None):
        """Put parts down by ``origin`` in their own model, or by the middle of their underside."""
        if isinstance(parts, str):
            file, *names = vehicle_kits.DONORS[parts]
            parts = [self.stock.shape(file, name) for name in names]
        elif isinstance(parts, salvage.Piece):
            parts = [parts]
        turn = rotation('x', pitch) @ rotation('y', roll) @ rotation('z', yaw)
        if origin is None:
            v = np.vstack([p.v for p in parts]) @ turn
            foot = (v.min(0) + v.max(0)) / 2
            foot[2] = v[:, 2].min()
            origin = foot @ turn.T
        for part in parts:
            self.rig.add(part, at, origin=origin, turn=turn, scale=scale, joint=joint)

    def tube(self, start, end, thick=4., joint=None):
        """A length of flagpole between two points."""
        start, end = np.array(start, float), np.array(end, float)
        pole = self.cut(POLE, 48, (-2.1, 33., -52.2))
        along = end - start
        length = np.linalg.norm(along)
        size = np.array((thick / np.ptp(pole.v[:, 0]), thick / np.ptp(pole.v[:, 1]), length / np.ptp(pole.v[:, 2])))
        normal = pole.n / size
        z = along / length
        x = np.cross((0., 1., 0.) if abs(z[1]) < .9 else (1., 0., 0.), z)
        x /= np.linalg.norm(x)
        self.rig.add(replace(pole, v=(pole.v - pole.middle) * size, n=normal / np.linalg.norm(normal, axis=1, keepdims=True)),
                     (start + end) / 2, turn=np.array((x, np.cross(z, x), z)), joint=joint)

    def bike(self, *pieces, joint=None, move=(0, 0, 0), scale=1.):
        """Pieces of the motorcycle where it had them."""
        for piece in pieces:
            self.bolt(self.cut(BIKE, *piece), BIKE_AT + move, origin=(0, 0, 0), yaw=-90, joint=joint, scale=scale)

    def body(self):
        self.bike(*BIKE_FRONT)
        self.bike(*FORKS, joint=('PlaneSteer0', NOSE_WHEEL))
        # The motorcycle's own front wheel is half a wheel: its fender hid the rest.
        self.bolt(self.cut(PLANE, 356, (-1.8, -264.4, .2)), NOSE_WHEEL, origin=(-1.8, -264.4, .2), joint=('PlaneWheel0', NOSE_WHEEL))
        for start, end in (((17, 80, 21), (-15, 84, 20)), ((-13, 89, 30), (-13, 82, 19))):
            self.tube(start, end, 3, joint=('PlaneSteer0', NOSE_WHEEL))
        self.tube((0, 52, KEEL), (0, -212, KEEL), 6)
        self.tube((0, 50, KEEL), (0, 66, 70), 5)                       # the steering head
        self.tube((-20, 34, KEEL - 3), (20, 34, KEEL - 3), 3)          # somewhere for the feet

    def gear(self):
        wheel, fork = (356, (152.5, -29, 0)), (108, (157.5, -30.5, 14.5))
        for i, side in ((1, -1), (2, 1)):
            at = MAIN_WHEEL * (side, 1, 1)
            turn = dict(yaw=180) if side < 0 else {}
            self.bolt(self.cut(PLANE, *wheel), at, origin=(152.5, -29, 0), joint=(f'PlaneWheel{i}', at), **turn)
            self.bolt(self.cut(PLANE, *fork), at, origin=(152.5, -29, 0), **turn)
            top = at + (side * 3, 0, 28)
            self.tube((0, -34, KEEL), top, 4.5)
            self.tube((0, 26, KEEL), top, 3)
            self.tube((0, -34, 112), top, 3)

    def mast(self):
        x, y, z = ROTOR
        self.tube((x, y, KEEL), (x, y, z - 2), 7)
        for side in (-1, 1):
            self.tube((x, y, z - 22), (side * 10, -98, 78), 2.5)
            self.tube((side * 10, y, 78), (side * 10, -100, 78), 4)
            self.tube((side * 10, -98, 78), (0, -98, KEEL), 3)
        self.bolt(self.cut(BIRD_DARK, 46, (366.5, -223.5, 416.5)), ROTOR, origin=(366.5, -223.5, 416.5), scale=.42,
                  joint=('PlaneProp1', ROTOR))
        self.tube((9, 34, KEEL), (4, y + 4, z - 6), 1.6)                # the stick's rod to the rotor head

    def rotor(self, kind):
        blades = {'pair': 2, 'three': 3, 'four': 4}[kind]
        blade = self.cut(BIRD, 44, (510.5, -229.5, 416))
        for i in range(blades):
            self.bolt(blade, ROTOR, origin=(388, -229.5, 414), yaw=90 + 360 / blades * i, joint=('PlaneProp1', ROTOR))

    def motor(self, kind):
        middle = np.array((0, -74, 96))
        if kind == 'boxer':
            for side, barrel in zip((1, -1), BARRELS):
                self.bolt(self.cut(BIKE, *barrel), middle + (side * 9, 0, 0), origin=barrel[1], yaw=-90, scale=1.5)
            self.tube(middle + (0, 34, 0), middle - (0, 28, -4), 15)
        elif kind == 'block':
            engine = self.stock.shape(*ENGINE)
            self.bolt(engine, middle, origin=engine.middle, scale=.66)
        elif kind == 'reactor':
            self.bolt('reactor', (0, -74, 78), scale=.6, yaw=180)
        else:
            self.bolt('generator', (0, -74, 79), scale=.72, yaw=90)
        for side, pipe in zip((-1, 1), PIPES):                          # the upturned ends look back
            self.bolt(self.cut(BIKE, *pipe), (side * 13, -70, 82), origin=pipe[1], yaw=90, scale=.45)
        self.tube((0, -88, PROP[2]), PROP + (0, 4, 0), 6)
        propeller = self.stock.shape(*PROPELLER)
        self.bolt(propeller, PROP, origin=(0, 0, 13), scale=.32, pitch=90, joint=('PlaneProp0', PROP))

    def tail(self, kind):
        halves = [self.cut(PLANE, 62, (side * 66.25, 328, 190.5)) for side in (-1, 1)]
        spread = 58
        if kind == 'signs':                                            # an ironing board, and advice nobody took
            board = [self.cut(('clutter/junk/ironingboard01.nif', 'IroningBoard:0'), *piece) for piece in
                     ((44, (.1, 0, 25.8)), (12, (.1, 33, 23.5)), (12, (.1, -29.2, 23.5)), (10, (7.3, 1.7, 24.3)), (10, (-7.1, 1.8, 24.3)))]
            self.bolt(board, RUDDER + (0, 4, 1), origin=(0, 0, 23), yaw=90)
            sign = self.stock.shape(*NO_TURN)
            self.bolt(sign, RUDDER + (0, -6, -8), yaw=90, scale=.7, joint=('PlaneRudder', RUDDER))
            return
        self.bolt(halves, RUDDER + (0, 12, 0), origin=(0, 328, 190.5), scale=.62, yaw=180)
        for x in (0,) if kind == 'fin' else (-spread, spread):
            # The same tailplane again, one half stood on its end.
            self.bolt(halves[1], RUDDER + (x, 0, -2), origin=(2, 328, 190.5), scale=.66 if kind == 'fin' else .46,
                      roll=-90, yaw=180, joint=('PlaneRudder', RUDDER))
        for side in (-1, 1):
            self.tube((0, -158, KEEL), RUDDER + (side * 52, 14, 0), 2)

    def seat(self, kind):
        if kind == 'saddle':
            self.bike(TANK, SADDLE)
            self.tube((0, 0, KEEL), (0, 0, 50), 5)
            self.tube((0, 40, KEEL), (0, 40, 52), 5)
            return
        if kind == 'school':
            self.bolt(self.stock.shape('furniture/schoolchairdirty01.nif', 'SchoolChairDirty01:1'), SEAT, origin=(0, 3, 0))
        elif kind == 'diner':
            self.bolt(self.stock.shape('clutter/questitems/nukastool01.nif', 'Stool01:0'), SEAT, origin=(0, 0, 13), scale=.8)
            self.tube((0, 0, KEEL), (0, 0, 60), 5)
        else:
            pieces = ((126, (0, 0, 21.3)), (88, (0, -.1, 28.9)), (88, (0, -17.6, 42.2)), (44, (-.1, -16, 50.2)),
                      (84, (17.2, -3.4, 33.1)), (84, (-17.2, -3.4, 33.1)))
            self.bolt([self.cut(CHAIR, *piece) for piece in pieces], SEAT, origin=(0, 0, 32))
            self.tube((0, 0, KEEL), (0, 0, 52), 5)
        # Without the motorcycle's tank the petrol hangs on the mast.
        self.bolt(self.stock.shape('clutter/junk/mowertank01.nif', 'Mower_Tank:0'), ROTOR * (1, 1, 0) + (0, 9, 128), origin=(0, 0, 0))

    def nose(self, kind):
        if kind == 'skull':
            self.bolt('horn', (0, 86, 66), scale=1.2, yaw=180)
        elif kind == 'cart':
            cart = self.stock.shape('clutter/junk/shoppingcart01.nif', 'L_ShoppingCart01:7')
            self.bolt(cart, (0, 122, 72), origin=(0, 0, 0), scale=.8)
            for side in (-1, 1):
                self.tube((side * 12, 74, 74), (side * 12, 96, 74), 2.5)

    def arms(self, kind):
        if kind == 'minigun':
            gun = [self.stock.shape(MINIGUN, f'##Minigun{part}:0') for part in ('Gun', 'Barrel')]
            self.bolt(gun, (34, 30, 44), origin=(0, -14, 0), yaw=90)
            self.bolt(self.stock.shape(MINIGUN, 'Backpack:0'), (-32, 22, 34), yaw=90, scale=.8)
            self.tube((-40, 24, KEEL), (40, 24, KEEL), 4)
            self.tube((34, 24, KEEL), (34, 24, 52), 4)
        elif kind == 'harpoons':
            for side in (-1, 1):
                self.bolt('harpoon', (side * 30, 60, 44), scale=.62, yaw=-90 + side * 3)
                for y in (28, 50):
                    self.tube((side * 20, y, 48), (side * 35, y, 48), 4)
                self.tube((side * 18, 34, KEEL - 3), (side * 21, 27, 50), 3)
                self.tube((side * 21, 27, 48), (side * 21, 52, 48), 3)
        elif kind == 'nukes':
            nuke = self.stock.shape('weapons/2handlauncher/mininuke.nif', 'FMProjectile01:0')
            for side in (-1, 1):
                for y in (-8, -52):
                    self.bolt(nuke, (side * 34, y, 28), origin=nuke.middle, scale=1.5)
                self.tube((side * 34, 14, 38), (side * 34, -70, 38), 3)
        elif kind == 'dynamite':
            stick = self.stock.shape('weapons/1handgrenadethrow/dynamite.nif', 'Dynamite:0')
            for side in (-1, 1):
                self.tube((0, -16, KEEL), (side * 44, -16, 42), 3)
                for i in range(6):
                    self.bolt(stick, (side * (24 + 7 * (i % 3)), -15 + 3 * (i // 3), 40 + 1.6 * (i % 3) + 4 * (i // 3)), origin=stick.middle)

    def load(self, kind):
        if kind == 'none':
            return
        for side in (-1, 1):
            for y in (-50, -66):
                self.tube((0, y, KEEL), (side * 46, y, 46), 3)
            at = (side * 32, -58, 41.5)
            if kind == 'packs':
                self.bolt('pack', at, scale=.75, yaw=90)
            elif kind == 'drum':
                self.bolt('drum', at, scale=.4, pitch=90)
            elif kind == 'ammunition':
                self.bolt('box', at, scale=.8)
            elif kind == 'medical':
                self.bolt('med', at, scale=.95, yaw=90)
            elif kind == 'mail':
                self.bolt(self.stock.shape('clutter/junk/dufflebag.nif', 'DuffleBag:0'), at, scale=.62, yaw=90)

    def trim(self, kind):
        if kind == 'trophies':
            skull = self.stock.shape('clutter/raiderdressing/skullbloody.nif', 'SkullBloody:0')
            for at, yaw in (((75, -38, 48), -20), ((-75, -38, 48), 14), ((0, -143, KEEL + 2), 9)):
                self.bolt(skull, at, yaw=yaw, scale=1.2)
        elif kind == 'flag':
            flag = self.stock.shape('clutter/junk/flag01.nif', 'Flag:0')
            self.tube((-73, -38, 46), (-73, -38, 118), 2.5)
            self.bolt(flag, (-73, -39, 98), origin=(0, 107, 0), scale=.28)
        elif kind == 'plates':
            sign = [self.cut(SPEED, *piece) for piece in ((4, (.6, -2.6, 138.9)), (2, (.6, -1.3, 157.7)), (2, (.6, -2, 146.9)), (2, (.5, -4.2, 127.7)))]
            for side in (-1, 1):
                self.bolt(sign, (side * 32, -72, 102), origin=(0, 0, 139), yaw=side * 90, scale=.95)
                self.tube((side * 10, -72, 75), (side * 38.5, -72, 81.5), 2.5)
        elif kind == 'speakers':
            horn = self.stock.shape('clutter/junk/moviespeakers01.nif', 'MovieSpeakers:0')
            self.bolt(horn, (0, -40, 134), origin=(0, 0, 40), scale=.6)


def assemble(stock, build=Build()):
    shed = Shed(stock)
    shed.body()
    shed.gear()
    shed.mast()
    for slot in SLOTS:
        getattr(shed, slot)(getattr(build, slot))
    return shed.rig


def misfits(stock):
    """Everything wrong with any of the setups, found without building each one.

    A setup is the bare frame and one part from each slot, and a part never
    depends on another slot. So every setup is sound when each part holds to
    the frame and no two parts from different slots reach into each other.
    """
    from . import garage_fit

    def pieces(*steps):
        shed = Shed(stock)
        for step, *kind in steps:
            getattr(shed, step)(*kind)
        return list(garage_fit.surfaces(shed.rig)), shed.rig

    frame, _ = pieces(('body',), ('gear',), ('mast',))
    wrong = [('frame', 'in the propeller', piece.label) for piece in frame if sweeps(piece)]
    wrong += [('frame', piece.label) for piece in garage_fit.disconnected(frame, 1.5)]
    parts = {}
    for slot, kinds in SLOTS.items():
        for kind in kinds:
            surfaces, _ = pieces((slot, kind))
            parts[slot, kind] = surfaces
            wrong += [(slot, kind, 'loose', piece.label) for piece in garage_fit.disconnected(frame + surfaces, 1.5) if piece in surfaces] if surfaces else []
            for piece in surfaces:
                if piece.lower[2] < 8:
                    wrong.append((slot, kind, 'drags', piece.label, round(float(piece.lower[2]))))
                if PROPELLER[1] not in piece.label and sweeps(piece):
                    wrong.append((slot, kind, 'in the propeller', piece.label))
    for (slot, kind), mine in parts.items():
        for (other, its), theirs in parts.items():
            if list(SLOTS).index(slot) < list(SLOTS).index(other):
                wrong += [(slot, kind, 'meets', other, its) for _ in range(any(a.touches(b) for a in mine for b in theirs))]
    return wrong


def sweeps(piece):
    """Does the piece reach into the propeller's disc, outside its own shaft?"""
    a, b = piece.faces, np.roll(piece.faces, -1, axis=1)
    points = (a[..., None, :] + (b - a)[..., None, :] * np.linspace(0, 1, 60)[:, None]).reshape(-1, 3) - PROP
    out = np.hypot(points[:, 0], points[:, 2])
    return bool(((np.abs(points[:, 1]) < 14) & (out < PROP_REACH) & (out > 6)).any())
