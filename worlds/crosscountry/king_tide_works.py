"""What the hotel's speed shop had planned for the King Tide, carried out in bay 2 of the truck stop.

The player reads the list in Miami: eight lines, of which the first was done.
Each of the others is one job at the bench. Jobs are done in the order of the
sheet, so there are eight cars and no more, each with all the parts of the one
before. Every part is cut from a model of the player's own games.
Coordinates as in ``king_tide.py``.
"""
from dataclasses import replace

import numpy as np

from . import gyro
from .king_tide import AXLES, MOUNTS, X, Speedshop, rolling, sized, supercharger
from .salvage import rotation

TRACTOR_TIRE = ('clutter/junk/tire04.nif', 'Tire04:0')
SHIP_DOOR = 'dungeons/rivetcity/exterior/rcrmlgdoor02.nif'
SHIP_DOOR_SIDES = ('RCRmLgDoor02:10', 'RCRmLgDoor02:11')
BUFFER_STOP = ('dungeons/metro/clutter/mettrainbumper01.nif', 'TrainBumper:0')
ROCKET = ('architecture/repconhq/rephqrocket03.nif', 'RepHQRocket03:0')
LAUNCHER = 'weapons/2handlauncher/missilelauncher.nif'
LAUNCHER_PARTS = ('MissileLauncher:0', '##mlBarrel:0', '##mlLoader:0', '##mlControlBox:0', '##NifRound:0')

PAD = MOUNTS['kingtide'][0]                         # where the blower is bolted to the engine
LARGE, UPPER = 1.24, .92                            # the bigger blower, and the one that feeds it
# Of one of a pair, from the middle of the car. The other is its mirror image.
GUN_AT = np.array((88., -50., 98.))                 # the axis of the barrels, at the grip
MUZZLE = 82.                                        # and how far before it they end
DRUM = np.array((0., -58., 2.))                     # the drum of a gun, from there
ROCKET_AT = np.array((38., -158., 113.))            # the middle of a rocket
LAUNCHER_AT = np.array((10., -120., 148.))          # the axis of a launcher's barrel, at its mouth


def wider(axle, width):
    """The same wheel with more rubber, all of it on the outside: the arches stay as they are."""
    return replace(axle, width=width, track=axle.track + (width - axle.width) / 2)


SAND = {'Front': wider(AXLES['Front'], 27.), 'Rear': wider(AXLES['Rear'], 46.)}


def beside(place, side):
    return place * (side, 1, 1) + (X, 0, 0)


def blower(shop):
    supercharger(shop.rig, shop.stock, PAD, LARGE)


def second_blower(shop):
    """Reggie's drawing: the second one stands where the trumpets of the first were, and blows into it."""
    supercharger(shop.rig, shop.stock, PAD, LARGE, trumpets=False)
    supercharger(shop.rig, shop.stock, np.array(PAD) + (0, 0, 29 * LARGE), UPPER, name='SecondBlower')


def sand_tires(shop):
    """Tractor tires, chevrons and all."""
    tire = shop.stock.shape(*TRACTOR_TIRE)
    turn = rotation('x', 90)
    shop.wheels(replace(tire, v=(tire.v - tire.middle) @ turn, n=tire.n @ turn), SAND)


def door_plates(shop):
    """The doors of the ship in the Potomac, a fifth of their size, one on each door of the car."""
    for side in (-1, 1):
        plate = [sized(shop.stock.shape(SHIP_DOOR, name), .2, .1, .2) for name in SHIP_DOOR_SIDES]
        shop.bolt(plate, (X + side * 99, -6, 32.5), yaw=side * 90)


def ram(shop):
    """A buffer stop of the Capital's metro, without its legs: nothing was ever parked against harder."""
    block, *buffers = (shop.cut(BUFFER_STOP, *piece) for piece in ((136, (-.2, -7.4, 4.1)), (150, (-45.7, 115.2, 6.2)), (150, (45.4, 115.2, 6.2))))
    at = np.array((X, 252., 33.))
    shop.bolt(sized(block, .95, .34, .52), at, origin=(0, 0, 0))
    for buffer, side in zip(buffers, (-1, 1)):
        shop.bolt(sized(buffer, 1.1, .4, 1.1), at + (side * 46, 30, 2), origin=(0, 0, 0))


def guns(shop):
    """A minigun over each rear wheel, with its drum behind it, so that both pull alike."""
    gun = [shop.stock.shape(gyro.MINIGUN, f'##Minigun{part}:0') for part in ('Gun', 'Barrel')]
    drum = shop.stock.shape(gyro.MINIGUN, 'Backpack:0')
    for side in (-1, 1):
        at = beside(GUN_AT, side)
        shop.bolt(gun, at, origin=(0, -14, 0), yaw=90)
        shop.bolt(drum, at + DRUM, yaw=90)
        for y in (-12, 14):
            shop.tube(at + (0, y, -30), at + (0, y, -6), 5)


def rockets(shop):
    """The two that hung over the lobby of REPCONN headquarters."""
    rocket = shop.stock.shape(*ROCKET)
    for side in (-1, 1):
        at = beside(ROCKET_AT, side)
        shop.bolt(rocket, at, origin=rocket.middle, scale=.7, yaw=-90)
        for y in (-34, 30):
            shop.tube(at + (0, y, -38), at + (0, y, -8), 6)


# The sheet's own order. ``blower`` is not in it twice: the second blower takes the place of the first.
WORKS = ('blower', 'tires', 'plates', 'ram', 'guns', 'second blower', 'rockets')


def assemble(stock, done):
    """The car after the first ``done`` jobs of the sheet."""
    fitted = WORKS[:done]
    shop = Speedshop(stock)
    rolling(shop)
    (sand_tires if 'tires' in fitted else Speedshop.wheels)(shop)
    if 'second blower' in fitted:
        second_blower(shop)
    elif 'blower' in fitted:
        blower(shop)
    else:
        supercharger(shop.rig, stock, *MOUNTS['kingtide'])
    for name, fit in (('plates', door_plates), ('ram', ram), ('guns', guns), ('rockets', rockets)):
        if name in fitted:
            fit(shop)
    return shop.rig


def belts(shop):
    """What the guns need before they fire: a chute from each drum, and a box of spare rounds on top of it."""
    for number, side in enumerate((-1, 1)):
        at = beside(GUN_AT, side)
        drum = at + DRUM
        shop.tube(drum + (0, 20, 16), at + (0, -12, 6), 6, joint=(f'KitSwivel{number}', at))
        shop.bolt('box', drum + (0, 0, 23), yaw=90, scale=.5)


def launchers(shop):
    """Reggie's own idea: two missile launchers between the rockets, aimed past the driver's ear."""
    parts = [shop.stock.shape(LAUNCHER, name) for name in LAUNCHER_PARTS]
    for number, side in enumerate((-1, 1)):
        at = beside(LAUNCHER_AT, side)
        shop.bolt(parts, at, origin=(-6, -48, -11), yaw=180, joint=(f'KitSwivel{number}', at))
    # A post behind the seats, and a bar across it that reaches under both.
    post, bar = np.array((X, -158., 78.)), LAUNCHER_AT * (1, 0, 1) + (7, -158, -7)
    shop.tube(post, (X, post[1], bar[2]), 6)
    shop.tube(beside(bar, -1), beside(bar, 1), 5)


def kit(stock, fit):
    """One part of the garage's Customise page, where it sits on the car."""
    shop = Speedshop(stock)
    fit(shop)
    return shop.rig
