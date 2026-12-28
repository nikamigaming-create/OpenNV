"""For which way of writing it does the game draw water? Looks from above at every column of the trial world.

python water_look.py        while hold.py holds the game
"""
import time

from game import SCRATCH, Game, said
from water_world import CELL, REACH, WATERS


def main():
    game = Game([], [], 0)
    game.console('tgm'), game.console('tcl')
    game.run('ToggleFirstPerson 1')
    for n in range(len(WATERS)):
        game.run(f'player.SetPosEx {(n - REACH + .5) * CELL} {-2.9 * CELL} 420\nplayer.SetAngle Z 0\nplayer.SetAngle X 24')
        time.sleep(1.2)
        said(f'column {n}', (game.picture(SCRATCH / f'look/water{n}.jpg'), game.answer('SetFunctionValue (GetCellWaterHeight (player.GetParentCell))')))
    game.console('tcl')


if __name__ == '__main__': main()
