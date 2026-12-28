"""The hard parts of the gator: teeth of both heads, claws, eyes and tongues. python extras.py <folder of the cast>"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import SIZE, STRIPS, Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from shape import BLIND, BLIND_SIZE, EYE, EYE_SIZE, GAPE, GAPE_2, HEAD, HEAD_2, HINGE, TEETH_APART, hung, shape

IVORY, HORN, EYES, TONGUE, MILK = range(5)
# Length of the teeth from the front to the back, in the thousandths of the head's own measure.
ABOVE = (16, 24, 20, 34, 22, 14, 18, 27, 33, 26, 20, 16, 19, 15, 17, 12, 10, 8)
HALF = (30, 18, 26, 34, 20, 15, 22, 26, 18, 14, 20, 15, 12, 10, 8)
INNER = (26, 0, 20, 0, 23, 0, 16, 0, 18, 0, 0, 12)                           # teeth that grew along the split, where no jaw has any
YOUNG = (20, 26, 13, 30, 16, 9, 22, 12, 18, 8, 13, 9, 7)


def row(pieces, chance, limb, size, lengths, angle, bone, way, wild=0., apart=1.):
    """A row of teeth set in a lip. ``angle``: where round the limb. ``way``: where they point, in the world. ``wild``: how crooked."""
    for n, long in enumerate(lengths):
        if not long: continue
        s = limb.length - .026 * size - n * TEETH_APART * size * 1.02 * apart + chance.uniform(-.003, .003)
        long *= .001 * size * chance.uniform(.80, 1.25) * 1.5
        root = limb.point(s, angle, -.004)
        out = way / np.linalg.norm(way) + chance.normal(0, .10 + .34 * wild, 3)
        out /= np.linalg.norm(out)
        hook = -np.asarray(limb.along[min(95, int(s / limb.step))], float) + chance.normal(0, .3 * wild, 3)
        line = [root - out * .010, root + out * long * .33, root + out * long * .70 + hook * long * .10, root + out * long + hook * long * .30]
        wide = .0028 + long * .150
        pieces.spike(line, (wide, wide * .86, wide * .5, .0003), IVORY, bone, 7)


def tongue(pieces, frame, rows, gape, bone, side=0.):
    """It lies on the floor of the mouth. ``rows``: along, aside, how wide and how thick, in the head's own measure."""
    line = [frame.out(hung([(x + side, y, .010, 0, 0, 0)], gape)[0][:3]) for y, x, _, _ in rows]
    pieces.spike(line, [w * frame.size for *_, w, _ in rows], TONGUE, bone, 14, .42, frame.way((1, 0, 0)))


