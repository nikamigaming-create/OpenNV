"""Screen every modular loadout using the actual fitted game triangles.

Precompute each distinct donor placement once. A connected mount, sampled
wheel clearance and a clear set of forward rays are necessary conditions.
They do not approve a silhouette or replace an in-game drive.
"""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from . import garage_fit, pickup, salvage, salvage_frames as frames, vehicle_kits as kits


def indices(bits):
    while bits:
        first = bits & -bits
        yield first.bit_length() - 1
        bits ^= first


def disconnected(mask, graph):
    if not mask:
        raise ValueError('Cannot screen an empty vehicle')
    frontier = mask & -mask
    remaining = mask ^ frontier
    while frontier:
        i = (frontier & -frontier).bit_length() - 1
        found = graph[i] & remaining
        frontier = (frontier ^ (1 << i)) | found
        remaining ^= found
    return remaining


def blocks(faces, eye, direction):
    """Intersect double-sided triangles with a forward segment in vehicle space."""
    a, b, c = faces.transpose(1, 0, 2)
    edge, other = b - a, c - a
    normal = np.cross(direction, other)
    det = garage_fit.dot(edge, normal)
    offset = eye - a
    k = np.cross(offset, edge)
    inv = np.divide(1., det, out=np.zeros_like(det), where=abs(det) > 1.e-9)
    u = inv * garage_fit.dot(offset, normal)
    v = inv * (k @ direction)
    t = inv * garage_fit.dot(other, k)
    return bool(np.any((u >= 0.) & (v >= 0.) & (u+v <= 1.) & (t >= 0.01) & (t <= 1.)))


def sight(eye, piece):
    # Measure a 24 degree central window over the nose, independent of
    # camera shake and field of view. The second row looks 4 degrees down.
    if piece.upper[1] < eye[1] or piece.upper[2] < eye[2] - 32:
        return False
    for down in (0., 4.):
        for angle in (-12., -6., 0., 6., 12.):
            ray = np.array([np.tan(np.deg2rad(angle)), 1., -np.tan(np.deg2rad(down))]) * 420
            if blocks(piece.faces, eye, ray):
                return True
    return False


@dataclass(frozen=True)
class Result:
    loose: int
    rub: int
    blind: int

    def failed(self):
        return self.loose | self.rub | self.blind


class Shop:
    def __init__(self):
        self.parts = []
        self.groups = {}
        self.fixed = set()
        self.labels = []
        self.wheels = {}

    def add(self, group, rig, chassis=False):
        if group in self.groups:
            raise ValueError(f'Duplicate assembly {group}')
        mask = 0
        mounted = (r for r in rig.receipt if r['fitted'])
        for piece, meta in zip(garage_fit.surfaces(rig), mounted, strict=True):
            n = len(self.parts)
            if not meta['joint']:
                self.fixed.add(n)
            self.parts.append(piece)
            self.labels.append(f'{group} {piece.label}')
            mask |= 1 << n
        if chassis:
            self.wheels[group] = rig
        self.groups[group] = mask

    def prepare(self, eyes):
        self.graph = [0] * len(self.parts)
        self.blind = {}
        self.rub = {}
        for a, b in combinations(range(len(self.parts)), 2):
            if self.parts[a].touches(self.parts[b]):
                self.graph[a] |= 1 << b
                self.graph[b] |= 1 << a
        for name, rig in self.wheels.items():
            bad = 0
            for _, _, _, tire in garage_fit.swept_tires(rig):
                for n in self.fixed:
                    if not bad & (1 << n) and tire.touches(self.parts[n]):
                        bad |= 1 << n
            self.rub[name] = bad
        for name, samples in eyes.items():
            self.blind[name] = sum(1 << n for n, part in enumerate(self.parts)
                                   if any(sight(eye, part) for eye in samples))

    def check(self, chassis, groups, eye):
        use = self.groups[chassis]
        for group in groups:
            use |= self.groups[group]
        return Result(disconnected(use, self.graph), use & self.rub[chassis], use & self.blind[eye])

    def describe(self, mask):
        return tuple(self.labels[n] for n in indices(mask))


