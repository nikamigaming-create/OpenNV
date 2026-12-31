"""Running gear, cockpit and exposed mechanical assemblies for road salvage.

The stripped platform starts with the two undercarriage pieces of a burned
car in the player's New Vegas archive. No pickup skin, hood, glazing, side
walls or roof are carried forward. Local coordinates match the Jackrabbit.
"""
from dataclasses import dataclass, replace
from itertools import product

import numpy as np

from . import pickup, salvage, vehicle_kits
from .salvage import rotation

X = 29.269
CAR = 'vehicles/wreckage/car01hulkbodystatic.nif'
DEATHCAR = 'vehicles/deathcar.nif'
LOADER = 'vehicles/frontloader/frontloader01.nif'
BIKE = 'vehicles/motorcycle01hulk.nif'
# Rebase just the existing car's wheelbase. The two axles have different widths.
FRONT, REAR = 131.7, -135.
TRACK = (105., 93.)
TIRE = 43.
LIFT = TIRE - 29.75


SLOTS = {
    'cab': ('open', 'loader', 'armour', 'cut'),
    'motor': ('block', 'plant', 'twin'),
    'rear': ('tank', 'boiler', 'aerial', 'winch'),
    'nose': ('teeth', 'blade', 'shield', 'grille'),
    'wheels': ('road', 'trail'),
}


@dataclass(frozen=True)
class Cut:
    cab: str
    motor: str
    rear: str
    nose: str
    wheels: str = 'trail'

    def __post_init__(self):
        for slot, values in SLOTS.items():
            if getattr(self, slot) not in values:
                raise ValueError(f'Unknown stripped-frame {slot}')

    def key(self):
        return '.'.join(getattr(self, slot) for slot in SLOTS)

    @classmethod
    def parse(cls, value):
        fields = value.split('.')
        if len(fields) != len(SLOTS):
            raise ValueError('Incomplete chassis')
        return cls(*fields)


def combinations():
    for values in product(*SLOTS.values()):
        yield Cut(*values)


RECIPES = {
    'runner': Cut('open', 'block', 'tank', 'teeth'),
    'ram': Cut('loader', 'plant', 'boiler', 'blade'),
    'relay': Cut('armour', 'twin', 'aerial', 'shield'),
    'tug': Cut('cut', 'block', 'winch', 'grille'),
}


IDENTITY = {
    'runner': ('Needleback', 'Raider pursuit car', 1320),
    'ram': ('Toll Collector', 'Quarry breacher', 2850),
    'relay': ('Repeater', 'Brotherhood relay tender', 2230),
    'tug': ('Snagline', 'Wrecker ambush rig', 1780),
}


