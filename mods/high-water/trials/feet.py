"""Do thin legs walk without sliding? Lets an animal follow the player over the deck, writes down its feet on every frame of the game,
and measures how fast they move while they stand.

python feet.py        while hold.py holds the game
"""
import math
import time

import numpy as np

from game import SCRATCH, Game, the, said
from hold import ON_DECK
from squad_orders import WORLD_MOD
from water_world import CHANGED, GECKO

FOLLOW = '1554DC'                         # a package of the game: follow the player from afar
WALKERS = {'gecko in our record': (WORLD_MOD, f'{GECKO & 0xffffff:06X}'), **{f'changed {name}': (WORLD_MOD, f'{form & 0xffffff:06X}') for name, form in CHANGED.items()}, 'trial flamingo': (WORLD_MOD, '000830'), 'our flamingo': (WORLD_MOD, '000860'), 'our gator': (WORLD_MOD, '000840'), 'our pelican': (WORLD_MOD, '000850')}
LEGS = ('LeftMobilityCondition', 'RightMobilityCondition', 'SpeedMult')
DRAWERS, AT_ONCE = 9, 270                 # numbers a frame; numbers read in one answer
GROUND = 1.                               # a foot within this many units of its lowest height stands
MOVES = 12.                               # units in a second, below which the animal counts as standing about
SECONDS = 9


def track(game, here):
    """Everything Feet.txt has written down: one row a frame."""
    count = int(float(game.answer(here + 'SetFunctionValue (rWho.AuxVarGetFlt "*HWCount")', 'ref rWho')))
    numbers = []
    for start in range(0, count, AT_ONCE):
        lines = f'let iAt := {start}\nlet sAll := ""\nwhile iAt < {min(start + AT_ONCE, count)}\nlet fIs := rWho.AuxVarGetFlt "*HWTrack" iAt\nlet sAll := sAll + $fIs + " "\nlet iAt += 1\nloop\nSetFunctionValue sAll'
        numbers += map(float, game.answer(here + lines, 'ref rWho\nint iAt\nfloat fIs\nstring_var sAll').split())
    return np.array(numbers).reshape(-1, DRAWERS)


def slides(rows):
    """Speed of the animal, and for each foot the share of the time it stands and its middle and worst speed (nine in ten) there."""
    seconds = np.maximum(rows[1:, 0], 1e-3)
    speed = lambda places: np.linalg.norm(np.diff(places, axis=0), axis=1) / seconds
    animal = speed(rows[:, 1:3])
    # The place of the animal goes in small jumps; what it does over a quarter of a second is its speed.
    smooth = np.convolve(animal, np.ones(15) / 15, 'same')
    going = smooth > MOVES
    found = [f'{smooth[going].mean():.0f} units a second while it goes ({going.mean():.0%} of the time)']
    for name, first in (('left', 3), ('right', 6)):
        foot = rows[:, first:first + 3]
        low = foot[:, 2] < np.percentile(foot[:, 2], 2) + GROUND
        # The moments in which a foot comes down or leaves are half in the air.
        down = low[1:] & low[:-1] & np.r_[low[-2], low[:-2]] & np.r_[low[2:], low[1]] & going
        there = speed(foot[:, :2])[down]
        found.append(f'{name} foot stands {down.sum() / max(1, going.sum()):.0%}, slides {np.median(there):.1f}, at worst {np.percentile(there, 90):.1f}' if len(there) else f'{name} foot never stands')
    return '; '.join(found)


def walk(game, name, mod, form):
    x, y, z = ON_DECK
    game.run(f'player.SetPosEx {x} {y - 1300} {z}')
    time.sleep(1)
    who = game.place(f'GetFormFromMod "{mod}" "{form}"')
    here = f'let rWho := {the(who)}\n'
    game.run(here + f'let rFollow := GetFormFromMod "FalloutNV.esm" "{FOLLOW}"\nrWho.SetPosEx {x} {y + 900} {z}\nrWho.SetAV Aggression 0\nrWho.AddScriptPackage rFollow', 'ref rWho\nref rFollow')
    time.sleep(2.5)
    game.run(here + 'player.AuxVarSetRef "*HWWatched" rWho\nlet rFeet := CompileScript "HighWaterTrial/Feet.txt"\nSetGameMainLoopCallback rFeet 1 1 3', 'ref rWho\nref rFeet')
    time.sleep(SECONDS)
    game.run('player.AuxVarErase "*HWWatched"')
    rows = track(game, here)
    np.save(SCRATCH / f'look/feet-{name.replace(" ", "-")}.npy', rows)
    said(name, slides(rows))
    said('legs and speed', [game.answer(here + f'SetFunctionValue (rWho.GetAV {value})', 'ref rWho') for value in LEGS])
    game.run(here + f'player.SetPosEx ((rWho.GetPos X) + 150) ((rWho.GetPos Y) - 60) {z}\nplayer.SetAngle Z 292\nplayer.SetAngle X 20\nToggleFirstPerson 1', 'ref rWho')      # from two metres
    time.sleep(.5)
    said('close', game.picture(SCRATCH / f'look/walk-{name.replace(" ", "-")}.jpg'))
    # Whoever follows the player is fetched when the clock jumps, and a body that is gone cannot be: that ended the game.
    game.run(here + 'rWho.RemoveScriptPackage\nrWho.Disable 0\nrWho.MarkForDelete', 'ref rWho')


def main(names=WALKERS):
    game = Game([], [], 0)
    said('back on the deck', game.move('HWTrial', *ON_DECK))
    for name in names: walk(game, name, *WALKERS[name])


if __name__ == '__main__': main()
