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


# The original body and deck are shared with the guided coach service.
# Only the provider's sprung conversion has full steering lock and bump
# travel. The wheel probes stay on the hub line as the cab, seat and hull rise.
BODY_LIFT = 14.
# One stock pad under the driver. Raise the rim by the same amount so the
# provider's grip points still meet it while the eyes clear a raised hood.
SEAT_RISE = 10.
TRACK_EXTENSION = 5.
TRUCK = 'vehicles/nv_truck.nif'
STUBS = {
    'FrontL': (-178.237, -57.967, -28.698),
    'FrontR': (-178.237, 58.504, -28.698),
    'RearL': (90.285, -57.967, -28.698),
    'RearR': (90.285, 58.504, -28.698),
}


def sprung_axles(rig, truck, centres, turn):
    """Reuse each original axle stub as a spindle turning with its own rim.

    The fixed carrier stays well inboard of the swept rubber. Using the
    complete stock axle in the body would put it through a dropped tire.
    """
    for key, pivot in centres.items():
        stub = truck.component(8, STUBS[key], tolerance=.02)
        side = 1 if key.endswith('L') else -1
        # Spindle extends 7 units into the hub. The kingpin overlaps its
        # inside end and extends into the cross member behind the fender.
        arm = pivot + np.array([side * 12., 0., 0.])
        rig.add(stub, arm, origin=stub.middle, turn=turn, joint=(key, pivot))
        rig.receipt[-1]['spindle'] = True
        post = pivot + np.array([side * 29., 0., 14.])
        rig.add(stub, post, origin=stub.middle, turn=rotation('x', 90), scale=1.48)
        rig.add(stub, post + [side * 17., 0., 14.], origin=stub.middle, turn=turn, scale=1.25)


def split_axles(body, *, sprung=False):
    """The guided axle stays fixed. On a sprung car reuse it in the wheel."""
    stubs = set()
    keep = np.ones(len(body.t), dtype=bool)
    hubs = {}
    for group in islands(body.v, body.t):
        if len(group) != 52 and not (sprung and len(group) == 8):
            continue
        points = body.v[body.t[group]].reshape(-1, 3)
        mid = (points.min(0) + points.max(0)) / 2
        if len(group) == 8:
            for name, expected in STUBS.items():
                if np.allclose(mid, expected, atol=.02, rtol=0):
                    if name in stubs:
                        raise ValueError(f'Duplicate {name} axle')
                    stubs.add(name)
                    keep[group] = False
            continue
        for name, expected in HUBS.items():
            if np.allclose(mid, expected, atol=.02, rtol=0):
                if name in hubs:
                    raise ValueError(f'Duplicate {name} hub')
                keep[group] = False
                hubs[name] = mid
    if sprung and stubs != set(STUBS):
        raise ValueError('Unrecognized pickup spindle layout')
    if set(hubs) != set(HUBS):
        raise ValueError(f'Unrecognized pickup axle layout, found {sorted(hubs)}')
    return replace(body, t=body.t[keep]), hubs


