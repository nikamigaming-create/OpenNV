"""What is made apart for the flamingo: its eyes, its claws, and the long feathers. python extras.py <folder of the cast>"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from kit.plumage import Quills, quill_picture
from shape import BLACK, DEEP, EYES, OFF_A, OFF_B, leg, up

EYE, CLAW = range(2)
PLUME, FLIGHT, SMALL, TORN = range(4)     # kinds of long feathers
ROSE, HOT, PALE = (.80, .33, .36), (.86, .20, .24), (.90, .62, .60)
SIDES = (-1, 'L'), (1, 'R')


def tone(base, tip, rim, start=.55):
    def draw(side, along):
        t = np.clip((along - start) / (1 - start), 0, 1)[:, None]
        e = np.clip((np.abs(side) - .60) / .3, 0, 1)[:, None]
        return (np.float32(base) * (1 - t) + np.float32(tip) * t) * (1 - e * .5) + np.float32(rim) * e * .5
    return draw


def plumes(quills, chance):
    """The few feathers that it still has: ragged ones on the wings and the tail, and single quills that stand out of raw skin."""
    big = lambda p: np.array(up(p)[:3])
    for side, mark in SIDES:
        wing = f'Bip01 {mark} UpperArm'
        out = np.array((side * .9, 0, .45))
        for n in range(13):
            if chance.random() < .25: continue
            t = n / 12
            root = big((side * (.128 - .056 * t), -.040 - .220 * t, 1.122 - .055 * t - .040 * (n % 3)))
            way = np.array((side * chance.uniform(-.25, .25), -.93, -.10 - .13 * (n % 3) + chance.normal(0, .08)))
            quills.add(root, way, out + (0, 0, .3 * t), chance.uniform(.16, .36), .052, (PLUME, TORN, FLIGHT)[n % 3], wing, bend=.16, cup=.20, turn=chance.normal(0, .12), rows=5, lift=.004)
    for n in range(8):
        a = np.radians((n - 3.5) * 9 + chance.normal(0, 3))
        quills.add(big((np.sin(a) * .02, -.350, 1.020)), (np.sin(a), -np.cos(a), -.16 + chance.normal(0, .08)), (0, 0, 1), chance.uniform(.12, .26), .050, (PLUME, FLIGHT)[n % 2], 'Bip01 Tail', bend=.12, cup=.12, rows=5)
    for off, neck, head in ((OFF_A, 'Bip01 Neck A1', 'Bip01 Head'), (OFF_B, 'Bip01 Neck B1', 'Bip01 Head 2')):
        for n in range(9):                # a crest of quills on each head
            a = chance.uniform(-1, 1)
            quills.add(big(np.add((np.sin(a) * .014, .268 + chance.uniform(-.012, .03), 1.752 + chance.uniform(-.02, .008)), off)), (np.sin(a) * .8, -.75, chance.uniform(.2, .9)), (0, .6, .8), chance.uniform(.06, .15), .018, SMALL, head, bend=chance.uniform(-.1, .3), cup=.1, rows=4)
    for n in range(12):                   # along the spine
        y = .10 - .034 * n
        quills.add(big((chance.normal(0, .012), y, 1.160 - .5 * (y + .02) ** 2)), (chance.normal(0, .4), -.8, chance.uniform(.3, .9)), (0, .6, .8), chance.uniform(.07, .17), .030, (SMALL, TORN)[n % 2], 'Bip01 Pelvis', bend=chance.uniform(0, .3), cup=.2, turn=chance.normal(0, .15), rows=5)


def main(folder):
    pieces, quills, chance = Pieces(), Quills(4), np.random.default_rng(6)
    for at, size, way, mark in EYES: pieces.eye(at, way, size, EYE, 'Bip01 Head' if mark == 'A' else 'Bip01 Head 2', 18, 8)
    for side, mark in SIDES:
        for toe in (l for l in leg(side) if ' toe ' in l.name):
            tip = toe.at[-6].astype(float)
            way = toe.along[-10] * (1, 1, 0)
            way = way / np.linalg.norm(way)
            pieces.spike([tip - way * .008, tip + way * .020 + (0, 0, .005), tip + way * .044 + (0, 0, .001), tip + way * .066 + (0, 0, -.012)], (.0100, .0088, .0056, .0004), CLAW, f'Bip01 {mark} Foot', 7, .9, np.cross(way, (0, 0, 1.)))
    plumes(quills, chance)
    print(pieces.save(folder / 'extras.npz'), 'triangles of eyes and claws;', quills.save(folder / 'quills.npz'), 'of feathers')
    # Blind eyes: a clouded pupil in something that shines.
    colour, gloss = picture({EYE: eye_strip((1., .70, .78), (.95, .42, .55), (.42, .10, .13), .9), CLAW: bone_strip((.10, .07, .07), (.25, .18, .16), (.05, .04, .04), 5)})
    light = np.where(np.arange(colour.shape[1])[None, :, None] < colour.shape[1] / 8, np.uint8(np.clip(colour * np.float32((1., .75, .85)) + 40, 0, 255)), 0).astype('u1')
    feathers, relief = quill_picture([tone(np.float32(ROSE) * .9, HOT, PALE), tone(BLACK, np.float32(BLACK) * .7, DEEP), tone(np.float32(ROSE), PALE, PALE), tone(np.float32(DEEP) * 1.5, ROSE, PALE)], 512, 21)
    from PIL import Image
    for name, table in (('extras', colour), ('extras_gloss', gloss), ('extras_glow', light), ('quills', feathers), ('quills_relief', relief[..., :3])): Image.fromarray(table).save(folder / f'{name}.png')
    save(folder / 'flamingo_hard.dds', colour)
    save(folder / 'flamingo_hard_g.dds', light)
    save(folder / 'flamingo_hard_n.dds', np.dstack([np.full_like(colour, 128)[..., :2], np.full_like(gloss, 255), gloss]))
    save(folder / 'flamingo_quills.dds', feathers)
    save(folder / 'flamingo_quills_n.dds', relief)


if __name__ == '__main__': main(Path(sys.argv[1]))
