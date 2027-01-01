"""The King Tide as a car of New Vegas Drivables, faster than every other one on the road.

It is not in ``drivable_pickup.CARS``: the raiders drive whatever stands in
that list, and there is only one King Tide.
"""
from dataclasses import dataclass
import io

from . import garage_fit, king_tide
from .drivable_pickup import DRIVER_Z, HUBS, PLUGIN, Chassis, definition, rigged
from .king_tide import FRONT, REAR, X

NAME, TITLE, ID = 'kingtide', 'the King Tide', 0x848
STEER = 24.                            # degrees at a walk
UP, DOWN = 5., 6.                      # how far a wheel moves in its arch
CHROME = b'textures\\effects\\Chrome_e.dds'
SHINE = {king_tide.coat(name).encode(): king_tide.coat(name, '_m').encode() for name, _ in king_tide.COATS.values()}


@dataclass(frozen=True)
class Supercar(Chassis):
    """Larger wheels at the back than at the front."""
    def hubs(self):
        for end, axle in king_tide.AXLES.items():
            for letter, side in (('L', 1), ('R', -1)):
                yield HUBS[end + letter], (axle.y, side * axle.track, axle.radius)


# Floor to doors, the deck behind the seats, the cabin, and the blower. The air above the hood stays air.
BOXES = (((-242, -97, 20), (242, 97, 74)), ((-240, -68, 74), (-52, 68, 94)), ((-52, -84, 74), (30, 84, 92)), ((112, -18, 74), (190, 18, 122)))
SPEC = Supercar(TITLE, 'The last supercar, and the last supercharger', FRONT.y, REAR.y, (FRONT.track, REAR.track), FRONT.radius,
                float(king_tide.SEAT[2] - DRIVER_Z), BOXES, mass=1500, open_cab=True, driver_side=X)


def shining(raw, nif):
    """Chrome and paint mirror the game's own chrome sky, each as much as its mask says."""
    data, _ = nif.check(raw)
    for block in data.roots[0].tree():
        if type(block).__name__ != 'BSShaderPPLightingProperty':
            continue
        sheets = block.texture_set.textures
        if sheets[0] in SHINE:
            block.shader_flags.sf_environment_mapping = 1
            block.environment_map_scale = 1.
            sheets[4], sheets[5] = CHROME, SHINE[sheets[0]]
    out = io.BytesIO()
    data.write(out)
    _, stable = nif.check(out.getvalue())
    if nif.check(stable)[1] != stable:
        raise ValueError('The King Tide lost its shine')
    return stable


def made():
    """Assemble and check the car: its model and its bounds."""
    rig = king_tide.assemble(king_tide.Donors())
    loose = garage_fit.disconnected(garage_fit.surfaces(rig))
    if loose:
        raise ValueError(f'Unattached parts: {[part.label for part in loose]}')
    rubs = list(garage_fit.tire_clearance(rig, (-STEER, -STEER / 2, 0., STEER / 2, STEER), (-DOWN, 0., UP)))
    if rubs:
        raise ValueError(f'The tires rub: {rubs}')
    raw, bounds = rigged(rig, 'FCKingTide', SPEC)
    return shining(raw, rig.nif), bounds


def settings():
    """The pickup's settings, with what makes this one the King Tide."""
    own = dict(
        sClass='Supercar', sTagline='The last supercar in America, with the last supercharger. Nobody else has one.',
        sAudioProfile='drivables:hotrod', fHullHealth=3200, fFuelCap=100, fFuelBase=1.4, fCargoLimit=90,
        # A third more push than the Falcon Interceptor, and a taller wheel to put it down with.
        fEngineTorque=700, fTopSpeed=3100, fPower=.6, fFinalDrive=4.6, fGearRatio1=8.527, fGearRatio2=5.25, fGearRatio3=3.35,
        fGearRatio4=1.65, fReverseRatio=8.41, fEngineIdleRPM=900, fEngineRedlineRPM=6200, fShiftUpLightRPM=2900, fShiftUpFullRPM=5700,
        fShiftDownRPM=1900, fDiffLock=.8, bBoost=1, fBoostPower=.7, fBoostDrain=20, fBoostRecharge=10, fBoostResume=25, fBoostFov=8,
        # Brakes and grip for that speed. It sits low, so it leans little.
        fBrakeTorque=8800, fGripHard=1.42, fGripSoft=1.04, fGripMetal=1.2, fGripWood=1.1,
        fTireCornerStiffnessF=60000, fTireCornerStiffnessR=68000, fSteerLateralG=.62, fSteerHighSpeedG=.85, fSteerBlendEnd=27,
        SteerMax=STEER, SteerMin=1.4, fDynamicsCGHeight=36, fDynamicsInertiaScale=1.45,
        fRideFrequencyHz=2.4, fRideDampingRatio=.5, fProbeRearPosZ=REAR.radius)
    for axle, wheel in zip('FR', (FRONT, REAR)):
        sizes = dict(wheelRadiusUnit=wheel.radius, wheelHalfWidthUnit=wheel.width / 2, restLength=wheel.radius, WheelUp=-wheel.radius,
                     WheelTravelUp=UP, WheelTravelDown=DOWN, WheelBumpStart=UP - 1, springTravel=14, springCompression=UP, springDroop=DOWN,
                     springStiffness=SPEC.mass * 5.9, damperStiffness=SPEC.mass * .62)
        own.update({key + axle: round(value, 3) for key, value in sizes.items()})
    lines = definition(NAME, ID, SPEC, FRONT.width / 2).splitlines()
    old = dict(line.split('=', 1) for line in lines[1:])
    if own.keys() - old.keys() - {key for key in own if key.startswith('fBoost')}:
        raise ValueError('A setting that the other cars do not have')
    return '\n'.join([lines[0], *(f'{key}={value}' for key, value in (old | own).items())]) + '\n'


def build(folder, owner):
    """The car's model and paint into the pack, and its record and settings for the pack's own files."""
    from .records import P, rec, sub
    raw, bounds = made()
    mesh = f'FCRoadCars\\{NAME}.nif'
    (folder / 'meshes' / mesh).write_bytes(raw)
    king_tide.coats(folder)
    print(NAME, f'{ID:06X}', *bounds, len(raw), 'bytes', flush=True)
    return rec('CONT', owner | ID, sub('EDID', 'FCKingTide') + sub('OBND', P('<6h', *bounds)) + sub('FULL', 'King Tide') +
               sub('MODL', mesh) + sub('SCRI', 0x01000E40) + sub('DATA', bytes(5))), settings()
