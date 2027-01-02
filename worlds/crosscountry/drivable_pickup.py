"""Build the optional Long Haul road-car pack in a private test folder.

The add-on provides assemblies and their parking bays on the through
road. Drivables is the single controller. Nothing in this plugin edits a
stock quest, vehicle definition, world or placement. Never publish the
built models, which are made locally from the player's New Vegas data.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
import io
import json
from itertools import product
from pathlib import Path

import numpy as np

from . import garage_fit, garage_matrix, pickup, roadfleet, salvage, salvage_frames as frames, vehicle_kits, warband
from .records import GAME, P, children, group, plugin, rec, ref, sub

MOD = 'New Vegas Drivables.esm'
PLUGIN = 'FCRoadCars.esp'
ADDON = 'longhaul.pickups'
MASS = 1920
# Stable local IDs for the curated builds. Display order never changes them.
CARS = {
    'driver': 0x801, 'recovery': 0x802, 'roadblock': 0x803, 'breaker': 0x804,
    'brotherhood': 0x805, 'ncr': 0x806, 'legion': 0x807, 'khans': 0x808,
    'followers': 0x809, 'caravan': 0x80a, 'powder': 0x80b, 'enclave': 0x80c, 'scout': 0x80d,
    'runner': 0x820, 'ram': 0x821, 'relay': 0x822, 'tug': 0x823,
}
CARS.update(warband.IDS)
CAB = roadfleet.CAR
CENTER = np.asarray([(CAB.left + CAB.right) / 2, 0, 0])
# Native road-car rigs use X for forward and positive Y for the left wheels.
AXES = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
HUBS = {'FrontL': 'FL', 'FrontR': 'FR', 'RearL': 'RL', 'RearR': 'RR'}


# One pose family for the common steering geometry. The driver's hands are
# 5.6 units forward and 53 below the wheel centre at the start of this idle.
DRIVER_X = -5.6
DRIVER_Z = 53. + pickup.SEAT_RISE
# The provider adds its own forward camera offset. Leave the rim in
# front of the near plane during seat idle and suspension travel.
EYE_FORWARD = 10.5
DRIVER_FOLDER = r'characters\_male\idleanims\drivables\car_pack\buggy'


def seat_pack(directory):
    """Refer to the optional mod's own fitted steering, braking and reverse clips."""
    from pyffi.formats.nif import NifFormat as N
    lines = ['[DriverPack driver]', 'sFolder=' + DRIVER_FOLDER]
    keys = {'Idle': 'Driver_Idle', 'Brake': 'Heavy_Brake_Reaction',
            'Ignition': 'KeyStart', 'Horn': 'Horn_Press'}
    for prefix, stem in (('SteerL', 'Steer_45_Left'), ('SteerR', 'Steer_45_Right'), ('Reverse', 'DriveReverse')):
        for part in ('Start', 'Loop', 'End'):
            keys[prefix + part] = stem + '_' + part
    for key, stem in keys.items():
        clip = f'SpecialIdle_DrvCar_{stem}.kf'
        data = N.Data()
        with (directory / 'meshes' / DRIVER_FOLDER / clip).open('rb') as file:
            data.read(file)
        seq, = data.roots
        if not isinstance(seq, N.NiControllerSequence) or seq.start_time != 0 or not 0 < seq.stop_time < 120:
            raise ValueError(f'Invalid animation range in {clip}')
        lines.extend((f's{key}Path={clip}', f'f{key}Seconds={seq.stop_time:.7g}'))
    return '\n'.join(lines) + '\n'


@dataclass(frozen=True)
class Chassis:
    title: str
    role: str
    front: float
    rear: float
    tracks: tuple
    radius: float
    lift: float
    boxes: tuple
    mass: int = MASS
    open_cab: bool = False
    driver_side: float = float(CENTER[0])
    rotating_spindles: bool = False

    def hubs(self):
        for i, (end, y) in enumerate((('Front', self.front), ('Rear', self.rear))):
            for letter, sign in (('L', 1), ('R', -1)):
                yield HUBS[end + letter], (y, sign * self.tracks[i], self.radius)


