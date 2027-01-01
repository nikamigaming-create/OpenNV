"""The King Tide as a car of New Vegas Drivables, faster than every other one on the road.

It is not in ``drivable_pickup.CARS``: the raiders drive whatever stands in
that list, and there is only one King Tide. She has eight forms, one for each
state of the works in bay 2 (``king_tide_works.py``). Drivables reads what a
car can do from its form, so a job done is a change of form and nothing else.
"""
from dataclasses import dataclass, field, replace
import io
from pathlib import Path

import numpy as np

from . import garage_fit, king_tide, king_tide_works as works
from .drivable_pickup import ADDON, AXES, CENTER, DRIVER_Z, HUBS, PLUGIN, Chassis, definition, node, rigged
from .king_tide import FRONT, REAR, X

NAME, TITLE, ID = 'kingtide', 'the King Tide', 0x848
IDS = tuple(ID + done for done in range(len(works.WORKS) + 1))
STEER = 24.                            # degrees at a walk
UP, DOWN = 5., 6.                      # how far a wheel moves in its arch
CHROME = b'textures\\effects\\Chrome_e.dds'


@dataclass(frozen=True)
class Supercar(Chassis):
    """Larger wheels at the back than at the front."""
    axles: dict = field(default_factory=lambda: king_tide.AXLES)

    def hubs(self):
        for end, axle in self.axles.items():
            for letter, side in (('L', 1), ('R', -1)):
                yield HUBS[end + letter], (axle.y, side * axle.track, axle.radius)


# Floor to doors, the deck behind the seats, the cabin, and the blower. The air above the hood stays air.
BOXES = (((-242, -97, 20), (242, 97, 74)), ((-240, -68, 74), (-52, 68, 94)), ((-52, -84, 74), (30, 84, 92)), ((112, -18, 74), (190, 18, 122)))
SPEC = Supercar(TITLE, 'The last supercar, and the last supercharger', FRONT.y, REAR.y, (FRONT.track, REAR.track), FRONT.radius,
                float(king_tide.SEAT[2] - DRIVER_Z), BOXES, mass=1500, open_cab=True, driver_side=X)


@dataclass(frozen=True)
class Job:
    """What one line of the sheet does to her: what she weighs then, what she can do, and where she is solid."""
    mass: int
    settings: dict
    boxes: tuple = ()


# Drivables multiplies speed by fBoostPower / fPower while the boost is on, never by more than fBoostRatioCap.
JOBS = {
    'blower': Job(1500, dict(fEngineTorque=860, fTopSpeed=3350, fBoostPower=.78, fFuelBase=1.6)),
    'tires': Job(1540, dict(fGripSoft=1.34, fGripHard=1.48)),
    'plates': Job(1620, dict(fHullHealth=5600)),
    'ram': Job(1700, dict(fHullHealth=6400, fCrashDamageMult=.012), (((230, -88, 14), (292, 88, 52)),)),
    'guns': Job(1750, {}, (((-134, 76, 86), (30, 100, 118)), ((-134, -100, 86), (30, -76, 118)))),
    'second blower': Job(1780, dict(fEngineTorque=1180, fTopSpeed=3700, fBoostPower=.9, fFuelBase=2.), (((112, -18, 122), (190, 18, 160)),)),
    'rockets': Job(1840, dict(fBoostPower=1.05, fBoostRatioCap=1.75, fBoostDrain=14, fBoostRecharge=12, fFuelCap=130),
                   (((-240, -72, 90), (-76, 72, 146)),)),
}


def specification(done):
    """Her wheels, her weight and her solid parts after the first ``done`` jobs."""
    jobs = [JOBS[name] for name in works.WORKS[:done]]
    if not jobs:
        return SPEC
    axles = works.SAND if 'tires' in works.WORKS[:done] else king_tide.AXLES
    return replace(SPEC, mass=jobs[-1].mass, boxes=BOXES + sum((job.boxes for job in jobs), ()), axles=axles,
                   tracks=tuple(axle.track for axle in axles.values()))


