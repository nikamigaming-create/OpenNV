"""The gators at home: films the swamp and what lives there. They walk, swim, quarrel and hunt by themselves; only the camera is led.

python glades.py [names of shots]        while hold.py holds the game
"""
import sys
import time

from alive import sheet
from clip import Camera
from feet import FOLLOW
from game import said

LAND, WORLD, UNIT = 'HighWater.esp', 'HWGlades', 70
MOTHER, GATORS, LOG = '001427', ('001428', '001429', '00142A', '00142B'), '001425'
QUARREL = '00090A'


class Swamp(Camera):
    def find(self, form, name='rIt'): return f'let {name} := GetFormFromMod "{LAND}" "{form}"\n'

    def look(self, form, start, end, seconds, high=60):
        """From one place to another in metres, with the eye on one of them."""
        self.do(self.find(form) + 'player.AuxVarSetRef "*HWEyeAt" rIt')
        self.eye(start, end, seconds, high=high)
        time.sleep(.7)

    def shoot(self, name, seconds, during=lambda: None):
        self.film(f'swamp-{name}', seconds)
        during()
        self.tape.communicate()
        sheet(f'swamp-{name}', seconds)

    def where(self, form):
        return [round(float(self.game.answer(self.find(form) + f'SetFunctionValue (rIt.GetPos {axis})', 'ref rIt')) / UNIT, 1) for axis in 'XYZ']

    def act(self, form, movement): self.do(self.find(form) + self.find(movement, 'rMod') + 'rIt.PlayIdle rMod')
    def calm(self, form, much=0): self.do(self.find(form) + f'rIt.SetAV Aggression {much}\nrIt.StopCombat')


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


SHOTS = {f.__name__: f for f in (wide, stand, mother, swims, hunts)}


def main(names=tuple(SHOTS)):
    c = Swamp()
    said('in the swamp', c.game.move(WORLD, 0, -36 * UNIT, 100))
    c.do('SetGlobalValue TimeScale 1\nplayer.SetAV Speedmult 100')
    for line in ('tgm', 'tcl', 'tm'): c.game.console(line)
    c.do('ToggleFirstPerson 1\nlet rStart := CompileScript "HighWaterTrial/Film.txt"\nSetGameMainLoopCallback rStart 1 1 3')
    for form in (MOTHER, *GATORS): c.calm(form)
    time.sleep(3)
    said('gators', [c.where(form) for form in (MOTHER, *GATORS)])
    for name in names:
        SHOTS[name](c)
        said('frames a second', c.game.state().get('fps'))
    c.game.console('tcl'), c.game.console('tm')


if __name__ == '__main__': main(sys.argv[1:] or tuple(SHOTS))