def chassis(name, build):
    if isinstance(build, frames.Cut):
        # Hard volumes follow the load-bearing sections. Leave the open air
        # beside an exposed motor and above a roadster clear. The top of a
        # radio whip or a crane is not a full-width cabin.
        boxes = [((-193, -58, 23), (193, 58, 55))]
        height = dict(open=108, loader=197, armour=174, cut=177)[build.cab]
        boxes.append(((-30, -62, 55), (66, 62, height)))
        motor_width, motor_top = {'block': (25, 109), 'plant': (30, 112), 'twin': (45, 125)}[build.motor]
        boxes.append(((78, -motor_width, 55), (166, motor_width, motor_top)))
        boxes.append(((-177, -50, 55), (-85, 50, 105)))
        if build.nose == 'blade':
            boxes.append(((217, -93, 22), (297, 93, 119)))
            for y in (-37, 37):
                boxes.append(((150, y - 7, 43), (218, y + 7, 92)))
        elif build.nose == 'teeth':
            for y in (-51, 51):
                boxes.append(((176, y - 7, 58), (249, y + 7, 77)))
        elif build.nose == 'shield':
            boxes.append(((170, -60, 57), (211, 60, 90)))
        if build.rear == 'aerial':
            boxes.append(((-189, -55, 103), (-162, 55, 174)))
            boxes.append(((-169, -36, 164), (-117, 36, 225)))
        title, role, mass = frames.IDENTITY.get(name) or (warband.RIDES[name][0], 'Raider wreck', warband.WEIGHT[build.cab])
        return Chassis(title, role, frames.FRONT, frames.REAR, frames.TRACK, frames.TIRE,
                       frames.LIFT, tuple(boxes), mass, build.cab == 'open', 0. if build.cab == 'loader' else frames.X)
    lift = pickup.BODY_LIFT
    spans = [(-220, -28, 92, 21, 99), (-28, 66, 78, 18, 162), (66, 212, 92, 22, 106)]
    boxes = tuple(((a, -width, bottom + lift), (b, width, top + lift)) for a, b, width, bottom, top in spans)
    track = (CAB.right - CAB.left) / 2 + pickup.TRACK_EXTENSION
    crew = vehicle_kits.CREWS.get(name)
    title, role = ('Jackrabbit - ' + name.title(), crew.role) if crew else (warband.RIDES[name][0], 'Raider pickup')
    return Chassis(title, role, CAB.front, CAB.rear,
                   (track, track), CAB.radius * 70, lift, boxes, rotating_spindles=True)


def wheel_width(rig, spec):
    """Read fitted tread bounds before the Drivables axis conversion."""
    widths = []
    for key in HUBS:
        tire = garage_fit.rolling_parts(rig, key)[0]
        radius = np.linalg.norm(tire.v[:, 1:], axis=1).max()
        if not np.isclose(radius, spec.radius, atol=.01):
            raise ValueError(f'Inconsistent rolling radius for {key}')
        widths.append(np.abs(tire.v[:, 0]).max())
    if not np.allclose(widths, widths[0], atol=.01):
        raise ValueError('Inconsistent tread width')
    return round(float(widths[0]), 3)


def vector(point, xyz):
    point.x, point.y, point.z = map(float, xyz)


def node(nif, name, at=(0, 0, 0)):
    out = nif.NiNode()
    out.name = name.encode('ascii')
    out.flags = 14
    out.scale = 1
    out.rotation.set_identity()
    vector(out.translation, at)
    return out


def hull(nif, low, high):
    """A convex collision volume in Havok units with outward plane equations."""
    lo, hi = np.array([low, high], float) / 7
    if not np.all(np.isfinite([lo, hi])) or not np.all(hi > lo):
        raise ValueError('Invalid vehicle collision dimensions')
    shape = nif.bhkConvexVerticesShape()
    shape.material.material = 17
    shape.radius = .05
    shape.num_vertices = 8
    shape.vertices.update_size()
    for v, xyz in zip(shape.vertices, product(*zip(lo, hi)), strict=True):
        vector(v, xyz)
        v.w = 0
    shape.num_normals = 6
    shape.normals.update_size()
    for i, v in enumerate(shape.normals):
        axis, sign = i // 2, (-1 if i % 2 == 0 else 1)
        vector(v, np.eye(3)[axis] * sign)
        v.w = float(lo[axis] if sign == -1 else -hi[axis])
    return shape


