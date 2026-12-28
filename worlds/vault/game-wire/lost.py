"""The two shops and the cheat menu, each used as a player does: the line is chosen, the slip is read, the buttons are pressed."""
import sys, time
from boxes import buttons, open_menu, press
from people import choose
from room import SHOTS, do, enter
from wire import WIRE, script, sight, state, stop
def has(number): return script(f'ref rThing\nbegin function {{}}\nlet rThing := GetFormFromMod "OpenNV.esp" "{number}"\nSetFunctionValue (player.GetItemCount rThing)\nend', 4)
def them(k, *what): return do(f'let rThem := GetFormFromMod "OpenNV.esp" "{0xE10 + k:06X}"', *what, refs='ref rThem\n')
def shot(name): return sight(SHOTS / f'lost-{name}.png')
def menu():
    print('slip', do('let rSlip := GetFormFromMod "OpenNV.esp" "000E3E"', 'player.AddItem rSlip 1 1', 'player.EquipItem rSlip 0 1', refs='ref rSlip\n'), flush=True); time.sleep(2.5)
    print('page', open_menu(), buttons(), 'slips', has('000E3E'), shot('start'), flush=True)
    print(press('Driver'), buttons(), shot('driver')); print(press('Road gear'), 'road gear', has('000B13'), has('000B14'), has('000B15'), buttons(), shot('given'), flush=True)
    print(press('Back'), press('Things of our'), buttons(), shot('mods')); print(press('Buttercup'), 'that mod is not here', shot('missing'), flush=True)
    print(press('Back'), press('Take me'), buttons(), shot('places')); print(press('The vault'), flush=True); time.sleep(6); print('now in', state().get('cell'), shot('vault'), flush=True)
def shop(k, who, line):
    print(who, them(k, 'rThem.Activate player 1')); time.sleep(8); choose(line); time.sleep(6); print(who, 'opens', open_menu(), shot(who), flush=True)
if __name__ == '__main__':
    enter('FCStop'); (shop(*{'Skillet': (0, 'Skillet', 1), 'Mags': (1, 'Mags', 0)}[sys.argv[1]]) if sys.argv[1:] else menu()); stop(); (WIRE / 'end').touch()
