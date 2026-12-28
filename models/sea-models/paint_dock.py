"""Paints the wall of steel where the rig takes ships in: twenty-four metres that repeat, from six metres under the sea to
twenty-four over it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403

if __name__ == '__main__':
    c = Canvas(24., 30., 150, 61)
    up = 24. - c.y                                                            # over the water
    big, mid, fine = c.cloud(6.), c.cloud(1.2), c.cloud(.15, .6)
    c.colour[:] = rgb('4d5356')
    c.lay(rgb('363c40'), big * .7)
    c.lay(rgb('676b68'), ramp(mid, .6, .95) * .35)
    c.rough[:] = .52 + .22 * fine
    near, tone = c.plates(2.5, 6., (0, 0), .030, .006)
    c.lay(rgb('2f3437'), tone * .42)
    c.lay(rgb('7a4a35'), (tone > .90) * .55 * (.6 + .4 * mid))                # a few plates put in later, still in red lead
    c.bulge(1., 2.5, .010)
    c.dents(60, .28, .016)
    ribs = np.abs((c.x + .5) % 1. - .5)
    c.height += np.clip(1 - (ribs / .03) ** 2, 0, 1) * .0015                  # where the frames are welded on behind
    holes = [(x, y) for x, y in ((2.6, 2.), (5.2, 9.3), (9., 4.4), (14.1, 7.8), (16.6, 1.6), (19.5, 11.2), (22.3, 5.1), (12., 13.))]
    wet = c.spots(holes, (.22, .12))
    c.stain(run(wet * c.cloud(.10, .5), 900, 3), much=.95)
    rusty = c.rust(np.clip(ramp(near, .11, .0) * ramp(c.cloud(1.1), .45, .85) + ramp(c.cloud(1.7, .8), .78, .93) + ramp(up, 3.6, .8) * ramp(c.cloud(1.3), .25, .75) * .9 + wet * .6, 0, 1))
    c.stain(run(np.clip(rusty - .35, 0, 1), 420, 9), much=.85)
    c.lay(rgb('8f8d80'), run(c.spots([(x, .3) for x in (1.2, 7.4, 13.3, 20.8)], (.5, .2)) * c.cloud(.1, .4), 260, 21) * .5)   # gulls
    belt = ramp(up + (c.cloud(.8) - .5) * 1.1, 1.5, .7)
    c.lay(rgb('1d231d'), belt * .88, .38)                                     # wet, then weed and shells
    c.lay(rgb('39482c'), belt * ramp(up, -1., .6) * ramp(c.cloud(.25, .7), .45, .8) * .8, .55)
    shells = ramp(c.cloud(.07, .5), .70, .86) * ramp(up + (mid - .5) * 1.4, .75, .1)
    c.lay(rgb('8a887c'), shells * .8, .85)
    c.height += shells * .012
    c.lay(rgb('16181a'), ramp(np.abs(up - 4.4), .75, .2) * ramp(c.cloud(.9, .8, (.4, 3.)), .45, .85) * .7)                 # where fenders have rubbed
    c.lay(rgb('8b8f90'), ramp(np.abs(up - 4.2), .9, .2) * ramp(c.cloud(.30, .4, (.12, 5.)), .80, .95) * .7, .35, .6)
    c.write('dock_wall')