def physics(nif, root, spec):
    boxes = spec.boxes
    shapes = nif.bhkListShape()
    shapes.material.material = 17
    shapes.num_sub_shapes = len(boxes)
    shapes.sub_shapes.update_size()
    shapes.num_unknown_ints = len(boxes)
    shapes.unknown_ints.update_size()
    for i, box in enumerate(boxes):
        shapes.sub_shapes[i] = hull(nif, *box)
    body = nif.bhkRigidBodyT()
    body.shape = shapes
    body.havok_col_filter.layer = 35
    body.havok_col_filter_copy.layer = 35
    body.unknown_int_2 = 1
    body.unknown_3_ints[2] = -2147483648
    body.unknown_6_shorts[2] = 1
    body.unknown_6_shorts[3] = 65535
    body.collision_response = 1
    body.process_contact_callback_delay = 65535
    body.rotation.w = 1.
    body.linear_damping, body.angular_damping = 0, .05
    body.friction, body.restitution = .8, .04
    body.max_linear_velocity, body.max_angular_velocity = 1068., 31.57
    body.penetration_depth = .15
    body.motion_system = 3
    body.quality_type = 5
    body.deactivator_type = body.solver_deactivation = 1
    body.mass = spec.mass
    vector(body.center, (0, 0, (60 + spec.lift) / 7))
    # Equivalent cuboid for the complete rigid assembly.
    x, y, z = np.ptp(np.reshape(boxes, (-1, 3)), axis=0) / 7
    body.inertia.m_11 = spec.mass * (y*y + z*z) / 12
    body.inertia.m_22 = spec.mass * (x*x + z*z) / 12
    body.inertia.m_33 = spec.mass * (x*x + y*y) / 12
    collision = nif.bhkCollisionObject()
    collision.target, collision.flags, collision.body = root, 1, body
    root.collision_object = collision
    bsx = nif.BSXFlags()
    bsx.name = b'BSX'
    bsx.integer_data = 146
    root.add_extra_data(bsx)


def rigged(rig, name, spec):
    """Rebase the visible parts, keeping their real wheel centres and original UVs."""
    def convert(mesh, offset):
        return replace(mesh, v=(mesh.v - offset) @ AXES, n=mesh.n @ AXES)

    fixed = [convert(mesh, CENTER) for mesh in rig.fixed]
    moving = []
    for key, (at, group_) in rig.joints.items():
        visible = [convert(mesh, 0.) for i, mesh in enumerate(group_) if f'{key}:{i}' not in rig.unfitted]
        if key in HUBS:
            required = 3 if spec.rotating_spindles else 2
            if len(garage_fit.rolling_parts(rig, key)) != required:
                raise ValueError(f'Missing or extra spindle at {key}')
        moving.append((key, (at - CENTER) @ AXES, visible))
    raw = rig.nif.static(name, fixed, nodes=moving)
    data, _ = rig.nif.check(raw)
    from pyffi.formats.nif import NifFormat as N
    root, = data.roots
    base, rotation, body = (node(N, key) for key in ('Base', 'RotControl', 'Body'))
    old = list(root.children)
    root.set_children([])
    skeleton = node(N, 'Bip01')
    root.add_child(skeleton)
    skeleton.add_child(base)
    base.add_child(rotation)
    rotation.add_child(body)
    pivots = {}
    for child in old:
        key = child.name.decode('ascii')
        if key not in HUBS:
            body.add_child(child)
            continue
        code = HUBS[key]
        child.name = ('Wheel' + code).encode()
        at = child.translation.as_list()
        pivots[code] = at
        if code[0] == 'F':
            steer = node(N, 'Steer' + code, at)
            rotation.add_child(steer)
            vector(child.translation, (0, 0, 0))
            steer.add_child(child)
        else:
            rotation.add_child(child)
    for key, position in spec.hubs():
        if not np.allclose(pivots[key], position, atol=.02):
            raise ValueError(f'Misplaced wheel {key}')
    body.add_child(node(N, 'DriverSeat', (DRIVER_X, spec.driver_side, DRIVER_Z + spec.lift)))
    physics(N, root, spec)
    encoded = io.BytesIO()
    data.write(encoded)
    disk, stable = rig.nif.check(encoded.getvalue())
    saved = disk.roots[0]
    if (rig.nif.check(stable)[1] != stable or saved.collision_object.target is not saved
            or saved.collision_object.body.mass != spec.mass):
        raise ValueError('Drivables rig lost its hierarchy or rigid body')
    points = np.concatenate([m.v for m in fixed] + [at + m.v for _, at, parts in moving for m in parts])
    bounds = [*np.floor(points.min(0)), *np.ceil(points.max(0))]
    return stable, tuple(map(int, bounds))


