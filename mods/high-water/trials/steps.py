"""The start of the story taken apart: one thing after the other, with time in between, to see which of them ends the game.

python steps.py        while hold.py holds the game
"""
import time

from boat import BOAT, LAND, START, TOLD, steering
from game import Game, said
from squad_orders import CHIEF, KNIGHT, ORDERS_MOD

MATE = 'let rMate := player.AuxVarGetRef "*HWTry"\n'
STEPS = (
    ('a gun in the hand', 'let rGun := GetFormFromMod "FalloutNV.esm" "004336"\nplayer.AddItem rGun 1 1\nplayer.EquipItem rGun 0 1'),
    ('into the seat', f'let rBoat := GetFormFromMod "{LAND}" "{BOAT}"\nrBoat.SetPosEx {START[0]} {START[1]} 4\nrBoat.SetAngleEx 0 0 0\nplayer.AuxVarSetRef "*HWBoat" rBoat\nplayer.SyncPos rBoat 0 0 "Seat"'),
    ('the drawers', 'let rGather := CompileScript "HighWater/Gather.txt"\nCall rGather'),
    ('a knight is made', f'let rChief := GetFormFromMod "{ORDERS_MOD}" "{CHIEF}"\nSetVariable "iActiveSquad" 1 rChief\nlet rKnight := GetFormFromMod "{ORDERS_MOD}" "{KNIGHT}"\nlet rMate := player.PlaceAtMe rKnight 1 100\nplayer.AuxVarSetRef "*HWTry" rMate'),
    ('the knight is held', MATE + 'rMate.SetRestrained 1'),
    ('the knight stands in the boat', MATE + 'player.AuxVarSetRef "*HWMate" rMate 0'),
)
MADE = STEPS[3][1].replace('*HWTry', '*HWTry{0}').replace('{', '{{').replace('}', '}}').replace('{{0}}', '{0}')
AT_NIGHT = (
    ('the clock at one', 'SetGlobalValue GameHour 1'), ('time goes slowly', 'SetGlobalValue TimeScale 1'), ('first person', 'ToggleFirstPerson 1'),
    *((f'knight {n + 1}', MADE.format(n) + f'\nrMate.SetRestrained 1\nplayer.AuxVarSetRef "*HWMate" rMate {n}') for n in (1, 2)))
WHAT = 'ref rGun\nref rBoat\nref rGather\nref rChief\nref rKnight\nref rMate'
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
        if name == 'a knight is made': said('size of a bone right away and later', [(game.answer(MATE + 'SetFunctionValue (rMate.GetNifBlockScale "Bip01")', WHAT), time.sleep(.3))[0] for _ in range(4)])
        lives(game, name)
    steering(game, 1, 0), lives(game, 'the boat goes')
    for name, lines in AT_NIGHT: game.run(lines, WHAT), lives(game, name)
    steering(game, 0, 0)
    game.run(MATE + 'player.AuxVarErase "*HWMate"\nplayer.AuxVarErase "*HWBoat"\nlet rBoat := GetFormFromMod "HighWater.esp" "000A0B"\nplayer.SyncPos rBoat 0 0 "Null"\nrMate.Disable 0', WHAT)


if __name__ == '__main__': main()
