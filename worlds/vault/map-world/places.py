"""The leaving places in the lands of others: a truck, a driver, a chair and our sign beside a gas station that is already there.

Nothing of the game's own cells is changed, so any order of mods does. A script sets the things out the first time the player comes near: the
driver, who waits by the stop, walks in from there, and the scenery is made on the spot, since the game does not carry scenery from place to place.
"""
import struct
from math import radians
from wastes.crosscountry.records import rec, sub

P, OWN = struct.pack, 1 << 24
STATION = ('FalloutNV.esm', 0x109040, (-75242, 4076, 8802))             # the door of the old gas station in Goodsprings, from which everything is measured
# file and number of what it is, its size, where it stands in the Mojave, and its turn. Dot, who drives, comes from folk.py.
GOODSPRINGS = [('FalloutNV.esm', 0x0CE9A6, 1., (-74650, 3640, 8815), 90), ('OpenNV.esp', 0xD11, .5, (-74320, 3800, 8760), 90), ('FalloutNV.esm', 0x153553, 1., (-74760, 3800, 8794), 20)]
MARK, MARK_AT, DRIVER = 0xB24, ((-74432, 4028, 8779), 292), (0xE15, (-74552, 4076, 8774), 112)

def waiting():
    """The mark a ride ends at, as it waits by the stop."""
    return rec('REFR', OWN | MARK, sub('NAME', P('<I', 0x3B)) + sub('DATA', P('<6f', -3000, 0, -600, 0, 0, 0)), 0x400)

def script():
    """Sets everything out where it belongs."""
    file, door, zero = STATION; signed = lambda v: str(v) if v >= 0 else f'(0 - {-v})'; lines = []
    for number, at, turn in ((MARK, *MARK_AT), DRIVER):
        lines += [f'let rThing := GetFormFromMod "OpenNV.esp" "{number:06X}"', 'rThing.Enable', 'rThing.MoveTo rDoor ' + ' '.join(signed(a - z) for a, z in zip(at, zero)), f'rThing.SetAngle Z {turn}']
    lines += ['if iExisting', '    player.AuxVarSetFlt "_FCPlaces" 1', '    return', 'endif']
    for source, number, size, at, turn in GOODSPRINGS:
        lines += [f'let rBase := GetFormFromMod "{source}" "{number:06X}"', 'let rThing := rDoor.PlaceAtMe rBase 1'] + [f'rThing.SetPos {axis} {signed(k)}' for axis, k in zip('XYZ', at)] + [f'rThing.SetAngle Z {turn}'] + ([f'rThing.SetScale {size}'] if size != 1 else []) + ['rThing.Disable', 'rThing.Enable']
    lines += ['player.AuxVarSetFlt "_FCPlaces" 1']
    return f'''; Written by map-world/places.py: sets out our truck, sign and driver beside the pumps in Goodsprings.
ref rDoor
ref rThing
ref rBase
int iExisting
begin function {{}}
\tif player.AuxVarGetFlt "_FCPlaces"
\t\treturn
\tendif
\tlet rDoor := GetFormFromMod "{file}" "{door:06X}"
\tlet rThing := GetFormFromMod "OpenNV.esp" "{MARK:06X}"
\t; Earlier saves only kept a temporary flag. Correct the arrival and
\t; driver poses, retaining the decorations already placed at the pumps.
\tif eval (rThing.GetParentWorldspace) == (rDoor.GetParentWorldspace) && (rThing.GetDistance rDoor) < 1000
\t\tlet iExisting := 1
\tendif
''' + ''.join(f'\t{line}\n' for line in lines) + 'end\n'