def definition(name, local, spec, width):
    """The suspension uses the fitted tread, spindle centres and radii."""
    radius = round(spec.radius, 3)
    half = round(sum(spec.tracks) / 2, 3)
    props = dict(sTemplate='drivables:road-car-v1', sForm=f'{PLUGIN}|{local:06X}',
                 sPrompt=f'Drive {spec.title}', sClass='Road salvage',
                 sTagline=spec.role, sRouteClass='car',
                 sDriverPack=f'{ADDON}:driver', sAudioProfile='drivables:flatbed_truck',
                 bOneBody=1, bHavokDrive=1, bNodeWheels=1, bCreatureAnims=0,
                 bSupportRide=1, bRollingTyreSupport=1, bNativeTyreCollision=0,
                 bAnimatedDoors=0, bDoorDamage=0, bHoodDamage=0, bBumperDamage=0,
                 bCamMountBehind=1,
                 bGlassShatter=0, bTyrePop=0, bOpenCab=int(spec.open_cab), iNumCompanions=0,
                 bFuel=1, fFuelCap=65, fFuelBase=.75, bBoost=0,
                 fCargoLimit=180, fHullHealth=2100, fMass=spec.mass,
                 fDynamicsFrontDistance=spec.front, fDynamicsRearDistance=-spec.rear,
                 fDynamicsHalfTrack=half, fDynamicsCGHeight=60 + spec.lift,
                 fProbeFrontPosX=spec.front, fProbeFrontPosZ=radius,
                 fProbeRearPosX=spec.rear, fProbeRear2PosX=spec.rear / 2, fProbeRearPosZ=radius,
                 fProbeHalfWidth=half, fProbeHeight=40, fProbeDepthTolerance=21,
                 fHkHeaveGain=1, fHkTravelGain=1, fHkSuspCapG=2.8,
                 fHkSuspAngularAccel=120, fHkSuspAngularSpeed=90,
                 fRideFrequencyHz=1.85, fRideDampingRatio=.58,
                 fSprungLoadAuthority=.35, fRollCentreDrop=.24,
                 fDriverSeatFwd=DRIVER_X, fDriverSeatSide=round(spec.driver_side, 3), fDriverSeatZ=DRIVER_Z + spec.lift,
                 fSeat1stFwd=EYE_FORWARD, fSeat1stZ=138 + spec.lift + pickup.SEAT_RISE, fSeat1stCameraZOffset=-65,
                 fExitSideOffset=151,
                 fSeatFwdOffset=0, fSeatZOffset=220, camDistMin=520, camOffsetZ=-78,
                 fEngineTorque=315, fBrakeTorque=6700, bDirectDrive=0, iGears=4,
                 fFinalDrive=4.1, fGearRatio1=3.26, fGearRatio2=2.14, fGearRatio3=1.43,
                 fGearRatio4=1., fReverseRatio=3.27, fEngineIdleRPM=700,
                 fEngineRedlineRPM=4900, fShiftUpLightRPM=2080, fShiftUpFullRPM=4175,
                 fShiftDownRPM=1380, fPower=.83, fTopSpeed=CAB.speed, fReverseMax=448,
                 fDiffLock=.5, bTractionControl=1, fGripHard=1.04, fGripSoft=.95, fGripMetal=.98,
                 fGripWood=.94, fTireCornerStiffnessF=44900, fTireCornerStiffnessR=45700,
                 fSteerLateralG=.41, fSteerHighSpeedG=.61, fSteerBlendStart=8, fSteerBlendEnd=22,
                 fRackInputRate=43, fRackCenterRate=62, SteerMax=26, SteerMin=1.6,
                 fTireLoadSensitivity=.77, fSuspensionLoadBlend=.22, fDynamicsInertiaScale=1.63)
    # This rig puts its probe at the spindle. Offset back to the bottom
    # of the tread. A zero offset pins the wheel at its compression stop
    # even on level ground. Keep travel in reserve for bumps and crests.
    for axle, track in zip('FR', spec.tracks, strict=True):
        for key, value in dict(fSuspensionHalfTrack=round(track, 3), wheelRadiusUnit=radius, wheelHalfWidthUnit=width,
                               restLength=radius, WheelUp=-radius, WheelTravelUp=12, WheelTravelDown=16,
                               springStiffness=round(spec.mass * 3.5), damperStiffness=round(spec.mass * .48),
                               WheelBumpStart=10, springTravel=16, springCompression=12, springDroop=16).items():
            props[key + axle] = value
    return f'[Vehicle {name}]\n' + ''.join(f'{k}={v}\n' for k, v in props.items())


