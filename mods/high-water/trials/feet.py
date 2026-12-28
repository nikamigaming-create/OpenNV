"""Do thin legs walk without sliding? Lets an animal follow the player over the deck and measures its standing feet in the game.

python feet.py        while hold.py holds the game
"""
import math
import time

from first_look import said
from game import SCRATCH, Game
from hold import ON_DECK
from squad_orders import WORLD_MOD

FOLLOW = '1554DC'                         # a package of the game: follow the player from afar
# name: form in the trial world, how high above the ground the bone of a standing foot can be
WALKERS = {'trial flamingo': ('000830', 3.2), 'our flamingo': ('000860', 7.), 'our gator': ('000840', 7.), 'our pelican': ('000850', 6.)}


def walk(game, name, form, low, seconds=9):
    """Gives its speed, and how fast its standing feet slide. Units in a second."""
    x, y, z = ON_DECK
    game.run(f'player.SetPosEx {x} {y - 1300} {z}')
    time.sleep(1)
    who = game.answer(f'let r := player.PlaceAtMe (GetFormFromMod "{WORLD_MOD}" "{form}") 1 200\nr.SetPosEx {x} {y + 900} {z}\nr.SetAV Aggression 0\nr.AddScriptPackage (GetForm "{FOLLOW}")\nSetFunctionValue r', 'ref r').split()[1]
    time.sleep(2.5)
    value = lambda what: float(game.answer(f'let r := GetForm "{who}"\nSetFunctionValue (r.{what})', 'ref r'))
    place = lambda: (value('GetPos X'), value('GetPos Y'))
    start = place()
    game.run(f'let r := GetForm "{who}"\nr.AuxVarSetFlt "*HWLow" {low}\nplayer.AuxVarSetRef "*HWWatched" r\nlet f := CompileScript "HighWaterTrial/Feet.txt"\nSetGameMainLoopCallback f 1 1 3', 'ref r\nref f')
    game.run(f'let r := GetForm "{who}"\nplayer.SetPosEx ((r.GetPos X) + 150) ((r.GetPos Y) - 60) {z}\nplayer.SetAngle Z 290\nplayer.SetAngle X 12', 'ref r')      # from one metre and a half
    said('close', game.picture(SCRATCH / f'look/walk-{name.replace(" ", "-")}.jpg'))
    game.run(f'player.SetPosEx {x} {y - 1300} {z}')
    time.sleep(seconds)
    end, took = place(), value('AuxVarGetFlt "*HWSeconds"')
    stood, slid = value('AuxVarGetFlt "*HWStood"'), value('AuxVarGetFlt "*HWSlid"')
    game.run('player.AuxVarErase "*HWWatched"')
    game.run(f'let r := GetForm "{who}"\nr.Disable', 'ref r')
    said(name, f'went {math.dist(start, end):.0f} units in {took:.1f} s; its feet stood {stood:.1f} s and slid {slid:.0f} units, {slid / max(stood, .01):.1f} in a second')


def main(names=WALKERS):
    game = Game([], [], 0)
    for name in names: walk(game, name, *WALKERS[name])


if __name__ == '__main__': main()
