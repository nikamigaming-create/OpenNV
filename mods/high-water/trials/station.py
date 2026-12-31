"""The way in by road: stands on it from the arrival to the boat, and takes pictures of the Low Road and of the sisters' station. Goes through the doors before that.

python station.py        while hold.py holds the game
"""
import time

import doors
from game import SCRATCH, said
from wild import UNIT, Wild

WORLD, MIDDLE = 'HWGlades', (-62.17, 21.94)
ARDITH, NELL = '001436', '001437'
# Where somebody walks, in metres: name, east, north, height of the floor.
FLOORS = ('arrival', -54.8, 112, .36), ('sunk', -62.2, 60, -.65), ('ramp', -62.2, 35, .58), ('deck', -62.6, 25, 1.5), ('dock', -63, 13, .3)
# name: where the eye is and what it looks at, both from the middle of the station in metres.
SIGHTS = {'arrival': ((7.4, 93, 2.6), (1, 60, 1.)), 'sunk': ((-.6, 47, 1.2), (0, 0, 2.4)), 'lamps': ((3.2, 60, 1.7), (-1.6, 50, -.6)), 'ramp': ((-1.5, 19, 1.5), (0, 0, 3.2)), 'pump': ((.6, 3.6, 3.1), (-2.2, -.6, 2.5)),
          'house': ((-2.6, 3.6, 3.2), (5, -3, 2.4)), 'ladder': ((-3.8, -5.0, 3.1), (1.6, -6.2, 1.3)), 'dock': ((-4.6, -9.6, 2.), (3, -8.6, 1.2)), 'boat': ((-9., -19., 2.4), (0, -4, 2.6))}


def main():
    doors.main()                                           # first, because the camera would hold whoever walks through them
    c = Wild('station')
    said('there', c.game.move(WORLD, -54.8 * UNIT, 112 * UNIT, 1.2 * UNIT))
    for name, x, y, floor in FLOORS:                       # falls half a metre onto each floor
        c.do(f'player.SetPosEx {x * UNIT} {y * UNIT} {(floor + .5) * UNIT}')
        time.sleep(1.3)
        said(f'on {name}', (float(c.game.number('player.GetPos Z')) / UNIT - floor, 'metres over its floor'))
    c.take()
    for name, (start, end) in SIGHTS.items():
        c.eye(*((x + MIDDLE[0], y + MIDDLE[1], z) for x, y, z in (start, end)), 1)
        time.sleep(1.7)
        said(name, c.game.picture(SCRATCH / f'look/station-{name}.jpg'))
    said('sisters', (c.where(ARDITH), c.where(NELL)))
    said('frames a second', c.game.state().get('fps'))


if __name__ == '__main__': main()