def require_private(folder):
    home = Path(__file__).resolve().parents[2] / 'local/asterisk-build'
    if folder.resolve() not in (home / 'road-cars', home / 'road-stage/road-cars'):
        raise ValueError('Use the private test add-on folder')
    return home / 'Drivables'


# Both plugins use index two for the highway. Its original master at
# index one (OpenNV.esp) has no references in either shared header.
SELF = 3 << 24
WEST_PICKUP = 0x840
WEST_INTERCEPTOR = 0x841


def parking(info, available):
    """Give issued vehicles a persistent identity before their first ride.

    Initially disabled. A driver may order a vehicle once. Streaming, the
    provider and the save own it from that point, including its contents.
    Nothing is placed in a campaign world or another mod's road network.
    """
    from . import highway
    if 'driver' not in available:
        return b''
    west = info['west']
    world = highway.SELF + 0x800
    root = highway.SELF + 0x801
    places = ref(SELF + WEST_PICKUP, SELF + CARS['driver'], (0, west - 620, 3), 90,
                 name='FCWesternPickup', persist=True, flags=0x800)
    if 'runner' in available:
        places += ref(SELF + WEST_INTERCEPTOR, SELF + CARS['runner'], (244, west - 4950, 3), 90,
                      name='FCWesternInterceptor', persist=True, flags=0x800)
    data = highway.world_header(info['south'], info['north'])
    header = rec('WRLD', world, data)
    cell = rec('CELL', root, sub('DATA', b'\2'), 0x400)
    return group('WRLD', 0, header + group(world, 1, cell + children(root, 8, places)))


def scripts(folder):
    """Only the optional pack contains commands from the Drivables DLL."""
    require_private(folder)
    if not (folder / PLUGIN).is_file():
        raise FileNotFoundError(PLUGIN)
    from .highway import emit
    source = Path(__file__).with_name('drivables')
    for script in source.glob('*.txt'):
        emit(folder / 'NVSE/user_defined_functions/FCRoadCars', script.stem, script.read_text())


def open_stock(data):
    """One set of open archives for each building process."""
    global STOCK
    STOCK = salvage.Parts(data)


def made(name):
    """Assemble and check one vehicle: its model, its bounds, and what its settings need."""
    from . import drivable_gyro, gyro
    if name in gyro.RECIPES:
        raw, bounds = drivable_gyro.rigged(gyro.assemble(STOCK, gyro.RECIPES[name][2]), 'FC' + name.title())
        return name, raw, bounds, None, None
    build_ = warband.RIDES[name][1] if name in warband.RIDES else frames.RECIPES[name] if name in frames.RECIPES else vehicle_kits.CREWS[name].build
    rig = (frames if isinstance(build_, frames.Cut) else vehicle_kits).assemble(STOCK, build_)
    loose = garage_fit.disconnected(garage_fit.surfaces(rig))
    if loose:
        raise ValueError(f'Unattached mounted parts in {name}: {[part.label for part in loose]}')
    rubs = list(garage_fit.tire_clearance(rig))
    if rubs:
        raise ValueError(f'Tread interference in {name}: {rubs}')
    spec = chassis(name, build_)
    blind = garage_matrix.obstruction(rig, spec.lift, centre=spec.driver_side == 0.)
    if blind:
        raise ValueError(f'Blocked driving view in {name}: {blind}')
    width = wheel_width(rig, spec)
    raw, bounds = rigged(rig, 'FCPickup' + name.title(), spec)
    return name, raw, bounds, spec, width


