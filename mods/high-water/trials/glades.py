"""The gators at home: films the swamp and what lives there. They walk, swim, quarrel and hunt by themselves; only the camera is led.

python glades.py [names of shots]        while hold.py holds the game
"""
import sys
import time

from feet import FOLLOW
from game import said
from wild import UNIT, Wild

WORLD = 'HWGlades'
MOTHER, GATORS, LOG = '001427', ('001428', '001429', '00142A', '00142B'), '001425'
QUARREL = '00090A'
SKINNERS = '00142E', '00142F', '001430'     # those at the fire; the fourth keeps watch at the stand


def wide(c):
    """Over the water towards the nest."""
    c.look(LOG, (-9., -36., 2.4), (-5., -17., 1.7), 9, 130)
    c.shoot('wide', 9)


def stand(c):
    """The boat stand and the lantern."""
    c.look('001423', (8., -31., 1.5), (15., -27., 1.6), 8, 190)
    c.shoot('stand', 7)


def mother(c):
    """She lies by her eggs, and her heads quarrel."""
    x, y, _ = c.where(MOTHER)
    c.look(MOTHER, (x - 3.6, y - 5.6, 1.9), (x + 1.8, y - 5.4, 1.7), 8, 85)
    c.shoot('mother', 8, lambda: (time.sleep(1), c.act(MOTHER, QUARREL)))


def swims(c):
    """One comes through the channel after the camera."""
    form = GATORS[2]
    c.do(c.find(form) + f'rIt.SetPosEx {-10 * UNIT} {-9 * UNIT} -30\nlet rMod := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrIt.AddScriptPackage rMod')
    c.look(form, (6., -32., .9), (3., -38., 1.0), 9, 30)
    time.sleep(2)
    c.shoot('swims', 9)
    c.do(c.find(form) + 'rIt.RemoveScriptPackage')


def hunts(c):
    """It has seen the camera."""
    form = GATORS[0]
    x, y, _ = c.where(form)
    c.look(form, (x + 1., y - 9., 1.8), (x + 5., y - 15., 1.6), 6, 60)
    c.shoot('hunts', 9, lambda: c.do(c.find(form) + 'rIt.SetAV Aggression 2\nrIt.StartCombat player'))
    c.calm(form)


def camp(c):
    """The skinners round their fire. One of the gators has smelled them."""
    form = GATORS[3]
    c.look(SKINNERS[0], (20.6, -40.2, 1.9), (22.4, -39.4, 1.7), 6, 70)
    c.shoot('camp', 6)
    c.do(c.find(form) + f'rIt.SetPosEx {18 * UNIT} {-29 * UNIT} 20')
    c.look(form, (21.2, -40.4, 2.2), (25.4, -41.2, 1.8), 16, 50)
    c.shoot('attack', 16, lambda: [c.do(c.find(form) + c.find(who, 'rTo') + 'rIt.SetAV Aggression 2\nrIt.StartCombat rTo\nrTo.StartCombat rIt') for who in SKINNERS])
    said('left standing', [c.game.answer(c.find(who) + 'SetFunctionValue (rIt.GetDead)', 'ref rIt') for who in (*SKINNERS, form)])


SHOTS = {f.__name__: f for f in (wide, stand, mother, camp, swims, hunts)}


def main(names=tuple(SHOTS)):
    c = Wild('swamp')
    c.arrive(WORLD, 0, -36 * UNIT, 100)
    for form in (MOTHER, *GATORS, *SKINNERS): c.calm(form)                 # nobody minds the camera
    time.sleep(3)
    said('gators', [c.where(form) for form in (MOTHER, *GATORS)])
    c.shots(SHOTS, names)
    c.leave()


if __name__ == '__main__': main(sys.argv[1:] or tuple(SHOTS))