def shining(raw, nif):
    """The polished steel mirrors the game's own chrome sky. The paint is too old for that."""
    data, _ = nif.check(raw)
    for block in data.roots[0].tree():
        if type(block).__name__ != 'BSShaderPPLightingProperty':
            continue
        sheets = block.texture_set.textures
        if sheets[0].lower() == king_tide.STEEL.encode():
            block.shader_flags.sf_environment_mapping = 1
            block.environment_map_scale = .6
            sheets[4] = CHROME
    out = io.BytesIO()
    data.write(out)
    _, stable = nif.check(out.getvalue())
    if nif.check(stable)[1] != stable:
        raise ValueError('The King Tide lost its shine')
    return stable


def made(done=0):
    """Assemble and check the car after the first ``done`` jobs: its model and its bounds."""
    rig = works.assemble(king_tide.Donors(), done)
    loose = garage_fit.disconnected(garage_fit.surfaces(rig))
    if loose:
        raise ValueError(f'Unattached parts: {[part.label for part in loose]}')
    rubs = list(garage_fit.tire_clearance(rig, (-STEER, -STEER / 2, 0., STEER / 2, STEER), (-DOWN, 0., UP)))
    if rubs:
        raise ValueError(f'The tires rub: {rubs}')
    raw, bounds = rigged(rig, 'FCKingTide', specification(done))
    return shining(raw, rig.nif), bounds


def local_id(done):
    """What she is called in the pack's own files."""
    return NAME + (str(done) if done else '')


def settings(done=0):
    """The pickup's settings, with what makes this one the King Tide, and what the first ``done`` jobs made of her."""
    spec = specification(done)
    load = spec.mass / SPEC.mass
    own = dict(
        sClass='Supercar', sTagline='The last supercar in America, with the last supercharger. Nobody else has one.',
        sAudioProfile='drivables:hotrod', fHullHealth=3200, fFuelCap=100, fFuelBase=1.4, fCargoLimit=90,
        # A third more push than the Falcon Interceptor, and a taller wheel to put it down with.
        fEngineTorque=700, fTopSpeed=3100, fPower=.6, fFinalDrive=4.6, fGearRatio1=8.527, fGearRatio2=5.25, fGearRatio3=3.35,
        fGearRatio4=1.65, fReverseRatio=8.41, fEngineIdleRPM=900, fEngineRedlineRPM=6200, fShiftUpLightRPM=2900, fShiftUpFullRPM=5700,
        fShiftDownRPM=1900, fDiffLock=.8, bBoost=1, fBoostPower=.7, fBoostDrain=20, fBoostRecharge=10, fBoostResume=25, fBoostFov=8,
        # Brakes and grip for that speed. It sits low, so it leans little.
        fBrakeTorque=8800, fGripHard=1.42, fGripSoft=1.04, fGripMetal=1.2, fGripWood=1.1,
        fTireCornerStiffnessF=round(60000 * load), fTireCornerStiffnessR=round(68000 * load), fSteerLateralG=.62, fSteerHighSpeedG=.85, fSteerBlendEnd=27,
        SteerMax=STEER, SteerMin=1.4, fDynamicsCGHeight=36, fDynamicsInertiaScale=1.45,
        fRideFrequencyHz=2.4, fRideDampingRatio=.5, fProbeRearPosZ=REAR.radius)
    for name in works.WORKS[:done]:
        own.update(JOBS[name].settings)
    for axle, wheel in zip('FR', spec.axles.values()):
        sizes = dict(wheelRadiusUnit=wheel.radius, wheelHalfWidthUnit=wheel.width / 2, restLength=wheel.radius, WheelUp=-wheel.radius,
                     WheelTravelUp=UP, WheelTravelDown=DOWN, WheelBumpStart=UP - 1, springTravel=14, springCompression=UP, springDroop=DOWN,
                     springStiffness=spec.mass * 5.9, damperStiffness=spec.mass * .62)
        own.update({key + axle: round(value, 3) for key, value in sizes.items()})
    lines = definition(local_id(done), IDS[done], spec, spec.axles['Front'].width / 2).splitlines()
    old = dict(line.split('=', 1) for line in lines[1:])
    if own.keys() - old.keys() - {key for key in own if key.startswith('fBoost')} - {'fCrashDamageMult'}:
        raise ValueError('A setting that the other cars do not have')
    return '\n'.join([lines[0], *(f'{key}={value}' for key, value in (old | own).items())]) + '\n'


