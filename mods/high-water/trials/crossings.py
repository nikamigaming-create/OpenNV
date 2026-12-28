"""Can a pelican fly from roof to roof? Twenty crossings between three roofs of different height, each one measured.

python crossings.py [crossings]        while hold.py holds the game
"""
import math
import sys
import time

from first_look import said
from game import SCRATCH, Game
from squad_orders import WORLD_MOD
from water_world import ROOFS

PELICAN, ACTS, MARKER = '000850', dict(Leave='000858', Arrive='000859', Fly='00085A'), '00000034'       # an XMarkerHeading of the game
SLOWEST, NEAR = 14, 40                                                 # seconds for one crossing; units from the middle of its goal
MINDED = 1.5                                                           # seconds it is left alone on every roof


class Bird:
    def __init__(self, game):
        self.game = game
        self.roofs = [((f.west + f.east) / 2, (f.south + f.north) / 2, f.height) for f in ROOFS.values()]
        x, y, z = self.roofs[0]
        game.run(f'player.SetPosEx {x} {y - 500} {z + 10}')
        time.sleep(2)
        self.goals = [game.answer(f'let r := player.PlaceAtMe (GetForm "{MARKER}")\nr.SetPosEx {x} {y} {z}\nSetFunctionValue r', 'ref r').split()[1] for x, y, z in self.roofs]
        self.bird = game.answer(f'let r := player.PlaceAtMe (GetFormFromMod "{WORLD_MOD}" "{PELICAN}") 1 300\nSetFunctionValue r', 'ref r').split()[1]
        time.sleep(2)
        for act, form in ACTS.items(): game.run(f'let r := GetForm "{self.bird}"\nlet a := GetFormFromMod "{WORLD_MOD}" "{form}"\nr.AuxVarSetRef "*HW{act}" a', 'ref r\nref a')
        game.run('let f := CompileScript "HighWater/Fly.txt"\nSetGameMainLoopCallback f 1 1 3', 'ref f')

    def value(self, what): return float(self.game.answer(f'let r := GetForm "{self.bird}"\nSetFunctionValue (r.{what})', 'ref r'))
    def place(self): return tuple(self.value(f'GetPos {a}') for a in 'XYZ')

    def cross(self, goal):
        """Gives the seconds it took, how far from its goal it stands after a while, and the highest place on the way."""
        self.game.run(f'let r := GetForm "{self.bird}"\nlet g := GetForm "{self.goals[goal]}"\nlet f := CompileScript "HighWater/FlyStart.txt"\nCall f r g', 'ref r\nref g\nref f')
        start, top = time.time(), 0
        while time.time() - start < SLOWEST and (self.value('AuxVarGetFlt "*HWPhase"') or time.time() - start < .5): top = max(top, self.place()[2])
        took = time.time() - start
        time.sleep(MINDED)
        return took, math.dist(self.place(), self.roofs[goal]), top


if __name__ == '__main__':
    game, good = Game([], [], 0), 0
    bird, many = Bird(game), int(sys.argv[1]) if len(sys.argv) > 1 else 20
    said('bird', bird.place())
    for n in range(many):
        goal = (n + 1) % 3 if n % 4 else (n + 2) % 3
        took, off, top = bird.cross(goal)
        good += off < NEAR and took < SLOWEST
        print(f'{n + 1}: to roof {goal}, {took:.1f} s, {off:.0f} units off, highest {top:.0f}', flush=True)
        if n in (1, 4): game.picture(SCRATCH / f'look/crossing{n}.jpg')
    said('landed', f'{good} of {many}')
