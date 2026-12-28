"""Does an animal live in the game? It waits, does its own acts, walks up to somebody, and fights, all by its own movements and will.
No script moves it. Films each part and says how far its bones went.

python alive.py [gator|pelican|flamingo]        while hold.py holds the game
"""
import subprocess
import sys
import time

import numpy as np

from clip import HERE, Camera
from feet import FOLLOW
from game import SCRATCH, said, the
from hold import ON_DECK
from squad_orders import WORLD_MOD
from water_world import GECKO

# The form of each animal, its acts with their seconds, the bone to watch, how high to look and how far away to stand (units).
LIVES = {'gator': (0x840, (('deathroll', 8, 2.4), ('quarrel', 10, 3.6)), 'Bip01 Head 2', 62, 420),
         'pelican': (0x850, (('gulp', 12, 3.8), ('snatch', 11, .9), ('fly', 10, 2.)), 'Bip01 Head', 80, 330),
         'flamingo': (0x860, (('lookup', 8, 3.), ('quarrel', 9, 3.6)), 'Bip01 Head', 170, 620)}
X, Y, Z = ON_DECK
FORM = '{:06X}'.format


class Life:
    def __init__(self, animal):
        self.form, self.acts, self.bone, self.high, self.far = LIVES[animal]
        self.animal, self.camera = animal, Camera()
        self.game = self.camera.game

    def put(self, form, x, y, way, name):
        """Somebody new on the deck, who leaves everybody alone. Gives the line that finds them as ``name``."""
        here = f'let {name} := {the(self.game.place(f"GetFormFromMod {chr(34)}{WORLD_MOD}{chr(34)} {chr(34)}{FORM(form & 0xffffff)}{chr(34)}"))}\n'
        self.camera.do(here + f'{name}.SetAV Aggression 0\n{name}.SetPosEx {x} {y} {Z}\n{name}.SetAngleEx 0 0 {way}')
        return here

    def look(self, at, start, end=None, seconds=1.):
        """The camera goes from one place to another, in units, and looks at somebody."""
        self.camera.do(at + 'player.AuxVarSetRef "*HWEyeAt" rIt')
        self.camera.eye(np.divide(start, 70), np.divide(end or start, 70), seconds, high=self.high)
        time.sleep(1)

    def bones(self, seconds):
        """How far the watched bone travels while the animal stays where it is, in units."""
        end, places = time.time() + seconds, []
        while time.time() < end:
            axes = ''.join(f'let fA := aAt[{n}]\nlet sAll := sAll + $fA + " "\n' for n in range(3))
            places.append([float(v) for v in self.game.answer(self.it + f'let sAll := ""\nlet aAt := rIt.GetNifBlockTranslation "{self.bone}" 1 0\n{axes}SetFunctionValue sAll', 'ref rIt\nfloat fA\narray_var aAt\nstring_var sAll').split()[:3]])
        return f'{np.ptp(places, axis=0).max():.0f} units in {len(places)} looks'

    def film(self, name, seconds, during=lambda: None):
        name = f'{self.animal}-{name}'
        self.camera.film(name, seconds)
        during()
        self.camera.tape.communicate()
        sheet(name, seconds)

    def main(self):
        x, y = X, Y
        self.it = self.put(self.form, x, y, 200, 'rIt')
        self.look(self.it, (x - self.far, y - self.far * .8, Z + self.high * 1.7), (x + self.far * .3, y - self.far * 1.1, Z + self.high * 1.3), 7)
        self.film('waits', 6, lambda: said('waiting', self.bones(3)))
        for act, form, seconds in self.acts:
            self.look(self.it, (x - self.far * .8, y - self.far, Z + 100))
            play = f'let rMod := GetFormFromMod "{WORLD_MOD}" "{FORM(self.form + form)}"\nrIt.PlayIdle rMod'
            self.film(act, seconds + 1, lambda: (self.camera.do(self.it + play), said(act, self.bones(seconds - .4))))
        # It walks up to the camera because it follows the player, who holds it.
        self.look(self.it, (x - 200, y - 1500, Z + 70))
        self.camera.do(self.it + f'let rMod := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrIt.AddScriptPackage rMod')
        time.sleep(1)
        self.film('walks', 9)
        self.camera.do(self.it + f'rIt.RemoveScriptPackage\nrIt.SetPosEx {x} {y - 700} {Z}')
        # A living enemy, and the camera at the side.
        foes = [self.put(GECKO, x + aside, y + 500, 180, 'rTo') for aside in (-90, 120)]
        for foe in foes: self.camera.do(foe + 'rTo.SetAV Health 400\nrTo.SetActorFullName "Foe"')
        self.look(self.it, (x + 620, y - 250, Z + 130), (x + 480, y + 200, Z + 90), 12)
        self.film('fights', 13, lambda: [self.camera.do(self.it + foe + 'rIt.SetAV Aggression 2\nrTo.SetAV Aggression 2\nrIt.StartCombat rTo\nrTo.StartCombat rIt') for foe in foes])
        self.camera.do(self.it + 'player.AuxVarErase "*HWEyeAt"\nplayer.AuxVarSetFlt "*HWEyeLasts" 0\nrIt.Disable 0\nrIt.MarkForDelete')
        for foe in foes: self.camera.do(foe + 'rTo.Disable 0\nrTo.MarkForDelete')


def sheet(name, seconds):
    """Twelve moments of a film on one picture."""
    said(name, subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(HERE / f'{name}.mp4'), '-vf', f'fps={12 / seconds:.3f},scale=640:-1,tile=4x3', '-frames:v', '1', str(HERE / f'{name}.jpg')], capture_output=True, text=True).stderr or 'filmed')


def main(animals=('gator',)):
    game = Camera().game
    said('back on the deck', game.move('HWTrial', *ON_DECK))
    for line in ('tgm', 'tcl', 'tm'): game.console(line)
    Camera().do('SetGlobalValue TimeScale 1\nToggleFirstPerson 1\nlet rStart := CompileScript "HighWaterTrial/Film.txt"\nSetGameMainLoopCallback rStart 1 1 3')
    for animal in animals: Life(animal).main()
    game.console('tcl'), game.console('tm')


if __name__ == '__main__': main(sys.argv[1:] or ('gator',))
