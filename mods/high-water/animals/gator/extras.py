"""The hard parts of the alligator: teeth, claws, eyes and tongue. python extras.py <folder of the cast>"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from shape import EYE, EYE_SIZE, GAPE, HINGE, LIP, TEETH_APART, claws, shape

IVORY, HORN, EYES, TONGUE = range(4)
UPPER, LOWER = .640, .345                 # how far round skull and jaw the gums run, of the half way round
# Length of the teeth from the front to the back in millimetres. The fourth above and the first and fourth below are the great ones.
ABOVE = (11, 14, 16, 22, 15, 12, 13, 17, 21, 20, 16, 13, 12, 13, 13, 11, 9, 8, 7)
BELOW = (18, 11, 14, 24, 14, 10, 9, 10, 12, 14, 15, 14, 12, 11, 10, 9, 8, 7)


def teeth(pieces, limb, lengths, round_, bone, down, chance):
    """A row on each side, set in the lip, each a little out of line."""
    front = limb.length - .022
    for side in (-1, 1):
        for n, long in enumerate(lengths):
            s = front - n * (TEETH_APART * .93) + chance.uniform(-.002, .002)
            root = limb.point(s, side * round_ * np.pi, -.004)
            size = long * .001 * chance.uniform(.85, 1.12) * 1.25
            out = np.array((side * (.10 + .10 * (n < 4)), .14 * (n < 3) - .06, 0)) + down
            out = out / np.linalg.norm(out)
            root = root + out * LIP
            hook = np.array((-side * .10, -.16, 0))
            line = [root - out * .006, root + out * size * .33, root + out * size * .7 + hook * size * .10, root + out * size + hook * size * .30]
            wide = .0021 + size * .155
            pieces.spike(line, (wide, wide * .86, wide * .5, .0002), IVORY, bone, 7)


def main(folder):
    chance, pieces, whole = np.random.default_rng(12), Pieces(), shape()
    limb = {l.name: l for l in whole.limbs}
    down = np.array((0, 0, -1.))
    c, s = np.cos(np.radians(GAPE)), np.sin(np.radians(GAPE))
    teeth(pieces, limb['skull'], ABOVE, UPPER, 'Bip01 Head', down, chance)
    teeth(pieces, limb['jaw'], BELOW, LOWER, 'Bip01 Jaw', np.array((0, s, c)), chance)
    for front in (True, False):
        for name, toe in claws(front).items():
            tip = toe.point(toe.length - .012, 0, -.004)
            way = toe.along[-8] * (1, 1, 0)
            way = way / np.linalg.norm(way)
            aside = np.cross(way, (0, 0, 1.))
            line = [tip - way * .008, tip + way * .010 + (0, 0, .0030), tip + way * .022 + (0, 0, .0005), tip + way * .034 + (0, 0, -.009)]
            pieces.spike(line, (.0072, .0066, .0042, .0004), HORN, foot(name), 8, .8, aside)
    for side in (-1, 1): pieces.eye(EYE * (side, 1, 1), (side, .22, .30), EYE_SIZE, EYES, 'Bip01 Head')
    # The tongue lies flat on the floor of the mouth and is grown to it.
    rows = [(y, w, h) for y, w, h in ((.08, .050, .004), (.16, .060, .013), (.26, .052, .012), (.34, .040, .009), (.385, .020, .003))]
    line = np.array([(0, y, .002) for y, _, _ in rows])
    place = np.c_[line[:, 0], line[:, 1] * c + line[:, 2] * s, -line[:, 1] * s + line[:, 2] * c] + HINGE
    pieces.spike(place, [w for _, w, _ in rows], TONGUE, 'Bip01 Jaw', 14, .20)
    many = pieces.save(folder / 'extras.npz')
    colour, gloss = picture({IVORY: bone_strip((.52, .44, .28), (.86, .82, .70), (.20, .15, .08)), HORN: bone_strip((.10, .09, .07), (.24, .22, .17), (.05, .05, .04), 5),
                             EYES: eye_strip((.62, .52, .16), (.20, .19, .07), (.10, .10, .07), .22), TONGUE: bone_strip((.62, .40, .34), (.74, .54, .45), (.40, .22, .19), 9)})
    from PIL import Image
    Image.fromarray(colour).save(folder / 'extras.png')
    Image.fromarray(gloss).save(folder / 'extras_gloss.png')
    save(folder / 'gator_hard.dds', colour)
    save(folder / 'gator_hard_n.dds', np.dstack([np.full_like(colour, 128)[..., :2], np.full_like(gloss, 255), gloss]))
    print(many, 'triangles of teeth, claws, eyes and tongue')


def foot(toe):
    """The bone that a toe hangs on: 'front R toe 1' hangs on the right hand."""
    front, side = toe.split()[:2]
    return f"Bip01 {side} {'Hand' if front == 'front' else 'Foot'}"


if __name__ == '__main__': main(Path(sys.argv[1]))
