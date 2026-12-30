"""The animals in the flooded street, at night under the pink sign. They hunt, steal and stare by themselves; only the camera is led.

python city.py [names of shots]        while hold.py holds the game
"""
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1] / part) for part in ('.', 'things')]
import deco
from clip import NIGHT, SIGN, soldier
from feet import FOLLOW
from game import said
from wild import UNIT, Wild

WORLD, GATORS = 'HWMiami', ('000A16', '000A17', '000A18', '000A19')
THIEF, PERCH, GULP, SNATCH, FLIGHT = '000A12', '000A14', '00091C', '00091B', dict(Leave='000918', Arrive='000919', Fly='00091A')
EYES, FLOCK, LOOKUP, QUARREL = [f'{n:06X}' for n in range(0xa1a, 0xa20)], [f'{n:06X}' for n in range(0xa20, 0xa3e)], '000928', '000929'
MARK = '"_HWMate" rIt 0'                   # the name that the soldier is kept under
MATE = 'let rTo := player.AuxVarGetRef "_HWMate" 0\n'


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
    """Two of them against a soldier on the walkway."""
    soldier(c, MARK)
    c.do(MATE + f'rTo.SetPosEx {2 * UNIT} {38.4 * UNIT} {1.7 * UNIT}\nrTo.SetAV Health 900')
    for form, x in zip(GATORS[1:3], (-8, 9)): c.do(c.find(form) + f'rIt.SetPosEx {x * UNIT} {38.4 * UNIT} {1.7 * UNIT}')
    c.look(GATORS[1], (-1., 44.5, 3.0), (3., 45., 2.6), 12, 60)
    c.shoot('attacks', 12, lambda: [c.do(c.find(form) + MATE + 'rIt.SetAV Aggression 2\nrIt.StartCombat rTo\nrTo.SetRestrained 0\nrTo.StartCombat rIt') for form in GATORS[1:3]])
    for form in GATORS[1:3]: c.calm(form)


def gulps(c):
    """The thief on the pool roof, beside the sign: it swallows, looks about, and snaps at what is not there."""
    c.do(c.find(THIEF) + 'rIt.Enable 0\nrIt.SetRestrained 1'), c.calm(THIEF)
    time.sleep(2)
    x, y, z = c.where(THIEF)
    c.look(THIEF, (x + 3.4, y - 3.2, z + 1.5), (x + 4.2, y - .6, z + 1.1), 9, 75)
    c.shoot('gulps', 9, lambda: (time.sleep(.5), c.act(THIEF, GULP), time.sleep(4.6), c.act(THIEF, SNATCH)))


def flies(c):
    """It jumps off the pool roof and lands on the house across the street."""
    keeps = ''.join(c.find(form, 'rMod') + f'rIt.AuxVarSetRef "*HW{name}" rMod\n' for name, form in FLIGHT.items())
    c.do(c.find(THIEF) + 'rIt.Enable 0\n' + keeps + 'let rMod := CompileScript "HighWater/Fly.txt"\nSetGameMainLoopCallback rMod 1 1 3')
    c.look(THIEF, (2., 21., 4.6), (8., 24., 7.8), 9, 60)
    c.shoot('flies', 9, lambda: (time.sleep(.8), c.do(c.find(THIEF) + c.find(PERCH, 'rTo') + 'let rMod := CompileScript "HighWater/FlyStart.txt"\nCall rMod rIt rTo')))
    c.do('player.AuxVarErase "*HWBird"\nlet rMod := CompileScript "HighWater/Fly.txt"\nSetGameMainLoopCallback rMod 0')


def stares(c):
    """Thirty flamingos in the mist behind the street. One after the other looks up."""
    for form in (*EYES, *FLOCK): c.do(c.find(form) + 'rIt.Enable 0')
    for form in FLOCK: c.calm(form)
    time.sleep(3)
    c.look(FLOCK[0], (13., 56., 1.5), (6.5, 62., 1.2), 13, 130)
    c.shoot('stares', 13, lambda: [(time.sleep(.9), c.act(form, LOOKUP if n % 3 else QUARREL)) for n, form in enumerate(FLOCK[:9])])
    c.look(FLOCK[0], (3.2, 63.5, .9), (8., 64.5, .7), 8, 60)
    c.shoot('feet', 8, lambda: c.do(c.find(FLOCK[0]) + f'let rMod := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrIt.AddScriptPackage rMod'))


def standing(name):
    """The form of the first thing of this name in the town."""
    return f'{0x2480 + [n for n, *_ in deco.standing()].index(name):06X}'


def arrives(c):
    """In from the open sea, under the road sign, towards the pink light."""
    c.glide((3., -104.))
    c.look('000A06', (3., -101., 2.1), (2., -52., 2.3), 15, 240)
    c.shoot('arrives', 15)


def bus(c):
    """The bus with its deck chair; behind it the hotels."""
    c.glide((8., -70.))
    c.look(standing('Bus'), (8., -69., 1.9), (18.5, -70., 1.7), 9, 90)
    c.shoot('bus', 9)


def paradise(c):
    """The torn corner of the Paradise, where somebody has hung up the washing."""
    c.glide((-36., -16.))
    c.look(standing('Paradise'), (-37., -20., 3.2), (-40., -8., 5.2), 11, 420)
    c.shoot('paradise', 11)


def wheel(c):
    """The big wheel in the empty water."""
    c.glide((-92., -48.))
    c.look(standing('Wheel'), (-90., -44., 1.7), (-86., -20., 2.4), 11, 560)
    c.shoot('wheel', 11)


SHOTS = {f.__name__: f for f in (arrives, bus, paradise, wheel, climbs, walks, attacks, gulps, flies, stares)}


def main(names=tuple(SHOTS)):
    c = Wild('city')
    c.do('player.AuxVarSetFlt "_HWBeat" 8')                                # the story keeps still
    c.arrive(WORLD, 0, -4200, 60)
    c.do(c.find(NIGHT, "rMod") + "ForceWeather rMod 1")
    for n in SIGN: c.do(c.find(f'{0xa00 + n:06X}') + 'rIt.Enable 0')
    for form in GATORS: c.do(c.find(form) + 'rIt.Enable 0'), c.calm(form)
    time.sleep(3)
    said('gators', [c.where(form) for form in GATORS])
    c.shots(SHOTS, names)


if __name__ == '__main__': main(sys.argv[1:] or tuple(SHOTS))