def main(folder):
    chance, pieces, whole = np.random.default_rng(12), Pieces(), shape()
    limb = {l.name: l for l in whole.limbs}
    down = lambda frame, x=0., y=0.: frame.way((x, y, -1.))
    up = lambda frame, gape, x=0.: frame.way((x, np.sin(np.radians(gape)), np.cos(np.radians(gape))))
    for side, mark in ((1, 'R'), (-1, 'L')):
        row(pieces, chance, limb['skull'], HEAD.size, ABOVE, side * .640 * np.pi, 'Bip01 Head', down(HEAD, side * .14), .25)
        jaw = limb[f'jaw {mark}']
        row(pieces, chance, jaw, HEAD.size, HALF, side * .42, f'Bip01 Jaw {mark}', up(HEAD, GAPE, side * .22), .30)
        row(pieces, chance, jaw, HEAD.size, INNER, side * -1.95, f'Bip01 Jaw {mark}', HEAD.way((-side, .25, .25)), .55)
        row(pieces, chance, limb['skull 2'], HEAD_2.size, YOUNG, side * .640 * np.pi, 'Bip01 Head 2', down(HEAD_2, side * .25), .9, 1.05)
        row(pieces, chance, limb['jaw 2'], HEAD_2.size, YOUNG[::-1][3:] + YOUNG[:2], side * .345 * np.pi, 'Bip01 Jaw 2', up(HEAD_2, GAPE_2, side * .2), 1., 1.1)
    for name, toe in limb.items():
        if ' toe ' not in name: continue
        thick = float(toe.half[-14, 0])
        tip = toe.point(toe.length - thick * .8, 0, -thick * .4)
        way = np.asarray(toe.along[-10], float) * (1, 1, .4)
        way /= np.linalg.norm(way)
        long = thick * (5.6 if name.startswith('front R') else 4.4)
        line = [tip - way * thick, tip + way * long * .25 + (0, 0, long * .10), tip + way * long * .62 + (0, 0, long * .06), tip + way * long + (0, 0, -long * .20)]
        pieces.spike(line, (thick * .95, thick * .84, thick * .52, .0004), HORN, foot(name), 9, .82, np.cross(way, (0, 0, 1.)))
    for side in (-1, 1): pieces.eye(HEAD.out(EYE * (side, 1, 1)), HEAD.way((side, .30, .30)), EYE_SIZE * HEAD.size, EYES, 'Bip01 Head', 22, 10)
    pieces.eye(HEAD_2.out(BLIND * (-1, 1, 1)), HEAD_2.way((-1, .35, .35)), BLIND_SIZE * HEAD_2.size, MILK, 'Bip01 Head 2', 26, 12)
    # The tongue is split like the jaw: a half on each side.
    for side, mark in ((1, 'R'), (-1, 'L')):
        tongue(pieces, HEAD, ((.04, side * .050, .034, 0), (.14, side * .062, .036, 0), (.24, side * .060, .030, 0), (.33, side * .062, .020, 0), (.385, side * .072, .004, 0)), GAPE, f'Bip01 Jaw {mark}')
    tongue(pieces, HEAD_2, ((.06, 0, .046, 0), (.16, 0, .054, 0), (.28, -.012, .046, 0), (.38, -.034, .032, 0), (.46, -.060, .006, 0)), GAPE_2, 'Bip01 Jaw 2')
    many = pieces.save(folder / 'extras.npz')
    amber = eye_strip((.80, .72, .12), (.30, .30, .06), (.10, .10, .07), .20)
    colour, gloss = picture({IVORY: bone_strip((.42, .33, .18), (.84, .78, .62), (.16, .09, .05)), HORN: bone_strip((.08, .07, .055), (.27, .24, .18), (.04, .04, .03), 5),
                             EYES: amber, TONGUE: bone_strip((.30, .11, .105), (.46, .21, .19), (.16, .05, .05), 9), MILK: eye_strip((.66, .62, .48), (.68, .46, .36), (.56, .24, .20), .55)})
    # The eyes give back a little of the sick light.
    across = (np.arange(SIZE * 2) + .5) / (SIZE * 2) * STRIPS
    light = np.zeros_like(colour)
    light[:, across.astype(int) == EYES] = np.uint8(colour[:, across.astype(int) == EYES] * np.float32((.55, .75, .30)))
    light[:, across.astype(int) == MILK] = np.uint8(colour[:, across.astype(int) == MILK] * np.float32((.10, .14, .04)))
    from PIL import Image
    for name, table in (('extras', colour), ('extras_gloss', gloss), ('extras_glow', light)): Image.fromarray(table).save(folder / f'{name}.png')
    save(folder / 'gator_hard.dds', colour)
    save(folder / 'gator_hard_g.dds', light)
    save(folder / 'gator_hard_n.dds', np.dstack([np.full_like(colour, 128)[..., :2], np.full_like(gloss, 255), gloss]))
    print(many, 'triangles of teeth, claws, eyes and tongues')


def foot(toe):
    """The bone that a toe hangs on: 'front R toe 1' hangs on the right hand."""
    row, side = toe.split()[:2]
    return f"Bip01 {side} {dict(front='Hand', mid='Mid3', hind='Foot')[row]}"


if __name__ == '__main__': main(Path(sys.argv[1]))
