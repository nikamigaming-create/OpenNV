"""A road repair pickup assembled from unmodified New Vegas material sources."""
from dataclasses import replace

import numpy as np

from . import roadfleet
from .salvage import Assembly, islands, rotation

# Stock truck origin and arms measured in the source NIF, not world placements.
# The hubs are distinct connected pieces attached to the ends of the axles.
HUBS = {
    'FrontL': (-178.237, -81.307, -28.698),
    'FrontR': (-178.237, 81.845, -28.698),
    'RearL': (90.285, -81.307, -28.698),
    'RearR': (90.285, 81.845, -28.698),
}
BENCH = (-46., -29.)
FLOOR_Z = -4.9


def split_axles(body):
    """Leave the axle stubs in place. Replace only the four stationary hub faces."""
    keep = np.ones(len(body.t), dtype=bool)
    hubs = {}
    for group in islands(body.v, body.t):
        if len(group) != 52:
            continue
        points = body.v[body.t[group]].reshape(-1, 3)
        mid = (points.min(0) + points.max(0)) / 2
        for name, expected in HUBS.items():
            if np.allclose(mid, expected, atol=.02, rtol=0):
                if name in hubs:
                    raise ValueError(f'Duplicate {name} hub')
                keep[group] = False
                hubs[name] = mid
    if set(hubs) != set(HUBS):
        raise ValueError(f'Unrecognized pickup axle layout, found {sorted(hubs)}')
    return replace(body, t=body.t[keep]), hubs


def cab(stock, rig, *, lift=0., lateral=0., dial_height=112., dial_scale=2.45):
    """The Death Car steering wheel and shaft share a mesh with its chassis.
    Use the original mechanical timer faces as relative, uncalibrated dials.
    """
    metal = stock.shape('vehicles/deathcar.nif', 'Sphere14:0')
    wheel = metal.component(224, (-21.88, -26.79, 109.21))
    shaft = metal.component(43, (-53.428, -26.789, 98.414))
    forward = rotation('z', -90)
    pivot = (lateral, 29., 103. + lift)
    # Source wheel has a 20 degree rake. The road script turns around local Y.
    spokes = [metal.component(8, centre) for centre in (
        (-22.16, -26.79, 99.36), (-28.45, -26.79, 116.63),
        (-25.47, -36.09, 108.33), (-25.44, -17.76, 108.02))]
    for part in [wheel, *spokes]:
        rig.add(part, pivot, origin=wheel.middle, turn=forward @ rotation('x', 20),
                scale=.82, joint=('Steering', pivot))
    rig.add(shaft, pivot, origin=wheel.middle, turn=forward, scale=.82)

    clock = stock.shape('clutter/junk/eggtimer.nif', 'Timer:1')
    face = clock.component(420, (-.15, .05, 3.3))
    hand = clock.component(72, (-1.25, .07, 3.76))
    for key, x in (('Speed', -11.), ('Range', 11.)):
        location = (x + lateral, 55., dial_height + lift)
        mount = dict(origin=(0., .07, 3.76), turn=rotation('z', 90), scale=dial_scale)
        rig.add(face, location, **mount)
        rig.add(hand, location, joint=(key, location), **mount)


def wheels(stock, rig, hubs, trail_wheels, radius):
    ratio = radius / (roadfleet.CAR.radius * 70)
    tire = stock.shape('clutter/junk/tire03.nif', 'Tire03:0')
    trail = stock.shape('clutter/junk/tire04.nif', 'Tire04:0')
    rim = stock.shape('clutter/junk/autowheel01.nif', 'AutoWheel01:7')
    outer = np.linalg.norm((tire.v - tire.middle)[:, :2], axis=1).max()
    tire_scale = radius / outer
    trail_scale = radius / np.linalg.norm((trail.v - trail.middle)[:, :2], axis=1).max()
    for name, pivot in hubs.items():
        side = -1 if name.endswith('L') else 1
        rig.add(tire, pivot, turn=rotation('y', 90 * side), origin=tire.middle,
                scale=tire_scale, joint=(name, pivot), fitted=not trail_wheels)
        rig.add(rim, pivot, turn=rotation('z', 180 if side == -1 else 0),
                origin=rim.middle, scale=.62 * ratio, joint=(name, pivot), fitted=not trail_wheels)
        # A different carcass and a wider rim on the same axle. Keep the
        # rolling radius fixed so the deck height and spin stay calibrated.
        rig.add(trail, pivot, turn=rotation('y', 90 * side), origin=trail.middle,
                scale=trail_scale, joint=(name, pivot), fitted=trail_wheels)
        rig.add(rim, pivot, turn=rotation('z', 180 if side == -1 else 0),
                origin=rim.middle, scale=.776 * ratio, joint=(name, pivot), fitted=trail_wheels)

    return tire, rim, tire_scale


def pickup(stock, *, loaded=True, trail_wheels=False):
    rig = Assembly(stock.nif)
    body, hubs = split_axles(stock.shape('vehicles/nv_truck.nif', 'Truck07:0'))
    radius = roadfleet.CAR.radius * 70
    turn = rotation('z', -90)
    # Set the road origin directly under the driver's side of the bench.
    source = np.array([*BENCH, hubs['FrontL'][2]])
    base = np.array([0., 0., radius]) - source @ turn
    rig.add(body, base, turn=turn)

    centres = {name: hub @ turn + base for name, hub in hubs.items()}
    for name, x, y in roadfleet.CAR.hubs():
        if not np.allclose(centres[name][:2], (x, y), atol=.02, rtol=0):
            raise ValueError(f'Wheel pose and suspension disagree at {name}')
    tire, rim, tire_scale = wheels(stock, rig, centres, trail_wheels, radius)
    cab(stock, rig)
    if not loaded:
        return rig
    # Mount the spare, service gear and load relative to the original bed floor.
    x, y, z = base + (0, 0, FLOOR_Z)
    rig.add(tire, (x, y - 35, z + 9.1), origin=tire.middle, scale=tire_scale)
    rig.add(rim, (x, y - 35, z + 9.1), origin=rim.middle, turn=rotation('y', -90), scale=.62)
    for shape in ('Toolbox:0', 'Object01:0'):
        rig.add(stock.shape('clutter/junk/toolbox01.nif', shape), (x + 43, y - 35, z + 15.5))
    rig.add(stock.shape('clutter/fireextinguisher/fireextinguisher01.nif', 'FireExtinguisher01:0'),
            (x - 45, y - 26, z + 23.6))
    drum = stock.shape('clutter/barrel02.nif', 'Barrel02:0')
    for side in (-1, 1):
        rig.add(drum, (x + side * 29, y - 98, z), scale=.83, turn=rotation('z', 34 * side))
    rig.add(stock.shape('furniture/nv_bedroll_caesar_rol.nif', 'NV_bedroll_caesar_rol:0'),
            (x, y - 149, z - 1.3))
    return rig
