"""Paints four metres of riveted steel under ochre paint that sun and salt have been at. It repeats on all sides."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403

if __name__ == '__main__':
    c = Canvas(4., 4., 256, 73)
    big, mid, fine = c.cloud(1.4), c.cloud(.35), c.cloud(.05, .5)
    c.colour[:] = rgb('bd9236')
    c.lay(rgb('8d6a28'), big * .75)
    c.lay(rgb('cda95a'), ramp(mid, .62, .95) * .55)                           # chalked by the sun
    c.lay(rgb('6b542c'), ramp(c.cloud(.5, .8, (3., .5)), .60, .95) * .5)
    c.rough[:] = .62 + .2 * fine
    c.height += fine * .0006
    chips = ramp(c.cloud(.16, .55) * .75 + c.cloud(.9) * .35, .70, .78)
    c.lay(rgb('7d3f2a'), ramp(c.cloud(.16, .55) * 0 + chips, .02, .5) * .6)
    rusty = c.rust(np.clip(ramp(c.cloud(.22, .6) * .6 + c.cloud(1.1) * .5, .67, .80), 0, 1), .0012)
    c.stain(run(np.clip(rusty - .3, 0, 1), 130, 9), much=.75)
    c.lay(rgb('2c2620'), ramp(c.cloud(.7, .9), .72, .98) * .35)
    c.write('gantry_ochre', 1.2, half=True, quality=(82, 78, 74))
