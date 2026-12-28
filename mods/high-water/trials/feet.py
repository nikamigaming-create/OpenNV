"""Do thin legs walk without sliding? Lets an animal follow the player over the deck and measures its standing feet in the game.

python feet.py        while hold.py holds the game
"""
import math
import time

from game import SCRATCH, Game, the, said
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
    who = game.place(f'GetFormFromMod "{WORLD_MOD}" "{form}"')
    here = f'let rWho := {the(who)}\n'
    game.run(here + f'let rFollow := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrWho.SetPosEx {x} {y + 900} {z}\nrWho.SetAV Aggression 0\nrWho.AddScriptPackage rFollow', 'ref rWho\nref rFollow')
    time.sleep(2.5)
    value = lambda what: float(game.answer(here + f'SetFunctionValue (rWho.{what})', 'ref rWho'))
    place = lambda: (value('GetPos X'), value('GetPos Y'))
    start = place()
    for flags in ('0 0', '0 1', '1 0', '1 1'):
        said(f'left foot, flags {flags}', game.answer(here + f'let aAt := rWho.GetNifBlockTranslation "Bip01 L Foot" {flags}\nlet sAt := $aAt[0] + " " + $aAt[1] + " " + $aAt[2]\nSetFunctionValue sAt', 'ref rWho\narray_var aAt\nstring_var sAt'))
    game.run(here + f'rWho.AuxVarSetFlt "*HWLow" {low}\nplayer.AuxVarSetRef "*HWWatched" rWho\nlet rFeet := CompileScript "HighWaterTrial/Feet.txt"\nSetGameMainLoopCallback rFeet 1 1 3', 'ref rWho\nref rFeet')
    game.run(here + f'player.SetPosEx ((rWho.GetPos X) + 150) ((rWho.GetPos Y) - 60) {z}\nplayer.SetAngle Z 290\nplayer.SetAngle X 12', 'ref rWho')      # from one metre and a half
    game.run('ToggleFirstPerson 1')
    time.sleep(.4)
    said('close', game.picture(SCRATCH / f'look/walk-{name.replace(" ", "-")}.jpg'))
    game.run(f'player.SetPosEx {x} {y - 1300} {z}')
    time.sleep(seconds)
    end, took = place(), value('AuxVarGetFlt "*HWSeconds"')
    stood, slid = value('AuxVarGetFlt "*HWStood"'), value('AuxVarGetFlt "*HWSlid"')
    game.run('player.AuxVarErase "*HWWatched"')
    game.run(here + 'rWho.Disable 0', 'ref rWho')
    said(name, f'went {math.dist(start, end):.0f} units in {took:.1f} s; its feet stood {stood:.1f} s and slid {slid:.0f} units, {slid / max(stood, .01):.1f} in a second')


def main(names=WALKERS):
    game = Game([], [], 0)
    for name in names: walk(game, name, *WALKERS[name])


if __name__ == '__main__': main()
