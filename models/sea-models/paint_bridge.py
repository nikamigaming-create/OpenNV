"""Paints what the inside of the ship's bridge needs: its walls, its floor, and the knitting of the doll."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403


def wall():
    """Five metres, that repeat, of cream paint over a green belt, put on many times, chipped at the edges and wept over by rust."""
    c = Canvas(5., 2.5, 800, 31)
    big, fine = c.cloud(1.4), c.cloud(.12, .6)
    c.colour[:] = rgb('b3a987')
    c.lay(rgb('8d8263'), big * .55)
    up = 2.5 - c.y
    belt = ramp(up + (fine - .5) * .010, 1.005, .995)
    c.lay(rgb('3f5a4a'), belt * .96)
    c.lay(rgb('2c4035'), belt * big * .6)
    c.lay(rgb('2a2a26'), ramp(np.abs(up - 1.005), .014, .011) * .9)
    c.rough[:] = .52 + .2 * fine
    near, _ = c.plates(1.25, 5 / 3, (0, 0), .010, .0022)
    c.bulge(5 / 6, 1.25, .004)
    c.dents(14, .05, .003)
    c.height += (c.cloud(.012, .5) - .5) * .00035                             # the skin of old brush paint
    wet = np.clip(c.spots([(x, .02 + .1 * (i % 3)) for i, x in enumerate((.7, 1.9, 2.4, 4.1))], (.10, .04)), 0, 1)
    c.stain(run(wet * c.cloud(.05, .5), 840, 3) * .8, much=.7)
    share = ramp(near, .022, .0) * ramp(c.cloud(.4), .6, .9) * .7 + ramp(c.cloud(.30, .5), .90, .97) * .9 + ramp(up, .12, .0) * ramp(c.cloud(.3), .4, .9)
    solid = c.rust(share * 1.1)
    c.stain(run(np.clip(solid - .3, 0, 1), 300, 9) * .8, much=.7)
    c.lay(rgb('3a332a'), ramp(up, .35, 0) * .45)
    c.lay(rgb('2e2a22'), ramp(c.y, .22, 0) * .5 * c.cloud(.6))                # smoke under the ceiling
    c.lay(rgb('4a4434'), ramp(np.abs(up - 1.18), .34, .0) * .22 * c.cloud(.3))  # where hands have been
    c.write('bridge_wall')


def floor():
    """Red-brown deck covering, worn through to steel where the helmsman stood and along the way to the doors."""
    c = Canvas(10., 5.6, 300, 47)
    big, fine = c.cloud(1.1), c.cloud(.08, .6)
    c.colour[:] = rgb('54342b')
    c.lay(rgb('3a2620'), big * .7)
    c.rough[:] = .55 + .2 * fine
    c.plates(1.4, 2.5, (0, 0), .010, .0012)
    c.height += (c.cloud(.01, .5) - .5) * .0004
    way = np.exp(-((c.y - 2.4) / .55) ** 2) * .6 + np.exp(-((c.x - 5) / .55) ** 2 - ((c.y - 2.1) / .6) ** 2)
    worn = ramp(way * .75 + (c.cloud(.5) - .5) * .9 + (fine - .5) * .5, .48, .75)
    c.lay(rgb('5b5a56'), worn * .85, .42, .55)
    c.rust(ramp(c.cloud(.7, .9), .74, .92) * .9 + ramp(worn, .1, .5) * ramp(worn, .95, .5) * .35)
    c.lay(rgb('17130f'), ramp(c.cloud(.45), .82, .95) * .45, .3)               # oil
    c.lay(rgb('231c18'), ramp(np.minimum(np.minimum(c.x, 10 - c.x), np.minimum(c.y, 5.6 - c.y)), .4, .0) * .6)
    c.write('bridge_floor')


def knitting(stem, colours, seed):
    """Plain stitches, sixteen across: colours change every so many rows."""
    across, rows = 16, 16
    c = Canvas(across * .0062, rows * .0052, 512 / (across * .0062), seed)
    x, y = c.x / .0062, c.y / .0052
    high = np.zeros(c.shape, np.float32)
    row = np.zeros(c.shape, np.int32)
    wide = np.broadcast_to(x % 1., c.shape)
    for k in (-1, 0, 1):                                                      # every loop reaches into the rows beside it
        j = np.floor(y) + k
        t = y - j - .5
        for s in (-1, 1):
            u = (wide - .5) * s - .25 + .17 * t
            h = np.sqrt(np.clip(1 - (u / .235) ** 2 - (t / .92) ** 2, 0, 1)) + .10 * t
            over = h > high
            high = np.where(over, h, high)
            row = np.where(over, (j % rows).astype(int), row)
    fibre = c.cloud(.0006, .4, (1., .35))
    wool = np.array([rgb(q) for q in colours], np.float32)[row % len(colours)] if len(colours) > 1 else rgb(colours[0])
    c.colour[:] = wool * (.20 + .86 * high[..., None]) * (.74 + .5 * fibre[..., None])
    c.lay(rgb('5a4a38'), c.cloud(.05) * .22)
    c.height += high * .0013 + (fibre - .5) * .00022
    c.rough[:] = .95
    c.write(stem, half=False)


if __name__ == '__main__':
    wall()
    floor()
    knitting('knit_skin', ['c9a27c'], 3)
    knitting('knit_red', ['8f2620'] * 5 + ['c8b894'] * 3, 5)
    knitting('knit_blue', ['34486b'], 7)
