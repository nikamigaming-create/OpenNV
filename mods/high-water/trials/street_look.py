"""First look at the real street in the game: from the sea, with the sign dark and lit, and from its roofs. Turns the airboat's fan.

python street_look.py        while hold.py holds the game
"""
import time

from first_look import said
from game import SCRATCH, Game

LAND, UNIT, REFS = 'HighWater.esp', 70, 0xa00
BOAT = REFS + 11
SIGN = (6, 7, 8, 9, 10, 13)               # numbers of the places that are the light of the sign
# name: place of the feet in metres, way it looks, up or down, is the sign on
VIEWS = {'sea-dark': ((0, -60, .5), 350, -3, False), 'sea-lit': ((0, -60, .5), 350, -3, True), 'near': ((-2, -4, .5), 340, -8, True), 'terrace': ((-13, 23, 1.6), 320, 6, True),
         'bridge': ((-9.4, 38, 1.6), 95, 4, True), 'roof': ((16, 34, 5.5), 250, 8, True)}



def turn_fan(game):
    """Sets the fan to a quarter turn twice over: 90 both times means that the angle is set, 180 that it is added."""
    asked = f'let b := GetFormFromMod "{LAND}" "{BOAT:06X}"\n'
    for flag in (0, 1):
        for n in (1, 2):
            game.run(asked + f'b.SetNifBlockRotation "Fan" 0 90 0 {flag}', 'ref b')
            said(f'fan, flag {flag}, time {n}', game.answer(asked + 'let a := b.GetNifBlockRotation "Fan" 0 1\nlet s := $a[0] + " " + $a[1] + " " + $a[2]\nSetFunctionValue s', 'ref b\narray_var a\nstring_var s'))


def main():
    game = Game([], [], 0)
    game.run('player.MoveToCell HWMiami 0 -4200 60')
    if not game.until(lambda: game.state().get('world', '').find('HWMiami') >= 0 and game.state().get('loading') == '0', 40): said('never arrived', game.state())
    time.sleep(3)
    said('there', game.state())
    said('hour', game.run('SetGlobalValue GameHour 1\nSetGlobalValue TimeScale 0'))
    turn_fan(game)
    for name, ((x, y, z), way, down, on) in VIEWS.items():
        for n in SIGN: game.run(f'let r := GetFormFromMod "{LAND}" "{REFS + n:06X}"\nr.{"Enable" if on else "Disable"} 0', 'ref r')
        game.run(f'player.SetPosEx {x * UNIT} {y * UNIT} {z * UNIT}\nplayer.SetAngle Z {way}\nplayer.SetAngle X {down}')
        time.sleep(1.5)
        said(name, (game.picture(SCRATCH / f'look/street-{name}.jpg'), game.state().get('fps'), game.state().get('z')))


if __name__ == '__main__': main()
