"""The start of the story taken apart: one thing after the other, with time in between, to see which of them ends the game.

python steps.py        while hold.py holds the game
"""
import time

from boat import BOAT, LAND, START, TOLD, steering
from game import Game, said


def spawn(index):
    return f'''let rSoldier := GetFormFromMod "{LAND}" "{0x1B10 + index:06X}"
let rMate := player.PlaceAtMe rSoldier 1 100
player.AuxVarSetRef "*HWTry" rMate {index}'''

MATE = 'let rMate := player.AuxVarGetRef "*HWTry"\n'
STEPS = (
    ('a gun in the hand', 'let rGun := GetFormFromMod "FalloutNV.esm" "004336"\nplayer.AddItem rGun 1 1\nplayer.EquipItem rGun 0 1'),
    ('into the seat', f'let rBoat := GetFormFromMod "{LAND}" "{BOAT}"\nrBoat.SetPosEx {START[0]} {START[1]} 4\nrBoat.SetAngleEx 0 0 0\nplayer.AuxVarSetRef "*HWBoat" rBoat\nplayer.SyncPos rBoat 0 0 "Seat"'),
    ('the drawers', 'let rGather := CompileScript "HighWater/Gather.txt"\nCall rGather'),
    ('Brill is made', spawn(0)),
    ('Brill is held', MATE + 'rMate.SetRestrained 1'),
    ('Brill stands in the boat', MATE + 'player.AuxVarSetRef "*HWMate" rMate 0'),
)
AT_NIGHT = (
    ('the clock at one', 'SetGlobalValue GameHour 1'), ('time goes slowly', 'SetGlobalValue TimeScale 1'), ('first person', 'ToggleFirstPerson 1'),
    *((f'soldier {n + 1}', spawn(n) + f'\nrMate.SetRestrained 1\nplayer.AuxVarSetRef "*HWMate" rMate {n}') for n in (1, 2)))
WHAT = 'ref rGun\nref rBoat\nref rGather\nref rSoldier\nref rMate'
LASTS = 5                                 # seconds after each step


def lives(game, what):
    time.sleep(LASTS)
    said(what, 'good' if game.alive() else 'THE GAME IS GONE')
    if not game.alive(): raise SystemExit


def main():
    game = Game([], [], 0)
    game.console('tgm')
    game.run(f'player.AuxVarSetFlt "*HWBeat" {TOLD}')
    said('arrived', game.move('HWMiami', *START, 60))
    for name, lines in STEPS:
        game.run(lines, WHAT)
        if name == 'Brill is made':
            said('size of a bone right away and later', [(game.answer(MATE + 'SetFunctionValue (rMate.GetNifBlockScale "Bip01")', WHAT), time.sleep(.3))[0] for _ in range(4)])
        lives(game, name)
    steering(game, 1, 0), lives(game, 'the boat goes')
    for name, lines in AT_NIGHT: game.run(lines, WHAT), lives(game, name)
    steering(game, 0, 0)
    game.run(MATE + 'player.AuxVarErase "*HWMate"\nplayer.AuxVarErase "*HWBoat"\nlet rBoat := GetFormFromMod "HighWater.esp" "000A0B"\nplayer.SyncPos rBoat 0 0 "Null"\nrMate.Disable 0', WHAT)


if __name__ == '__main__': main()
