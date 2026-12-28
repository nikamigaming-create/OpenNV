"""The leaving places in the lands of others: a truck, a driver, a chair and our sign beside a gas station that is already there.

Nothing of the game's own cells is changed. The things wait under the ground of the stop and are set out by a script, so any order of mods does.
"""
import struct
from math import radians
from wastes.crosscountry.records import rec, sub

P, OWN = struct.pack, 1 << 24
TRUCK, LAWN, SIGN, MARK = 0x0CE9A6, 0x153553, OWN | 0xD11, 0x3B
STATION = ('FalloutNV.esm', 0x109040, (-75242, 4076, 8802))             # the door of the old gas station in Goodsprings, from which everything is measured
# number here, what it is, its size, where it stands in the Mojave, and its turn. Dot, who drives, comes from folk.py.
GOODSPRINGS = [(0xB20, TRUCK, 1., (-74650, 3640, 8815), 90), (0xB21, SIGN, .5, (-74320, 3800, 8760), 90), (0xB22, LAWN, 1., (-74760, 3800, 8794), 20), (0xB24, MARK, 1., (-74480, 3900, 8772), 200)]
DRIVER = (0xE15, (-74600, 3800, 8772), 40)

def waiting():
    """The things as they wait, far under the ground of the stop. Switched on: the game does not move scenery that is off."""
    return b''.join(rec('REFR', OWN | number, sub('NAME', P('<I', base)) + (sub('XSCL', P('<f', size)) if size != 1 else b'') + sub('DATA', P('<6f', -3000, 300 * k, -600, 0, 0, radians(turn))), 0x400) for k, (number, base, size, _, turn) in enumerate(GOODSPRINGS))

def script():
    """Sets everything out where it belongs."""
    file, door, zero = STATION; signed = lambda v: str(v) if v >= 0 else f'(0 - {-v})'; lines = []
    for number, at, turn in [(k[0], k[3], k[4]) for k in GOODSPRINGS] + [DRIVER]:
        lines += [f'let rThing := GetFormFromMod "OpenNV.esp" "{number:06X}"', 'rThing.Enable', 'rThing.MoveTo rDoor ' + ' '.join(signed(a - z) for a, z in zip(at, zero)), f'rThing.SetAngle Z {turn}']
    return f'''; Written by map-world/places.py: sets out our truck, sign and driver beside the pumps in Goodsprings.
ref rDoor
ref rThing
begin function {{}}
\tlet rDoor := GetFormFromMod "{file}" "{door:06X}"
''' + ''.join(f'\t{line}\n' for line in lines) + 'end\n'
