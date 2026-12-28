"""What is made apart for the pelican: its eyes, its claws, and the large feathers. python extras.py <folder of the cast>"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from kit.plumage import Quills, quill_picture
from shape import BROWN, DARK, ELBOW, EYE, EYE_SIZE, FINGER, PALE, SHOULDER, WRIST, leg

EYES, CLAW = range(2)
LONG, MIDDLE, SMALL, TAIL = range(4)      # kinds of large feathers
KINDS = 4
UP = np.array((0, 0, 1.))


def fan(quills, side, mark):
    """One wing. The outermost feathers hang on the hand, the others on small bones of their own that fold them away."""
    chance = np.random.default_rng(4 + side)
    s = np.array((side, 1, 1))
    along = lambda a, b, t: np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t
    group = lambda n: f'Bip01 {mark} Quill{n}'
    rows = []                             # root, direction in degrees back from straight outwards, length, width, bone
    for n in range(10):                   # the ten of the hand, from the tip inwards
        t = 1 - n / 10
        rows.append((along(WRIST, FINGER, t * .97), 14 + 6.6 * n + (n / 10) ** 2 * 8, (.38, .43, .445, .435, .41, .385, .36, .34, .325, .315)[n], .066, 1 + min(n, 9) // 4 if n < 8 else 3))
    for n in range(17):                   # the arm
        t = 1 - (n + .5) / 17
        rows.append((along(ELBOW, WRIST, t), 84 + 9 * n / 17, .300 - .012 * np.sin(n * .35), .072, 4 if n < 9 else 5))
    for n in range(7):                    # between the elbow and the body
        t = 1 - (n + .5) / 7
        rows.append((along(SHOULDER, ELBOW, t), 96 + n * 2, .315 - .008 * n, .078, 6))
    for n, (root, angle, length, width, bone) in enumerate(rows):
        a = np.radians(angle + chance.uniform(-1.5, 1.5))
        way = np.array((np.cos(a), -np.sin(a), 0))
        bone_name, kind = group(bone), LONG if n < 10 else MIDDLE
        long = length * chance.uniform(.96, 1.03)
        step = UP * (.0016 * (n % 2) - .004)
        quills.add((root + step) * s, way * s, UP, long, width, kind, bone_name, bend=.07 if n < 10 else .10, cup=.14, turn=(-.05 if n < 10 else 0) * side)
        quills.add((root + UP * .011 - way * .004) * s, way * s, UP, long * .50, width * .92, SMALL, bone_name, bend=.13, cup=.2, rows=4)
        quills.add((root - UP * .013 - way * .004) * s, way * s, UP, long * .46, width * .92, SMALL, bone_name, bend=.02, cup=-.1, rows=4)
        if n % 2 == 0: quills.add((root + UP * .016 + way * (-.030)) * s, way * s, UP, long * .30, width * 1.1, SMALL, bone_name, bend=.18, cup=.24, rows=4)


def tail(quills):
    for n in range(13):
        a = np.radians((n - 6) * 6.2)
        middle = abs(n - 6) / 6
        way = np.array((np.sin(a), -np.cos(a), -.07 - .05 * middle))
        root = np.array((np.sin(a) * .035, -.425, .428 + .007 * (1 - middle) + .0015 * (n % 2)))
        quills.add(root, way, UP, .235 - .035 * middle, .060, TAIL, 'Bip01 Tail', bend=.05, cup=.10, turn=.0)
        if n % 2 == 0:
            quills.add(root + UP * .008 + way * .0, way, UP, .13, .062, SMALL, 'Bip01 Tail', bend=.1, cup=.2, rows=4)
            quills.add(root - UP * .012, way, UP, .15, .062, SMALL, 'Bip01 Tail', bend=.0, cup=-.1, rows=4)


def tone(base, tip, rim, start=.55):
    """A feather whose tip and edges have their own colour."""
    def draw(side, along):
        t = np.clip((along - start) / (1 - start), 0, 1)[:, None]
        e = np.clip((np.abs(side) - .62) / .3, 0, 1)[:, None]
        return (np.float32(base) * (1 - t) + np.float32(tip) * t) * (1 - e * .5) + np.float32(rim) * e * .5
    return draw


def main(folder):
    pieces, quills = Pieces(), Quills(KINDS)
    # One eye looks a little up, the other a little down: nobody is at home.
    for side, up, size in ((-1, .30, 1.16), (1, -.12, .92)): pieces.eye(EYE * (side, 1, 1), (side, .20, up), EYE_SIZE * size, EYES, 'Bip01 Head')
    for side, mark in ((-1, 'L'), (1, 'R')):
        for toe in (l for l in leg(side) if ' toe ' in l.name):
            tip = toe.at[-6].astype(float)
            way = toe.along[-10] * (1, 1, 0)
            way = way / np.linalg.norm(way)
            pieces.spike([tip - way * .004, tip + way * .008 + (0, 0, .0025), tip + way * .017 + (0, 0, .0005), tip + way * .024 + (0, 0, -.006)], (.0052, .0046, .0028, .0003), CLAW, f'Bip01 {mark} Foot', 6, .9, np.cross(way, UP))
        fan(quills, side, mark)
    tail(quills)
    print(pieces.save(folder / 'extras.npz'), 'triangles of eyes and claws;', quills.save(folder / 'quills.npz'), 'of feathers')
    colour, gloss = picture({EYES: eye_strip((.86, .82, .62), (.70, .66, .50), (.52, .22, .16), .95), CLAW: bone_strip((.10, .09, .08), (.30, .27, .22), (.05, .05, .04), 5)})
    feathers, relief = quill_picture([tone(np.float32(DARK) * .75, np.float32(DARK) * .45, DARK), tone(np.float32(BROWN) * .80, DARK, PALE), tone(BROWN, np.float32(BROWN) * .8, PALE), tone(np.float32(BROWN) * .85, DARK, PALE, .7)])
    from PIL import Image
    for name, table in (('extras', colour), ('extras_gloss', gloss), ('quills', feathers), ('quills_relief', relief[..., :3])): Image.fromarray(table).save(folder / f'{name}.png')
    save(folder / 'pelican_hard.dds', colour)
    save(folder / 'pelican_hard_n.dds', np.dstack([np.full_like(colour, 128)[..., :2], np.full_like(gloss, 255), gloss]))
    save(folder / 'pelican_quills.dds', feathers)
    save(folder / 'pelican_quills_n.dds', relief)


if __name__ == '__main__': main(Path(sys.argv[1]))
