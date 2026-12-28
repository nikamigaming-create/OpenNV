"""Paints the quay's concrete: its top as one walks on it, and its face to the water."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403


def cracks(c, metres, thin, share):
    """Lines that wander where two clouds meet; share says where there are any."""
    q = np.abs(c.cloud(metres, .9) - .5) * metres
    return ramp(q, thin, thin * .25) * share


def top():
    """Forty metres that repeat, thirty-four deep; the water lies below the picture."""
    c = Canvas(40., 34., 100, 81)
    from_edge = 34. - c.y
    big, mid, fine, grit = c.cloud(7.), c.cloud(1.4), c.cloud(.20, .6), c.cloud(.03, .3)
    c.colour[:] = rgb('8a857a')
    c.lay(rgb('6f6b62'), c.cloud(9., 1.6) * .8)
    c.lay(rgb('a39d8f'), ramp(mid, .62, .95) * .4)
    c.colour *= (.86 + .28 * grit[..., None])
    c.rough[:] = .84 + .1 * fine
    c.height += (fine - .5) * .004 + (grit - .5) * .003
    near, tone = c.plates(4.25, 5., (0, 0), .04, .0, rows=np.arange(0, 35, 4.25))
    c.lay(rgb('4c4943'), tone * .30)
    joint = ramp(near, .030, .012)
    c.lay(rgb('2b2823'), joint * .9)
    c.height -= joint * .02
    lines = np.maximum(cracks(c, 5., .10, ramp(c.cloud(4.), .45, .7)), cracks(c, 1.6, .04, ramp(c.cloud(3.), .62, .8)))
    c.lay(rgb('26231f'), lines * .9)
    c.height -= lines * .012
    gone = ramp(c.cloud(.8, .8), .93, .975)                                   # where the skin has burst and gravel shows
    c.lay(rgb('6a6256'), gone * .8)
    c.colour *= 1 - (gone * (1 - c.cloud(.06, .2)) * .35)[..., None]
    c.height -= gone * .025 * (.6 + .4 * fine)
    c.lay(rgb('4d5434'), np.maximum(joint, lines) * ramp(c.cloud(1.), .55, .8) * .8)      # moss
    for y in (4.2, 14.2):                                                     # rust that has washed out of the crane's rails
        c.stain(ramp(np.abs(from_edge - y), .9, .1) * c.cloud(.3, .5, (1., .3)), much=.7)
    c.lay(rgb('2f2c28'), ramp(c.cloud(2.6, 1.8), .84, 1.) * .5, .4)        # oil
    c.stain(ramp(c.cloud(3.4, 1.8), .76, 1.) * .4, much=.55)
    wet = ramp(c.cloud(6., 1.7), .74, .90)
    c.lay(rgb('55524a'), wet * .5, .18)
    c.height *= 1 - wet * .8
    left = ramp(c.cloud(.5, .5), .26, .52) * ramp(c.cloud(.09, .4), .10, .40) * ramp(np.abs(from_edge - 1.06), .47, .44)      # stripes of warning along the edge, much walked on
    stripe = ((c.x + from_edge) % 1.) < .5
    c.lay(rgb('b08c34'), left * stripe * .9, .62)
    c.lay(rgb('25231f'), left * ~stripe * .85, .62)
    c.lay(rgb('3b3832'), ramp(from_edge, .5, .0) * .5)
    c.write('quay_top', 1., quality=(60, 56, 56))


def face():
    """Twenty metres that repeat, from two under the sea to four and a half over it."""
    c = Canvas(20., 6.5, 150, 97)
    up = 4.5 - c.y
    big, mid, fine, grit = c.cloud(4.), c.cloud(.9), c.cloud(.12, .6), c.cloud(.025, .3)
    c.colour[:] = rgb('827d72')
    c.lay(rgb('5f5b53'), big * .8)
    c.colour *= (.86 + .28 * grit[..., None])
    c.rough[:] = .84
    for y in np.arange(-2., 4.5, .30):                                       # boards of the form it was cast in
        d = np.abs(up - y - .01 * np.sin(c.x * 1.3 + y * 9))
        c.height += np.clip(1 - (d / .012) ** 2, 0, 1) * .005
        c.lay(rgb('46423b'), np.clip(1 - (d / .018) ** 2, 0, 1) * .35)
    c.height += (fine - .5) * .006
    lines = np.maximum(cracks(c, 3.4, .06, ramp(c.cloud(3.), .5, .72)), (np.abs((c.x + 2.5) % 5. - 2.5) < .02) * 1.)
    c.lay(rgb('25221e'), lines * .9)
    c.height -= lines * .02
    gone = ramp(c.cloud(.9, .7), .85, .92) * ramp(up, -.2, .8)
    c.lay(rgb('5a4c3e'), gone * .85)
    c.height -= gone * .05 * (.6 + .4 * fine)
    bars = gone * (np.minimum(np.abs((c.x % .25) - .125), np.abs((c.y % .25) - .125)) < .012)
    c.rust(bars * 1.)
    c.stain(run(np.clip(gone - .3, 0, 1) * mid + c.spots([(x, .25) for x in (1.8, 6.3, 9.1, 13.6, 18.2)], (.3, .1)), 420, 5), much=.9)
    belt = ramp(up + (mid - .5) * .9, 1.35, .55)
    c.lay(rgb('1c211a'), belt * .9, .34)
    c.lay(rgb('3c4b28'), belt * ramp(up, -.8, .5) * ramp(c.cloud(.25, .7), .4, .75) * .85, .5)
    shells = ramp(c.cloud(.06, .5), .68, .85) * ramp(up + (mid - .5) * 1.2, .55, .0)
    c.lay(rgb('8f8c80'), shells * .8, .85)
    c.height += shells * .012
    c.lay(rgb('b5b2a5'), ramp(np.abs(up - 1.55 - (mid - .5) * .3), .10, .02) * fine * .6)      # salt
    c.write('quay_face', quality=(60, 56, 56))


if __name__ == '__main__':
    top()
    face()