# What the garage's Customise page sells for her, as soon as the bench has made room for it. Drivables names a part after its file.
KIT = {
    'belts': ('guns', works.belts, 'KitMuzzle', (works.MUZZLE, 0, 0)),
    'reggie': ('rockets', works.launchers, 'KitCannon', (4, 0, 0)),
}
# The light gun and the rocket pod of Drivables' own vertibird.
ARMS = 'sGunWeapon=000B4A\nfGunInterval=0.07\nfGunCone=14\nsCannonWeapon=000BB2\nfCannonInterval=0.8\n'


def kit_settings():
    """Her sections for NewVegasDrivablesKits.ini, the only file in which Drivables looks for parts."""
    sections = []
    for done in range(len(IDS)):
        parts = [part for part, (job, *_) in KIT.items() if job in works.WORKS[:done]]
        if parts:
            sections.append(f'[{ADDON}:{local_id(done)}]\nsKit={NAME}\nsParts={",".join(parts)}\n{ARMS}')
    return '\n' + '\n'.join(sections)


def kit_part(part):
    """The model of a part, with a mouth on everything that turns: there the shots leave."""
    from pyffi.formats.nif import NifFormat as N
    _, fit, mouth, ahead = KIT[part]
    rig = works.kit(king_tide.Donors(), fit)

    def convert(mesh, offset):
        return replace(mesh, v=(mesh.v - offset) @ AXES, n=mesh.n @ AXES)

    turning = [(key, (at - CENTER) @ AXES, [convert(mesh, 0.) for mesh in group]) for key, (at, group) in rig.joints.items()]
    data, _ = rig.nif.check(rig.nif.static(f'FCKingTide{part.title()}', [convert(mesh, CENTER) for mesh in rig.fixed], nodes=turning))
    for child in data.roots[0].children:
        if child.name.startswith(b'KitSwivel'):
            child.add_child(node(N, mouth + child.name.decode()[-1], ahead))
    out = io.BytesIO()
    data.write(out)
    return rig.nif.check(out.getvalue())[1]


def build(folder, owner, forms):
    """All her forms, what ``made`` gives for each, and the parts for her guns into the pack. Gives the records and the settings for the pack's own files."""
    from .highway import emit
    from .records import P, rec, sub
    records, lines = b'', []
    for done, (number, (raw, bounds)) in enumerate(zip(IDS, forms, strict=True)):
        mesh = f'FCRoadCars\\{local_id(done)}.nif'
        (folder / 'meshes' / mesh).write_bytes(raw)
        print(local_id(done), f'{number:06X}', *bounds, len(raw), 'bytes', flush=True)
        records += rec('CONT', owner | number, sub('EDID', f'FCKingTide{done or ""}') + sub('OBND', P('<6h', *bounds)) + sub('FULL', 'King Tide') +
                       sub('MODL', mesh) + sub('SCRI', 0x01000E40) + sub('DATA', bytes(5)))
        lines.append(settings(done))
    parts = folder / 'meshes/drivables/kits' / NAME
    parts.mkdir(parents=True, exist_ok=True)
    for part in KIT:
        (parts / f'{part}.nif').write_bytes(kit_part(part))
    (folder / 'config/kits.ini').write_text(kit_settings(), encoding='ascii')
    rebuild = Path(__file__).with_name('bay') / 'Rebuild.txt'
    emit(folder / 'NVSE/user_defined_functions/FCRoadCars', rebuild.stem, rebuild.read_text(encoding='ascii'))
    return records, '\n'.join(lines)