def seat_views(lift, centre=False):
    """A parked driver's eye relative to the wheel, in rig coordinates.

    Measure the game camera, not the head joint behind it. Idle motion
    and the two entry directions move the view slightly. Also keep the
    previous forward positions in the obstruction sweep.
    """
    x = frames.X if centre else 0.
    z = 121. + pickup.SEAT_RISE + lift
    return np.array([(x + 1., 18., z), (x + 1., 22., z), *((x + dx, y, z - 1.)
                     for dx in (-1., 2.) for y in (15.5, 19.5, 20., 24.))])


def obstruction(rig, lift, centre=False):
    eyes = seat_views(lift, centre)
    return [p.label for p in garage_fit.surfaces(rig) if any(sight(eye, p) for eye in eyes)]


def cut_shop(stock):
    shop = Shop()
    for slot, options in frames.SLOTS.items():
        for choice in options:
            bench = frames.Bench(stock)
            if slot == 'wheels':
                bench.frame(choice == 'trail')
                shop.add(choice, bench.rig, chassis=True)
            else:
                {'cab': bench.cockpit, 'motor': bench.engine, 'rear': bench.rear, 'nose': bench.nose}[slot](choice)
                shop.add(f'{slot}.{choice}', bench.rig)
    shop.prepare({'left': seat_views(frames.LIFT), 'centre': seat_views(frames.LIFT, centre=True)})
    return shop


def cut_check(shop, car):
    groups = (f'{slot}.{getattr(car, slot)}' for slot in frames.SLOTS if slot != 'wheels')
    return shop.check(car.wheels, groups, 'centre' if car.cab == 'loader' else 'left')


def truck_shop(stock):
    shop = Shop()
    for wheel in kits.OPTIONS['wheels']:
        for service in (True, False):
            rig = pickup.pickup(stock, sprung=True, loaded=service, trail_wheels=wheel == 'trail')
            shop.add(wheel + ('.loaded' if service else ''), rig, chassis=True)
    for slot, choices in kits.OPTIONS.items():
        if slot == 'wheels':
            continue
        for choice in choices:
            rig = salvage.Assembly(stock.nif)
            kits.install(stock, rig, slot, choice)
            shop.add(f'{slot}.{choice}', rig)
    shop.prepare({'left': seat_views(pickup.BODY_LIFT)})
    return shop


def truck_check(shop, car):
    root = car.wheels + ('.loaded' if car.bed == 'service' else '')
    return shop.check(root, (f'{k}.{v}' for k, v in car.parts() if k != 'wheels'), 'left')


def screen(stock, family):
    if family == 'frames':
        shop, check, cars, crews = cut_shop(stock), cut_check, frames.combinations(), frames.RECIPES
    elif family == 'truck':
        shop, check, cars = truck_shop(stock), truck_check, kits.combinations()
        crews = {name: crew.build for name, crew in kits.CREWS.items()}
    else:
        raise ValueError('Unknown garage')
    causes = Counter()
    checks = Counter()
    for car in cars:
        result = check(shop, car)
        checks['inspected'] += 1
        if result.failed():
            for test in ('loose', 'rub', 'blind'):
                mask = getattr(result, test)
                if mask:
                    checks[test] += 1
                    causes.update(test + ' ' + label for label in shop.describe(mask))
        else:
            checks['clear'] += 1
    print(family, dict(checks), flush=True)
    for cause in causes:
        print(causes[cause], cause)
    for name, car in crews.items():
        result = check(shop, car)
        print(name, 'check' if result.failed() else 'clear', *shop.describe(result.failed()))
    return checks


if __name__ == '__main__':
    import argparse
    from .records import GAME
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family', choices=('frames', 'truck'))
    args = parser.parse_args()
    counts = screen(salvage.Parts(GAME), args.family)
    if not counts['inspected'] or counts['inspected'] != counts['clear']:
        raise SystemExit('At least one loadout is missing or unsafe to drive')