class Bench:
    def __init__(self, stock):
        self.stock = stock
        self.rig = salvage.Assembly(stock.nif)

    def donor(self, key):
        file, *names = vehicle_kits.DONORS[key]
        return [self.stock.shape(file, name) for name in names]

    def place(self, parts, x, y, z, scale=1., *, yaw=0, pitch=0, roll=0, center=False, anchor=None):
        """Dock a complete object or connected part, preserving all UV seams."""
        if isinstance(parts, str):
            parts = self.donor(parts)
        elif isinstance(parts, salvage.Piece):
            parts = [parts]
        turn = rotation('x', pitch) @ rotation('y', roll) @ rotation('z', yaw)
        if anchor is None:
            v = np.vstack([p.v for p in parts]) @ turn
            lo, hi = v.min(0), v.max(0)
            mid = (lo + hi) / 2
            if not center:
                mid[2] = lo[2]
            anchor = mid @ turn.T
        for p in parts:
            self.rig.add(p, (X + x, y, z + LIFT), turn=turn, origin=anchor, scale=scale)

    def post(self):
        return self.donor('grail')[0].component(58, (16.4, -113.9, 0))

    def rail(self):
        return self.donor('grail')[0].component(52, (-22.3, 5.4, 24.6))

    def frame(self, trail):
        floor = self.stock.shape(CAR, 'Car01HulkBodyStatic_chassis01:0')
        underside = self.stock.shape(CAR, 'Car01HulkBodyStatic_chassis01:2')
        # All four bearing discs are individual connected islands. Verify they
        # still sit against the right axle before we put a wheel on each one.
        transform = rotation('z', -90)
        base = np.array((X, -8., TIRE + 37.9))
        # Keep the springs, differential and belly pan. The old car's flat
        # floor and wheel tubs come off. Two lengths of steel carry each side.
        self.rig.add(underside, base, turn=transform)
        for side in (-1, 1):
            for y in (-145, -49, 47, 143):
                self.place(self.post(), side * 46, y, 28, .90, pitch=90, yaw=180 if side < 0 else 0, center=True)
        for y in (-176, -75, 59, 168):
            self.place(self.post(), 0, y, 31, 1.06, roll=90, center=True)
        for side in (-1, 1):
            self.place(self.rail(), side * 28, -3, 30, .59, roll=90, center=True)
        hubs = {}
        for end, y, half, spindle in (('Front', FRONT, TRACK[0], 69.55), ('Rear', REAR, TRACK[1], 62.65)):
            rod = floor.component(20, (-139.4, 0, -37.8) if y > 0 else (126.3, .1, -37.7))
            # Two half shafts leave clearance inside the rim at full droop.
            reach = half + 4
            extension = reach / np.ptp(rod.v[:, 1])
            for code, side in (('L', -1), ('R', 1)):
                self.place(rod, side * reach / 2, y, 27.75, extension, yaw=-90, center=True)
                seat = underside.component(52, (-y - 8., side * spindle, -37.9), tolerance=.35)
                position = seat.middle @ transform + base
                center = np.array([X + side * half, y, TIRE])
                if not np.allclose(center[1:], position[1:], atol=.35) or abs(position[0] - (X + side * spindle)) > .35:
                    raise ValueError('Unrecognized axle')
                hubs[end + code] = center
        pickup.wheels(self.stock, self.rig, hubs, trail, TIRE)

    def cockpit(self, kind):
        self.place(self.stock.shape(DEATHCAR, 'DinerBooth10:0'), 0, -5, 27.2, 1., yaw=-90)
        # Sight down the gap between the two lift arms in the loader.
        pickup.cab(self.stock, self.rig, lift=LIFT, lateral=X if kind == 'loader' else 0.,
                   guided=False)
        # The steering column seats in a salvaged cross member.
        for side in (-1, 1):
            self.place(self.post(), side * 52, 59, 29, .64)
        self.place(self.post(), 0, 64, 87, 1.15, roll=90, center=True)
        self.place(self.rail(), 0, 56, 88, .54, yaw=90, center=True)
        if kind == 'open':
            for side in (-1, 1):
                self.place('bag', side * 50, -12, 35, 1., yaw=8 * side)
        elif kind == 'loader':
            cab = self.stock.shape(LOADER, 'Frontload01:0').component(424, (0, 23.3, 147.3))
            self.place(cab, 0, 6, 29, 1.24, yaw=180)
        elif kind == 'armour':
            wrap = self.stock.shape(DEATHCAR, 'Sphere14:0').component(152, (57.1, 0, 105.5))
            self.place(wrap, 0, -4, 25, 1.05, yaw=-90)
            for side in (-1, 1):
                self.place('door', side * 74, 2, 23, .82, pitch=90, roll=-side * 7)
        elif kind == 'cut':
            pod = self.stock.shape('vehicles/nv_truck.nif', 'Truck07:0')
            self.rig.add(trim_cab(pod), (X, -46, 58.448 + LIFT), turn=rotation('z', -90))
        else:
            raise ValueError(kind)

    def engine(self, engine):
        if engine == 'block':
            self.place(self.stock.shape('clutter/engineblock/engine block01.nif', 'Engine Block01:1'),
                       0, 126, 27, 1.24)
            # Route the stacks up the rear cab uprights. Ahead of the
            # driver the left tube covered the apex of a left-hand bend.
            pipe = self.stock.shape(BIKE, 'Exhaust:0')
            for side in (-1, 1):
                self.place(pipe, side * 53, -44, 24, 1.13, yaw=90, roll=-64)
        elif engine == 'plant':
            plant = self.stock.shape(LOADER, 'Frontload01:0').component(532, (0, -62.3, 70.2))
            self.place(plant, 0, 122, 27, .64, yaw=180)
        elif engine == 'twin':
            for side in (-1, 1):
                self.place('reactor', side * 27, 115, 28, 1.02, yaw=180)
            self.place('generator', 0, 171, 29, .96, yaw=90)
        else:
            raise ValueError(engine)

    def nose(self, nose):
        if nose == 'teeth':
            self.place(self.post(), 0, 184, 39, 1.32, roll=90, center=True)
            for side in (-1, 1):
                self.place('harpoon', side * 51, 194, 44, .62, yaw=-90 + side * 8, roll=10)
            self.place('horn', 0, 198, 49, 1.72)
        elif nose == 'blade':
            tool = self.stock.shape(LOADER, 'Frontload01:1')
            bucket = tool.component(354, (0, -244.4, 55.8))
            # Keep the loader arm centres and the bucket lugs together in
            # the donor frame. Raise the lower edge above rolling height.
            parts = [bucket, tool.component(20, (0, -198.4, 58.8))]
            for side in (-1, 1):
                parts.append(tool.component(110, (38.1 * side, -112.1, 72.9)))
                parts.append(tool.component(76, (22.5 * side, -195., 41.7)))
                parts.append(tool.component(46, (22.5 * side, -209., 41.7)))
                parts.append(self.stock.shape(LOADER, 'Frontload01:0').component(128, (38.1 * side, -191., 32.)))
            self.place(parts, 0, 42, 8, .88, yaw=180, anchor=(0, 0, 0))
        elif nose == 'shield':
            self.place(self.stock.shape('vehicles/wreckage/car03hulkhood.nif', 'Car03HulkHood:0'),
                       0, 177, 35, .89, yaw=-90, roll=39)
        elif nose == 'grille':
            self.place(self.stock.shape('vehicles/wreckage/car03hulkgrill.nif', 'Car03HulkGrill:0'),
                       0, 184, 29, 1.12, yaw=-90)
        else:
            raise ValueError(nose)

    def rear(self, outfit):
        if outfit == 'tank':
            self.place('drum', 0, -133, 34, 1.0, roll=90)
            self.place('tire', 0, -178, 39, 1.34, pitch=65)
            self.place('pack', 0, -72, 28)
        elif outfit == 'boiler':
            for side in (-1, 1):
                self.place('drum', side * 28, -94, 32, .87)
                self.place('post', side * 45, -190, 29, 1.55)
            self.place('generator', 0, -156, 31, 1.04, yaw=90)
        elif outfit == 'aerial':
            antenna = self.stock.shape('clutter/satellitedish/satellitedish01.nif', 'satdish01:0')
            self.place(antenna, 0, -145, 32, .84, yaw=35)
            for side in (-1, 1):
                self.place(self.post(), side * 48, -176, 29, 1.26)
            self.place(self.post(), 0, -181, 154, 1.12, roll=90, center=True)
            self.place('brotherhood', 0, -192, 32, .452, yaw=180)
        elif outfit == 'winch':
            self.place('spool', 0, -143, 38, .61, yaw=180)
            for side in (-1, 1):
                self.place('post', side * 47, -96, 31, .75)
                self.place('harpoon', side * 47, -114, 54, .95, yaw=90, roll=68)
        else:
            raise ValueError(outfit)


def trim_cab(pod):
    """Keep original panel triangles around the windshield, posts and roof."""
    v = pod.v[pod.t]
    centre = v.mean(axis=1)
    keep = ((centre[:, 0] < -13) & (centre[:, 0] > -112) & (centre[:, 2] > -25)
            & ((centre[:, 2] > 42) | (centre[:, 0] > -27) | (centre[:, 0] < -95)))
    vertices, indices = np.unique(pod.t[keep], return_inverse=True)
    if not len(vertices):
        raise ValueError('Missing truck cab')
    return replace(pod, v=pod.v[vertices], n=pod.n[vertices], uv=pod.uv[vertices],
                   col=None if pod.col is None else pod.col[vertices], t=indices.reshape(-1, 3))


def assemble(stock, build=None):
    bench = Bench(stock)
    bench.frame(build is None or build.wheels == 'trail')
    if build is not None:
        bench.cockpit(build.cab)
        bench.engine(build.motor)
        bench.nose(build.nose)
        bench.rear(build.rear)
    return bench.rig
