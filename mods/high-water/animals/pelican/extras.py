"""What is made apart for the pelican: eyes, claws, teeth, the thing in its bag, and the large feathers that it still has.

python extras.py <folder of the cast>
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from kit.plumage import Quills, quill_picture
from shape import BLIND, BLIND_SIZE, BROWN, DARK, ELBOW, EYE, EYE_SIZE, FINGER, LIGHT, PALE, SHOULDER, SPARE, WRIST, leg, shape

EYES, CLAW, TOOTH, PREY, PREY_EYE, DEAD_EYE = range(6)
LONG, MIDDLE, SMALL, TAIL = range(4)      # kinds of large feathers
KINDS = 4
UP = np.array((0, 0, 1.))
PREY_LINE = (.010, .480, .880), (-.018, .415, .855), (.020, .420, .930), (-.008, .490, .955)      # head, belly, hip, tail, curled up in the bag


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
        if chance.random() < .34: continue                                 # most of the gaps are old
        if chance.random() < .28: length *= chance.uniform(.35, .7)        # broken off
        a = np.radians(angle + chance.normal(0, 3.5))
        way = np.array((np.cos(a), -np.sin(a), 0))
        bone_name, kind = group(bone), LONG if n < 10 else MIDDLE
        long = length * chance.uniform(.96, 1.03)
        step = UP * (.0016 * (n % 2) - .004)
        quills.add((root + step) * s, way * s, UP, long, width, kind, bone_name, bend=.07 if n < 10 else .10, cup=.14, turn=(-.05 if n < 10 else 0) * side)
        quills.add((root + UP * .011 - way * .004) * s, way * s, UP, long * .50, width * .92, SMALL, bone_name, bend=.13, cup=.2, rows=4)
        quills.add((root - UP * .013 - way * .004) * s, way * s, UP, long * .46, width * .92, SMALL, bone_name, bend=.02, cup=-.1, rows=4)
        if n % 2 == 0: quills.add((root + UP * .016 + way * (-.030)) * s, way * s, UP, long * .30, width * 1.1, SMALL, bone_name, bend=.18, cup=.24, rows=4)


def tail(quills):
    for n in (0, 2, 3, 5, 8, 9, 12):
        a = np.radians((n - 6) * 6.2 + (n * 37 % 9) - 4)
        middle = abs(n - 6) / 6
        way = np.array((np.sin(a), -np.cos(a), -.07 - .05 * middle))
        root = np.array((np.sin(a) * .035, -.425, .428 + .007 * (1 - middle) + .0015 * (n % 2)))
        quills.add(root, way, UP, .235 - .035 * middle, .060, TAIL, 'Bip01 Tail', bend=.05, cup=.10, turn=.0)
        if n % 2 == 0:
            quills.add(root + UP * .008 + way * .0, way, UP, .13, .062, SMALL, 'Bip01 Tail', bend=.1, cup=.2, rows=4)
            quills.add(root - UP * .012, way, UP, .15, .062, SMALL, 'Bip01 Tail', bend=.0, cup=-.1, rows=4)


def ruff(quills):
    """Single feathers that stand up where the others are gone: on the crown, down the spine, on the small wing."""
    chance = np.random.default_rng(15)
    for n in range(11):
        a = chance.uniform(-1.1, 1.1)
        way = np.array((np.sin(a) * .7, -.75, chance.uniform(.35, 1.0)))
        quills.add((.020 * np.sin(a), .168 + chance.uniform(-.01, .03), 1.150 + chance.uniform(-.02, .03)), way, (0, .6, .8), chance.uniform(.07, .16), .022, SMALL, 'Bip01 Head', bend=chance.uniform(-.1, .3), cup=.2, turn=chance.normal(0, .2), rows=5)
    for n in range(9):
        y = .10 - .045 * n
        quills.add((chance.normal(0, .012), y, .640 - .10 * (.10 - y) - .25 * (.10 - y) ** 2), (chance.normal(0, .4), -.8, chance.uniform(.4, .9)), (0, .6, .8), chance.uniform(.07, .15), .030, MIDDLE, 'Bip01 Pelvis', bend=chance.uniform(0, .3), cup=.2, turn=chance.normal(0, .15), rows=5)
    joints = np.array(SPARE)
    for n, (part, at, long) in enumerate(((1, .3, .13), (1, .8, .16), (2, .25, .20), (2, .6, .17), (2, .95, .22), (3, .5, .16), (3, .95, .11))):
        root = joints[part] + (joints[part + 1] - joints[part]) * at
        quills.add(root, (-.35, -.75, -.42 + chance.normal(0, .2)), (-.6, .3, .7), long, .040, LONG if n % 2 else MIDDLE, f'Bip01 Spare{part - 1 or ""}', bend=.12, cup=.15, turn=chance.normal(0, .12), rows=5)


def teeth(pieces):
    """A saw along both edges of the bill. No tooth stands like its neighbour."""
    body, chance = shape(), np.random.default_rng(21)
    limbs = {l.name: l for l in body.limbs}
    for side in (-1, 1):
        for name, bone, first, last, angle, up in (('bill', 'Bip01 Head', .10, .88, side * np.pi * .52, -1), ('bag', 'Bip01 Jaw', .14, .92, side * np.pi * .27, 1)):
            limb, t = limbs[name], first
            while t < last:
                s, big = t * limb.length, chance.uniform(.55, 1.35) * (1.25 if chance.random() < .16 else 1.)
                root, along = limb.point(s, angle), limb.along[np.searchsorted(limb.s, s).clip(0, len(limb.s) - 1)]
                down = limb.above[np.searchsorted(limb.s, s).clip(0, len(limb.s) - 1)] * up
                way = down + along * chance.uniform(-.55, .15) + np.array((side, 0, 0)) * chance.uniform(-.05, .28)
                way, long = way / np.linalg.norm(way), .024 * big
                pieces.spike([root - way * .005, root + way * long * .35, root + way * long * .75 - along * long * .06, root + way * long - along * long * .16], np.array((.0062, .0052, .0028, .0003)) * (.7 + .3 * big), TOOTH, bone, 6, .55, along)
                t += .0165 * chance.uniform(.8, 1.5) / limb.length * (.7 + .5 * big)


def prey(pieces):
    """What is in the bag, and is not dead: it has an eye, a spine, and too many hands."""
    chance = np.random.default_rng(31)
    line = np.array(PREY_LINE)
    parts = ('Bip01 Prey', 'Bip01 Prey1', 'Bip01 Prey2')
    fine = np.stack([np.interp(np.linspace(0, 3, 25), range(4), line[:, k]) for k in range(3)], 1)
    fine[1:-1] = (fine[:-2] + fine[1:-1] * 2 + fine[2:]) / 4
    thick = np.interp(np.linspace(0, 1, 25), (0, .06, .16, .30, .6, .85, 1), (.006, .024, .036, .030, .026, .014, .002)) * (1 + .10 * np.cos(np.arange(25) * np.pi))
    pieces.spike(fine, thick, PREY, parts[0], 12, 1.15)
    ring = 13
    for n in range(25): pieces.bones[len(pieces.bones) - (25 - n) * ring:len(pieces.bones) - (24 - n) * ring] = [parts[min(2, n // 9)]] * ring
    pieces.eye(fine[3] + (.026, .004, .012), (1, .25, .3), .0125, PREY_EYE, parts[0]), pieces.eye(fine[3] + (-.026, .004, .012), (-1, .25, .3), .0125, PREY_EYE, parts[0])
    for n, at in enumerate((6, 7, 11, 12, 16, 18)):
        side = 1 if n % 2 else -1
        elbow = fine[at] + (side * .034, chance.uniform(-.012, .012), chance.uniform(-.012, .012))
        hand = elbow + (side * .004, chance.uniform(-.015, .015), chance.choice((-.024, .030)))
        bone = parts[min(2, at // 9)]
        pieces.spike([fine[at], (fine[at] + elbow) / 2 + (0, 0, .004), elbow, hand], (.011, .008, .0065, .0055), PREY, bone, 7)
        for a in np.radians((-50, -18, 14, 46)):
            way = (hand - elbow) / np.linalg.norm(hand - elbow)
            aside = np.cross(way, (side, 0, 0.))
            pieces.spike([hand - way * .003, hand + (way * np.cos(a) + aside * np.sin(a)) * .014, hand + (way * np.cos(a * .6) + aside * np.sin(a * .6)) * .028], (.0034, .0030, .0010), PREY, bone, 5)


def tone(base, tip, rim, start=.55):
    """A feather whose tip and edges have their own colour."""
    def draw(side, along):
        t = np.clip((along - start) / (1 - start), 0, 1)[:, None]
        e = np.clip((np.abs(side) - .62) / .3, 0, 1)[:, None]
        return (np.float32(base) * (1 - t) + np.float32(tip) * t) * (1 - e * .5) + np.float32(rim) * e * .5
    return draw


def slime_strip(across, along):
    """The prey: pale and wet, blotched like a drowned thing."""
    spots = .5 + .5 * np.sin(across * 41 + 6 * np.sin(along * 23)) * np.sin(along * 57 + 4 * np.sin(across * 17))
    return np.float32((.44, .40, .34)) * (1 - spots[:, None] * .55) + np.float32((.16, .07, .09)) * spots[:, None] * .55, np.full(len(across), .92)


def eye_light(across, along):
    """The ring of the pupil shines."""
    x, y = (across - .5) / .46, (along * 8 - .5) / .46
    far = np.hypot(x, y)
    ring = np.clip(1 - np.abs(far - .28) / .20, 0, 1) * (np.hypot(x / .34, y) > .30) * (far < .5)
    return LIGHT * ring[:, None] * .85, np.full(len(across), .5)


def main(folder):
    pieces, quills = Pieces(), Quills(KINDS)
    # The large eye rolls on a bone of its own. The small one is milky and looks nowhere.
    pieces.eye(EYE, (1, .30, .10), EYE_SIZE, EYES, 'Bip01 Eye', 30, 14), pieces.eye(BLIND, (-1, .15, .35), BLIND_SIZE, DEAD_EYE, 'Bip01 Head')
    for a, b, long in ((SPARE[3], (-.385, -.055, .775), .034), (SPARE[3], SPARE[4], .040)):
        way = np.subtract(b, a) / np.linalg.norm(np.subtract(b, a))
        pieces.spike([b - way * .004, b + way * long * .5 + (0, 0, -.003), b + way * long + (0, 0, -.014)], (.0052, .0040, .0003), CLAW, 'Bip01 Spare2', 7)
    teeth(pieces), prey(pieces)
    for side, mark in ((-1, 'L'), (1, 'R')):
        for toe in (l for l in leg(side) if ' toe ' in l.name):
            tip = toe.at[-6].astype(float)
            way = toe.along[-10] * (1, 1, 0)
            way = way / np.linalg.norm(way)
            pieces.spike([tip - way * .004, tip + way * .008 + (0, 0, .0025), tip + way * .017 + (0, 0, .0005), tip + way * .036 + (0, 0, -.008)], (.0062, .0056, .0036, .0003), CLAW, f'Bip01 {mark} Foot', 6, .9, np.cross(way, UP))
        fan(quills, side, mark)
    tail(quills), ruff(quills)
    print(pieces.save(folder / 'extras.npz'), 'triangles of eyes, claws, teeth and prey;', quills.save(folder / 'quills.npz'), 'of feathers')
    colour, gloss = picture({EYES: eye_strip((.92, .80, .20), (.60, .30, .06), (.74, .50, .38), .34), CLAW: bone_strip((.10, .09, .08), (.30, .27, .22), (.05, .05, .04), 5), TOOTH: bone_strip((.46, .36, .20), (.72, .66, .50), (.24, .09, .05), 7),
                             PREY: slime_strip, PREY_EYE: eye_strip((.80, .85, .60), (.30, .34, .16), (.12, .12, .07), .9), DEAD_EYE: eye_strip((.62, .62, .56), (.70, .68, .62), (.55, .30, .24), .8)})
    light = np.uint8(255 * picture({EYES: eye_light, PREY_EYE: eye_light})[0].astype('f4') / 255)
    feathers, relief = quill_picture([tone(np.float32(DARK) * .75, np.float32(DARK) * .45, DARK), tone(np.float32(BROWN) * .80, DARK, PALE), tone(BROWN, np.float32(BROWN) * .8, PALE), tone(np.float32(BROWN) * .85, DARK, PALE, .7)])
    from PIL import Image
    for name, table in (('extras', colour), ('extras_gloss', gloss), ('extras_glow', light), ('quills', feathers), ('quills_relief', relief[..., :3])): Image.fromarray(table).save(folder / f'{name}.png')
    save(folder / 'pelican_hard.dds', colour), save(folder / 'pelican_hard_g.dds', light)
    save(folder / 'pelican_hard_n.dds', np.dstack([np.full_like(colour, 128)[..., :2], np.full_like(gloss, 255), gloss]))
    save(folder / 'pelican_quills.dds', feathers)
    save(folder / 'pelican_quills_n.dds', relief)


if __name__ == '__main__': main(Path(sys.argv[1]))
