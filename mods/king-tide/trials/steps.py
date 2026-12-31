"""The start of the story taken apart: one thing after the other, with time in between, to see which of them ends the game.

python steps.py        while hold.py holds the game
"""
import time

from boat import BOAT, LAND, START, TOLD, steering
from game import Game, said

MATE = 'let rMate := player.AuxVarGetRef "*KTTry"\n'
STEPS = (
    ('a gun in the hand', 'let rGun := GetFormFromMod "FalloutNV.esm" "004336"\nplayer.AddItem rGun 1 1\nplayer.EquipItem rGun 0 1'),
    ('into the seat', f'let rBoat := GetFormFromMod "{LAND}" "{BOAT}"\nrBoat.SetPosEx {START[0]} {START[1]} 4\nrBoat.SetAngleEx 0 0 0\nplayer.AuxVarSetRef "*KTBoat" rBoat\nplayer.SyncPos rBoat 0 0 "Seat"'),
    ('the drawers', 'let rGather := CompileScript "KingTide/Gather.txt"\nCall rGather'),
    ('a soldier is made', 'let rSoldier := GetFormFromMod "KingTide.esp" "001B10"\nlet rMate := player.PlaceAtMe rSoldier 1 100\nplayer.AuxVarSetRef "*KTTry" rMate'),
    ('the soldier is held', MATE + 'rMate.SetRestrained 1'),
    ('the soldier stands in the boat', MATE + 'player.AuxVarSetRef "_KTMate" rMate 0'),
)
MADE = STEPS[3][1].replace('*KTTry', '*KTTry{0}').replace('{', '{{').replace('}', '}}').replace('{{0}}', '{0}')
AT_NIGHT = (
    ('the clock at one', 'SetGlobalValue GameHour 1'), ('time goes slowly', 'SetGlobalValue TimeScale 1'), ('first person', 'ToggleFirstPerson 1'),
    *((f'soldier {n + 1}', MADE.format(n) + f'\nrMate.SetRestrained 1\nplayer.AuxVarSetRef "_KTMate" rMate {n}') for n in (1, 2)))
WHAT = 'ref rGun\nref rBoat\nref rGather\nref rSoldier\nref rMate'
LASTS = 5                                 # seconds after each step


def lives(game, what):
    time.sleep(LASTS)
    said(what, 'good' if game.alive() else 'THE GAME IS GONE')
    if not game.alive(): raise SystemExit


def main():
    game = Game([], [], 0)
    game.console('tgm')
    game.run(f'player.AuxVarSetFlt "_KTBeat" {TOLD}')
    said('arrived', game.move('KTMiami', *START, 60))
    for name, lines in STEPS:
        game.run(lines, WHAT)
        if name == 'a soldier is made': said('size of a bone right away and later', [(game.answer(MATE + 'SetFunctionValue (rMate.GetNifBlockScale "Bip01")', WHAT), time.sleep(.3))[0] for _ in range(4)])
        lives(game, name)
    steering(game, 1, 0), lives(game, 'the boat goes')
    for name, lines in AT_NIGHT: game.run(lines, WHAT), lives(game, name)
    steering(game, 0, 0)
    game.run(MATE + 'player.AuxVarErase "_KTMate"\nplayer.AuxVarErase "*KTBoat"\nlet rBoat := GetFormFromMod "KingTide.esp" "000A0B"\nplayer.SyncPos rBoat 0 0 "Null"\nrMate.Disable 0', WHAT)


if __name__ == '__main__': main()