def coupled(car):
    """One car of the war train."""
    from . import war_train
    return car, war_train.model(STOCK, car)


def build(folder, names, data=GAME, road=True):
    """Without the ``road`` the garage stands alone: no parked cars, and no need of the highway's plugin."""
    from . import drivable_gyro, drivable_king_tide, gyro, war_train
    if not names or len(names) != len(set(names)) or set(names) - CARS.keys() - gyro.RECIPES.keys() - {drivable_king_tide.NAME}:
        raise ValueError('Select each crew once')
    provider = require_private(folder)
    own = SELF if road else 2 << 24
    flying = [name for name in names if name in gyro.RECIPES]
    prize = drivable_king_tide.NAME in names
    names = [name for name in names if name in CARS]
    seat = seat_pack(provider)
    configs = folder / 'config/NewVegasDrivables/addons' / ADDON
    configs.mkdir(parents=True, exist_ok=True)
    (folder / 'meshes/FCRoadCars').mkdir(parents=True, exist_ok=True)
    records = bytearray()
    ini = []
    with ProcessPoolExecutor(4, initializer=open_stock, initargs=(data,)) as shop:
        train = shop.map(coupled, war_train.CARS)                  # the longest work first
        for name, raw, bounds, spec, width in shop.map(made, names + flying):
            mesh = f'FCRoadCars\\{name}.nif'
            (folder / 'meshes' / mesh).write_bytes(raw)
            if spec:
                local, editor, title = CARS[name], 'FCPickup' + name.title(), spec.title
                ini.append(definition(name, local, spec, width))
            else:
                local, editor, title = drivable_gyro.IDS[name], 'FC' + name.title(), gyro.RECIPES[name][0]
            records += rec('CONT', own | local, sub('EDID', editor) + sub('OBND', P('<6h', *bounds)) + sub('FULL', title) +
                           sub('MODL', mesh) + sub('SCRI', 0x01000E40) + sub('DATA', bytes(5)))
            print(name, f'{local:06X}', *bounds, len(raw), 'bytes', flush=True)
        forms = shop.map(drivable_king_tide.made, range(len(drivable_king_tide.IDS) if prize else 0))
        train = war_train.build(folder, train, own, data)
        forms = list(forms)
    if prize:
        record, lines = drivable_king_tide.build(folder, own, forms)
        records += record
        ini.append(lines)
    settings = (provider / 'config/NewVegasDrivables.ini').read_text(encoding='cp1252')
    (folder / 'config/aircraft.ini').write_text(drivable_gyro.vehicles(settings, PLUGIN, flying), encoding='ascii')
    (configs / 'pack.ini').write_text(
        f'[Pack]\niFormatVersion=1\nsID={ADDON}\nsName=The Long Haul\nsRequiredPlugins=FalloutNV.esm,{MOD},{PLUGIN}\n'
        '[Files]\nsVehicles=pickups.ini\nsAnimations=seat.ini\n', encoding='ascii')
    (configs / 'pickups.ini').write_text('\n'.join(ini), encoding='ascii')
    (configs / 'seat.ini').write_text(seat, encoding='ascii')
    from . import highway
    gangs = warband.records(own, [CARS[name] for name in names])
    warband.scripts(folder)
    data = group('SCPT', 0, gangs['SCPT']) + group('ACTI', 0, train) + group('CONT', 0, records) + group('QUST', 0, gangs['QUST']) + group('FLST', 0, gangs['FLST'])
    if road:
        data += parking(json.loads((folder.parent / 'highway-parts/road.json').read_text(encoding='utf8')), names)
    (folder / PLUGIN).write_bytes(plugin(data, max(war_train.IDS.values()) + 1,
                                        description='The Long Haul | Salvaged road cars',
                                        masters=('FalloutNV.esm', MOD, *([highway.PLUGIN] if road else []))))
    if 'driver' in names and road:
        scripts(folder)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('crews', nargs='*')
    parser.add_argument('--scripts-only', action='store_true')
    parser.add_argument('--no-road', action='store_true', help='a garage by itself, without the highway')
    args = parser.parse_args()
    if args.scripts_only:
        scripts(args.folder)
    else:
        from . import drivable_king_tide, gyro
        build(args.folder, args.crews or [*CARS, *gyro.RECIPES, drivable_king_tide.NAME], road=not args.no_road)
