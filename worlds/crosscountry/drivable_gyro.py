"""Rig the gyroplanes for New Vegas Drivables, on the wing physics of its little biplane.

Drivables turns a twin's left and right propeller about each mount's own upright,
so the propeller is our left engine and the rotor a right one that looks at the sky. Its add-on
packs take road cars only: aircraft go behind its own list as further numbered
vehicles, in the private copy of its settings.
"""
from dataclasses import dataclass, replace
import io
import re

import numpy as np

from . import gyro
from .drivable_pickup import AXES, node, physics, vector

LIKE = 'Vehicle45'                     # the stunt biplane
MASS = 520
IDS = {name: 0x830 + i for i, name in enumerate(gyro.RECIPES)}
ENGINES = {'PlaneProp0': 'L', 'PlaneProp1': 'R'}
LEGS = (93.77, 70.14, 70.14)            # Drivables hangs every light plane's wheels this far below its gear: nose, left, right
AHEAD = np.array([[0., 0., -1.], [0., 1., 0.], [1., 0., 0.]])          # a mount whose upright looks forward


@dataclass(frozen=True)
class Solid:
    """What Havok feels: seat and bars, the rider's room above the seat, keel, axle, mast, engine and tail. The rotor and propeller are air.
    Without the rider's room a look at the seat goes through the open frame, and nobody can board."""
    mass: int = MASS
    lift: float = -22.
    boxes: tuple = (((-30, -20, 28), (92, 20, 84)), ((-28, -20, 84), (40, 20, 134)), ((-212, -5, 28), (-20, 5, 37)), ((-46, -76, 28), (-30, 76, 50)),
                    ((-40, -6, 50), (-28, 6, 186)), ((-104, -20, 60), (-46, 20, 108)), ((-214, -72, 30), (-172, 72, 40)))


def turned(target, matrix):
    for i in range(3):
        for j in range(3):
            setattr(target.rotation, f'm_{i + 1}{j + 1}', float(matrix[i][j]))
    return target


def rigged(rig, name):
    """The assembly in the plane's own order: gear, steering, wheels, rudder, propeller and rotor."""
    lean = np.radians(gyro.ROTOR_LEAN)
    back = np.array([[np.cos(lean), 0, np.sin(lean)], [0, 1, 0], [-np.sin(lean), 0, np.cos(lean)]])
    mounts = {'PlaneProp0': AHEAD, 'PlaneProp1': back}

    def convert(mesh, turn=np.eye(3)):
        return replace(mesh, v=mesh.v @ AXES @ turn.T, n=mesh.n @ AXES @ turn.T)

    moving = [(key, at @ AXES, [convert(m, mounts.get(key, np.eye(3))) for m in parts]) for key, (at, parts) in rig.joints.items()]
    data, _ = rig.nif.check(rig.nif.static(name, [convert(m) for m in rig.fixed], nodes=moving))
    from pyffi.formats.nif import NifFormat as N
    root, = data.roots
    base, rotation, body = (node(N, key) for key in ('Base', 'RotControl', 'Body'))
    old = list(root.children)
    root.set_children([])
    skeleton = node(N, 'Bip01')
    for parent, child in ((root, skeleton), (skeleton, base), (base, rotation), (rotation, body)):
        parent.add_child(child)
    legs = {}

    def steer(leg, at):
        """The joint a wheel and its fork turn with, at the end of its leg."""
        if leg not in legs:
            gear = node(N, f'PlaneGear{leg}', np.array(at) + (0, 0, LEGS[leg]))
            legs[leg] = node(N, f'PlaneSteer{leg}', (0, 0, -LEGS[leg]))
            body.add_child(gear)
            gear.add_child(legs[leg])
        return legs[leg]

    for child in old:
        key, at = child.name.decode('ascii'), child.translation.as_list()
        above = body
        if key.startswith(('PlaneWheel', 'PlaneSteer')):
            above = steer(int(key[-1]), at)
            child.name = key.replace('Steer', 'Fork').encode('ascii')
            vector(child.translation, (0, 0, 0))
        elif key in mounts:
            side = ENGINES[key]
            above = turned(node(N, 'PlanePropMount' + side, at), mounts[key])
            body.add_child(above)
            vector(child.translation, (0, 0, 0))
            child.name = ('PlaneProp' + side).encode('ascii')
            # It wants to swap blades for a blur at speed. Ours stay in sight.
            for part in ('PlaneBlade', 'PlaneBlur'):
                child.add_child(node(N, part + side))
        above.add_child(child)
    for key, at in (('PlaneSeat', gyro.SEAT), ('PlaneCamera', gyro.SEAT + (0, 4, 62)), ('PlaneExit', gyro.SEAT * (0, 0, 0) + (-130, 0, 0))):
        body.add_child(node(N, key, at @ AXES))
    physics(N, root, Solid())
    encoded = io.BytesIO()
    data.write(encoded)
    disk, stable = rig.nif.check(encoded.getvalue())
    if rig.nif.check(stable)[1] != stable or disk.roots[0].collision_object.body.mass != MASS:
        raise ValueError('The gyro lost its rig')
    points = rig.vertices() @ AXES
    return stable, tuple(map(int, [*np.floor(points.min(0)), *np.ceil(points.max(0))]))


def section(settings, name):
    """One vehicle out of Drivables' own list, as ordered pairs."""
    found = re.search(rf'(?ms)^\[{name}\]\s*$(.*?)(?=^\[|\Z)', settings)
    if not found:
        raise ValueError(f'No {name} in these settings')
    return dict(line.split('=', 1) for line in map(str.strip, found[1].splitlines()) if '=' in line and not line.startswith(';'))


def definition(settings, number, plugin, name):
    title, role, _ = gyro.RECIPES[name]
    nose, main = gyro.NOSE_WHEEL, gyro.MAIN_WHEEL
    seat, eye = gyro.SEAT, gyro.SEAT + (0, 4, 62)
    props = section(settings, LIKE)
    for gone in ('sHulkID', 'sGearCollisionID'):
        props.pop(gone)
    props.update(
        sForm=f'{plugin}|{IDS[name]:06X}', sPrompt=f'Fly {title}', sClass='Salvaged gyroplane',
        sTagline=f'{role}. A flagpole, half a motorcycle, Vertibird blades. No doors.', bOpenCab=1, fMass=MASS,
        fDynamicsFrontDistance=nose[1], fDynamicsRearDistance=-main[1], fDynamicsHalfTrack=main[0], fDynamicsCGHeight=38,
        fProbeFrontPosX=nose[1], fProbeFrontPosZ=nose[2], fProbeRearPosX=main[1], fProbeRear2PosX=main[1] / 2, fProbeRearPosZ=main[2],
        fProbeHalfWidth=main[0], wheelRadiusUnitF=nose[2], wheelRadiusUnitR=main[2],
        fFuelCap=25, fCargoLimit=60, fHullHealth=900, fEngineTorque=95, fTopSpeed=3200,
        fDriverSeatFwd=seat[1], fDriverSeatSide=0, fDriverSeatZ=seat[2] - 35, fSeat1stFwd=eye[1], fSeat1stZ=eye[2],
        fSeatZOffset=260, camDistMin=620, camOffsetZ=-70, fExitSideOffset=130)
    return f'\n[Vehicle{number}]\n' + ''.join(f'{key}={value}\n' for key, value in props.items())


def vehicles(settings, plugin, names):
    """The gyros as further entries behind Drivables' own numbered list."""
    first = max(map(int, re.findall(r'(?m)^\[Vehicle(\d+)\]', settings))) + 1
    return ''.join(definition(settings, first + i, plugin, name) for i, name in enumerate(names))
