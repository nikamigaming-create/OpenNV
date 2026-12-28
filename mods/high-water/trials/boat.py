"""Can the player drive the airboat? Sits the player down in it, presses the keys, and measures boat and player.

python boat.py        while hold.py holds the game
"""
import math
import time

from game import SCRATCH, Game, said
from squad_orders import WORLD_MOD

BOAT, HERE = '000821', SCRATCH / 'look'
SEAT = 'Seat'
AHEAD, BACK, LEFT, RIGHT = 17, 31, 30, 32                              # numbers of the keys W, S, A, D
COURSE = (('away', (AHEAD,), 5), ('to the left', (AHEAD, LEFT), 4), ('straight', (AHEAD,), 2), ('to the right', (AHEAD, RIGHT), 6), ('let go', (), 3), ('backwards', (BACK,), 3))


class Boat:
    def __init__(self, game):
        self.game = game
        self.do(f'player.SetPosEx (b.GetPos X) (b.GetPos Y) 60\nplayer.AuxVarSetRef "*HWBoat" b\nplayer.SyncPos b 0 0 "{SEAT}"\nlet f := CompileScript "HighWater/Drive.txt"\nSetGameMainLoopCallback f 1 1 3')

    def do(self, body): return self.game.run(f'let b := GetFormFromMod "{WORLD_MOD}" "{BOAT}"\n{body}', 'ref b\nref f')
    def places(self):
        """Boat and player in one moment: x, y, z of each and the way the boat looks."""
        return tuple(map(float, self.game.answer(f'let b := GetFormFromMod "{WORLD_MOD}" "{BOAT}"\nlet s := $(b.GetPos X) + " " + $(b.GetPos Y) + " " + $(b.GetPos Z) + " " + $(player.GetPos X) + " " + $(player.GetPos Y) + " " + $(player.GetPos Z) + " " + $(b.GetAngle Z)\nSetFunctionValue s', 'ref b\nstring_var s').split()))

    def drive(self, name, keys, seconds):
        for key in keys: self.game.run(f'HoldKey {key}')
        end, before, worst = time.time() + seconds, self.places(), 0
        while time.time() < end:
            now = self.places()
            worst = max(worst, math.dist(now[:2], now[3:5]))
        for key in keys: self.game.run(f'ReleaseKey {key}')
        speed = self.do('SetFunctionValue 1') and float(self.game.answer(f'let b := GetFormFromMod "{WORLD_MOD}" "{BOAT}"\nSetFunctionValue (b.AuxVarGetFlt "*HWSpeed")', 'ref b'))
        said(name, f'{math.dist(before[:2], now[:2]):.0f} units, turned {(now[6] - before[6] + 180) % 360 - 180:.0f} degrees, speed {speed:.0f}, player at most {worst:.0f} units from the middle, frames {self.game.state().get("fps")}')


def main():
    game = Game([], [], 0)
    boat = Boat(game)
    time.sleep(1)
    said('seated', boat.places())
    said('picture', game.picture(HERE / 'boat0.jpg'))
    for n, leg in enumerate(COURSE):
        boat.drive(*leg)
        if n in (0, 3): game.picture(HERE / f'boat{n + 1}.jpg')
    boat.do('player.SyncPos b 0 0 "Null"\nplayer.AuxVarErase "*HWBoat"\nlet f := CompileScript "HighWater/Drive.txt"\nSetGameMainLoopCallback f 0')


if __name__ == '__main__': main()
