"""What is made apart for the flamingo: its eyes, its claws, and the long feathers. python extras.py <folder of the cast>"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from kit.horn import Pieces, bone_strip, eye_strip, picture
from kit.painting import save
from kit.plumage import Quills, quill_picture
from shape import BLACK, DEEP, EYE, EYE_SIZE, HOT, PALE, ROSE, leg

EYES, CLAW = range(2)
PLUME, FLIGHT, SMALL, TORN = range(4)     # kinds of long feathers


def tone(base, tip, rim, start=.55):
    def draw(side, along):
        t = np.clip((along - start) / (1 - start), 0, 1)[:, None]
        e = np.clip((np.abs(side) - .60) / .3, 0, 1)[:, None]
        return (np.float32(base) * (1 - t) + np.float32(tip) * t) * (1 - e * .5) + np.float32(rim) * e * .5
    return draw


def plumes(quills, chance):
    """Feathers that hang from the folded wings over the tail, black ones that show under them, and the tail."""
    for side, mark in ((-1, 'L'), (1, 'R')):
        wing = f'Bip01 {mark} UpperArm'
        out = np.array((side * .9, 0, .45))
        for n in range(15):
            t = n / 14
            root = np.array((side * (.132 - .052 * t), -.060 - .230 * t, 1.128 - .055 * t - .052 * (n % 3)))
            way = np.array((-side * .20, -.93, -.10 - .09 * (n % 3)))
            quills.add(root, way, out + (0, 0, .3 * t), chance.uniform(.165, .225), .040, TORN if n % 5 == 2 else PLUME, wing, bend=.14, cup=.20, turn=chance.uniform(-.05, .05), rows=5, lift=.004)
        for n in range(4):
            root = np.array((side * (.060 - .006 * n), -.265 - .022 * n, 1.020 - .006 * n))
            quills.add(root, (-side * .16, -.97, -.17 - .03 * n), out, .185 - .014 * n, .032, FLIGHT, wing, bend=.08, cup=.12, rows=5, lift=.002)
        for n in range(9):                # ragged down where the wing meets the breast
            t = n / 8
            quills.add((side * (.092 + .016 * np.sin(t * 3)), .185 - .055 * t, 1.045 + .105 * t), (side * .22, -.86, -.42 + .3 * t), out, chance.uniform(.060, .085), .030, SMALL, wing, bend=.2, cup=.2, rows=4, lift=.006)
    for n in range(9):
        a = np.radians((n - 4) * 7)
        quills.add((np.sin(a) * .02, -.355, 1.020 + .004 * (n % 2)), (np.sin(a), -np.cos(a), -.16), (0, 0, 1), .125 - .008 * abs(n - 4), .036, PLUME, 'Bip01 Tail', bend=.08, cup=.12, rows=4)
    for n in range(10):                   # a thin crest of quills down the nape, where the down has gone
        t = n / 9
        z, y = 1.700 - .17 * t, .252 - .065 * np.sin(t * 1.9)
        quills.add((0, y - .020, z), (chance.uniform(-.35, .35), -.80, -.50), (0, -.5, .8), chance.uniform(.035, .060), .012, SMALL, 'Bip01 Neck3', bend=.15, cup=.1, rows=4)


def main(folder):
    pieces, quills, chance = Pieces(), Quills(4), np.random.default_rng(6)
    for side in (-1, 1): pieces.eye(EYE * (side, 1, 1), (side, .18, .10), EYE_SIZE, EYES, 'Bip01 Head', 14, 6)
    for side, mark in ((-1, 'L'), (1, 'R')):
        for toe in (l for l in leg(side) if ' toe ' in l.name):
            tip = toe.at[-6].astype(float)
            way = toe.along[-10] * (1, 1, 0)
            way = way / np.linalg.norm(way)
            pieces.spike([tip - way * .003, tip + way * .006 + (0, 0, .0015), tip + way * .015 + (0, 0, -.003)], (.0040, .0032, .0003), CLAW, f'Bip01 {mark} Foot', 5, .9, np.cross(way, (0, 0, 1.)))
    plumes(quills, chance)
    print(pieces.save(folder / 'extras.npz'), 'triangles of eyes and claws;', quills.save(folder / 'quills.npz'), 'of feathers')
    # Blind eyes: a clouded pupil in something that shines.
    colour, gloss = picture({EYES: eye_strip((1., .70, .78), (.95, .42, .55), (.42, .10, .13), .9), CLAW: bone_strip((.10, .07, .07), (.25, .18, .16), (.05, .04, .04), 5)})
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
