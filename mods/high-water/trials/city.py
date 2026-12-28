"""The gators in the flooded street, at night under the pink sign. They come out of the water by themselves and hunt; only the camera is led.

python city.py [names of shots]        while hold.py holds the game
"""
import sys
import time

from clip import NIGHT, SIGN, knight
from feet import FOLLOW
from game import said
from wild import UNIT, Wild

WORLD, GATORS = 'HWMiami', ('000A16', '000A17', '000A18', '000A19')
MARK = '"*HWMate" rIt 0'                   # the name that the knight is kept under
MATE = 'let rTo := player.AuxVarGetRef "*HWMate" 0\n'


def climbs(c):
    """The first comes up the fallen slab, towards the camera on the walkway."""
    form = GATORS[0]
    c.do(c.find(form) + f'let rMod := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrIt.AddScriptPackage rMod')
    c.look(form, (-10.6, 38.6, 3.0), (-11.6, 36.6, 2.6), 9, 45)
    c.shoot('climbs', 9)
    c.do(c.find(form) + 'rIt.RemoveScriptPackage')


def walks(c):
    """From the side, with the sign behind it."""
    form = GATORS[0]
    c.do(c.find(form) + f'rIt.SetPosEx {-8 * UNIT} {38 * UNIT} {1.7 * UNIT}\nrIt.SetAngleEx 0 0 100\nlet rMod := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrIt.AddScriptPackage rMod')
    c.look(form, (4.5, 42.5, 2.6), (9.5, 41.5, 2.4), 9, 60)
    c.shoot('walks', 9)
    c.do(c.find(form) + 'rIt.RemoveScriptPackage')


def attacks(c):
    """Two of them against a knight on the walkway."""
    knight(c, MARK)
    c.do(MATE + f'rTo.SetPosEx {2 * UNIT} {38.4 * UNIT} {1.7 * UNIT}\nrTo.SetAV Health 900')
    for form, x in zip(GATORS[1:3], (-8, 9)): c.do(c.find(form) + f'rIt.SetPosEx {x * UNIT} {38.4 * UNIT} {1.7 * UNIT}')
    c.look(GATORS[1], (-1., 44.5, 3.0), (3., 45., 2.6), 12, 60)
    c.shoot('attacks', 12, lambda: [c.do(c.find(form) + MATE + 'rIt.SetAV Aggression 2\nrIt.StartCombat rTo\nrTo.SetRestrained 0\nrTo.StartCombat rIt') for form in GATORS[1:3]])
    for form in GATORS[1:3]: c.calm(form)


SHOTS = {f.__name__: f for f in (climbs, walks, attacks)}


def main(names=tuple(SHOTS)):
    c = Wild('city')
    c.do('player.AuxVarSetFlt "*HWBeat" 8')                                # the story keeps still
    c.arrive(WORLD, 0, -4200, 60)
    c.do(c.find(NIGHT, "rMod") + "ForceWeather rMod 1")
    for n in SIGN: c.do(c.find(f'{0xa00 + n:06X}') + 'rIt.Enable 0')
    for form in GATORS: c.do(c.find(form) + 'rIt.Enable 0'), c.calm(form)
    time.sleep(3)
    said('gators', [c.where(form) for form in GATORS])
    c.shots(SHOTS, names)
    c.leave()


if __name__ == '__main__': main(sys.argv[1:] or tuple(SHOTS))