def cab(stock, rig, *, lift=0., lateral=0., sprung=False, guided=True):
    """The Death Car steering wheel and shaft share a mesh with its chassis.
    The guided trip turns two uncalibrated dials. Drivables supplies its own
    dashboard. Do not fit dummy needles in front of a driver on that ride.
    """
    metal = stock.shape('vehicles/deathcar.nif', 'Sphere14:0')
    wheel = metal.component(224, (-21.88, -26.79, 109.21))
    shaft = metal.component(43, (-53.428, -26.789, 98.414))
    forward = rotation('z', -90)
    rise = 0. if guided else SEAT_RISE
    if rise:
        pad = stock.shape('clutter/junk/pillow01.nif', 'Pillow01:0')
        rig.add(pad, (lateral, 5., 62.5 + lift), origin=pad.middle)
    pivot = (lateral, 29., 103. + lift + rise)
    # In the guided cab the script spins a vertical wheel about local Y.
    # In the sprung rig the wheel and column retain the donor's common
    # axis. The top of the rim tips toward the windshield so the driver
    # can still see the road when the nose climbs. Both grips stay put.
    rake = forward if guided else forward @ rotation('x', -12. if sprung else -16.)
    rim = forward @ rotation('x', 20) if guided else rake
    spokes = [metal.component(8, centre) for centre in (
        (-22.16, -26.79, 99.36), (-28.45, -26.79, 116.63),
        (-25.47, -36.09, 108.33), (-25.44, -17.76, 108.02))]
    for part in [wheel, *spokes]:
        rig.add(part, pivot, origin=wheel.middle, turn=rim, scale=.82, joint=('Steering', pivot))
    rig.add(shaft, pivot, origin=wheel.middle, turn=rake, scale=.82)

    if not guided:
        return
    clock = stock.shape('clutter/junk/eggtimer.nif', 'Timer:1')
    face = clock.component(420, (-.15, .05, 3.3))
    hand = clock.component(72, (-1.25, .07, 3.76))
    for key, x in (('Speed', -11.), ('Range', 11.)):
        location = (x + lateral, 55., 112. + lift)
        mount = dict(origin=(0., .07, 3.76), turn=rotation('z', 90), scale=2.45)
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


def pickup(stock, *, loaded=True, trail_wheels=False, sprung=False):
    rig = Assembly(stock.nif)
    truck = stock.shape(TRUCK, 'Truck07:0')
    body, hubs = split_axles(truck, sprung=sprung)
    lift = BODY_LIFT if sprung else 0.
    radius = roadfleet.CAR.radius * 70
    turn = rotation('z', -90)
    # Set the road origin directly under the driver's side of the bench.
    source = np.array([*BENCH, hubs['FrontL'][2]])
    base = np.array([0., 0., radius]) - source @ turn
    rig.add(body, base + [0., 0., lift], turn=turn)

    centres = {name: hub @ turn + base for name, hub in hubs.items()}
    for name, x, y in roadfleet.CAR.hubs():
        if not np.allclose(centres[name][:2], (x, y), atol=.02, rtol=0):
            raise ValueError(f'Wheel pose and suspension disagree at {name}')
    if sprung:
        for name, v in centres.items():
            v[0] += -TRACK_EXTENSION if name.endswith('L') else TRACK_EXTENSION
    tire, rim, tire_scale = wheels(stock, rig, centres, trail_wheels, radius)
    if sprung:
        sprung_axles(rig, truck, centres, turn)
    cab(stock, rig, lift=lift, sprung=sprung, guided=not sprung)
    if not loaded:
        return rig
    # Mount the spare, service gear and load relative to the original bed floor.
    x, y, z = base + (0, 0, FLOOR_Z + lift)
    rig.add(tire, (x, y - 35, z + 9.1), origin=tire.middle, scale=tire_scale)
    rig.add(rim, (x, y - 35, z + 9.1), origin=rim.middle, turn=rotation('y', -90), scale=.62)
    for shape in ('Toolbox:0', 'Object01:0'):
        rig.add(stock.shape('clutter/junk/toolbox01.nif', shape), (x + 43, y - 35, z + 15.5))
    rig.add(stock.shape('clutter/fireextinguisher/fireextinguisher01.nif', 'FireExtinguisher01:0'),
            (x - 45, y - 26, z + 23.45))
    drum = stock.shape('clutter/barrel02.nif', 'Barrel02:0')
    for side in (-1, 1):
        rig.add(drum, (x + side * 29, y - 98, z), scale=.83, turn=rotation('z', 34 * side))
    rig.add(stock.shape('furniture/nv_bedroll_caesar_rol.nif', 'NV_bedroll_caesar_rol:0'),
            (x, y - 149, z - 1.46))
    return rig
