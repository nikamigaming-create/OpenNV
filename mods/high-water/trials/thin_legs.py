"""The bones and the walk of a flamingo under a plain body, to see whether thin legs stand still on the ground. It never ships.

python thin_legs.py <mod folder>
"""
import io
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1]))
from kit import gait
from kit.animal import N, Bone, Motion, Skin, about, movement, skeleton, skin, written

FOLDER = 'creatures\\hwtrialflamingo'
SPEED, STRIDE_SECONDS = 48., 1.2      # units in a second; seconds for both feet
HIP, ANKLE, SOLE = 54., 33., 2.       # heights
BACK = -14.                            # how far the joint of the leg stands behind the hip
APART = 5.

SIDES = {'L': -1, 'R': 1}
BONES = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0)),
         Bone('Bip01 Pelvis', 'Bip01 NonAccum', (0, -6, HIP), (0, 12, HIP + 4), 9),
         Bone('Bip01 Neck', 'Bip01 Pelvis', (0, 12, HIP + 6), (0, 20, HIP + 26), 2.5),
         Bone('Bip01 Head', 'Bip01 Neck', (0, 20, HIP + 28), (0, 30, HIP + 26), 3)]
for side, s in SIDES.items():
    BONES += [Bone(f'Bip01 {side} Thigh', 'Bip01 Pelvis', (s * APART, 0, HIP - 2), (s * APART, BACK, ANKLE), 1.6),
              Bone(f'Bip01 {side} Calf', f'Bip01 {side} Thigh', (s * APART, BACK, ANKLE), (s * APART, 0, SOLE), 1.4),
              Bone(f'Bip01 {side} Foot', f'Bip01 {side} Calf', (s * APART, 0, SOLE), (s * APART, 8, SOLE), 1.4)]
REST = {b.name: np.array(b.at, float) for b in BONES}


def walk(t):
    """Both legs from where their feet have to be; the neck nods once for each step."""
    phase = t / STRIDE_SECONDS
    sway, sink = 1.2 * np.sin(2 * np.pi * phase), -1.2 + .8 * np.cos(4 * np.pi * phase)
    body = np.array((sway, 0, sink))
    pose = {'Bip01 Pelvis': (about((0, 1, 0), 1.5 * np.sin(2 * np.pi * phase)), body), 'Bip01 Neck': (about((1, 0, 0), 5 * np.sin(4 * np.pi * phase)), (0, 0, 0))}
    pelvis = pose['Bip01 Pelvis'][0]
    for side, s in SIDES.items():
        ahead, up, swing = gait.step(phase + (.5 if side == 'L' else 0), SPEED * STRIDE_SECONDS, 9.)
        thigh, calf, foot = (f'Bip01 {side} {part}' for part in ('Thigh', 'Calf', 'Foot'))
        hip = REST['Bip01 Pelvis'] + body + gait.turned(pelvis, REST[thigh] - REST['Bip01 Pelvis'])
        first, second = gait.reach(hip, REST[foot] + (0, ahead, up), REST[calf] - REST[thigh], REST[foot] - REST[calf], (0, -1, 0))
        pose[thigh] = gait.times(gait.opposite(pelvis), first), (0, 0, 0)
        pose[calf] = second, (0, 0, 0)
        pose[foot] = gait.level(first, second, 45 * np.sin(np.pi * swing)), (0, 0, 0)
    return pose


def stand(t):
    return {'Bip01 Neck': (about((1, 0, 0), 2 * np.sin(2 * np.pi * t / 4)), (0, 0, 0))}


def tube(rows, sides=12):
    """Rings of points: (place, radius across, radius up, bone). Gives points, normals, places on the picture, triangles, bones."""
    points, normals, places, owner = [], [], [], []
    angle = np.linspace(0, 2 * np.pi, sides + 1)
    middle = np.array([r[0] for r in rows], float)
    way = np.gradient(middle, axis=0)
    for n, (at, wide, high, bone) in enumerate(rows):
        along = way[n] / np.linalg.norm(way[n])
        across = np.array((1., 0, 0))
        up = np.cross(across, along)
        ring = np.cos(angle)[:, None] * across, np.sin(angle)[:, None] * up
        points.append(np.asarray(at) + wide * ring[0] + high * ring[1])
        normals.append(ring[0] + ring[1])
        places.append(np.c_[angle / (2 * np.pi), np.full(sides + 1, n / 4)])
        owner += [bone] * (sides + 1)
    first = (np.arange(len(rows) - 1)[:, None] * (sides + 1) + np.arange(sides)).ravel()
    faces = np.r_[np.c_[first, first + sides + 1, first + 1], np.c_[first + 1, first + sides + 1, first + sides + 2]]
    return np.concatenate(points), np.concatenate(normals), np.concatenate(places), faces, owner


def plain_body():
    pelvis, neck, head = 'Bip01 Pelvis', 'Bip01 Neck', 'Bip01 Head'
    parts = [tube([((0, y, HIP + 4 + rise), wide, wide * 1.05, pelvis) for y, wide, rise in ((-22, .3, 4), (-14, 6, 3), (-4, 10, 1), (6, 9.5, 1), (13, 5, 2), (16, 2, 3))], 20),
             tube([((0, 12, HIP + 6), 2.6, 2.6, pelvis), ((0, 19, HIP + 12), 2, 2, neck), ((0, 17, HIP + 21), 1.8, 1.8, neck), ((0, 20, HIP + 28), 2, 2, neck)]),
             tube([((0, 18, HIP + 28), .3, .3, head), ((0, 21, HIP + 29), 3, 3, head), ((0, 26, HIP + 28), 2, 2, head), ((0, 31, HIP + 23), .3, .3, head)])]
    for side, s in SIDES.items():
        thigh, calf, foot = (f'Bip01 {side} {part}' for part in ('Thigh', 'Calf', 'Foot'))
        x = s * APART
        parts += [tube([((x, 0, HIP), 3.4, 3.4, thigh), ((x, BACK * .4, HIP - 9), 1.3, 1.3, thigh), ((x, BACK * .92, ANKLE + 2), 1., 1., thigh), ((x, BACK, ANKLE), 1.4, 1.4, calf), ((x, BACK * .9, ANKLE - 3), .9, .9, calf), ((x, 0, SOLE), .8, .8, calf), ((x, 0, .3), .8, .8, foot)]),
                  *(tube([((x, 0, 1), .7, .5, foot), ((x + a, 8, .7), .5, .4, foot), ((x + a * 1.3, 11, .4), .1, .1, foot)], 8) for a in (-5, 0, 5))]
    names = [b.name for b in BONES]
    starts = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
    owner = [o for p in parts for o in p[4]]
    weights = np.zeros((len(owner), len(names)))
    weights[np.arange(len(owner)), [names.index(o) for o in owner]] = 1
    return Skin('Body', *(np.concatenate([p[k] for p in parts]) for k in range(3)), np.concatenate([p[3] + s for p, s in zip(parts, starts)]), names, weights,
                'textures\\architecture\\urban\\concretemetalquad01.dds', 'textures\\architecture\\urban\\concretemetalquad01_n.dds')


MOTIONS = {'mtidle.kf': Motion('Idle', 4., stand), 'locomotion\\mtforward.kf': Motion('Forward', STRIDE_SECONDS, walk, (0, SPEED, 0)),
           'locomotion\\mtfastforward.kf': Motion('FastForward', STRIDE_SECONDS, walk, (0, SPEED, 0)),
           'mtturnleft.kf': Motion('TurnLeft', 1., stand, turn=90), 'mtturnright.kf': Motion('TurnRight', 1., stand, turn=-90)}


def without_turn(walk):
    """The root says nothing about turning."""
    moves = walk.controlled_blocks[0].interpolator.data
    moves.num_rotation_keys = 0
    moves.quaternion_keys.update_size()


def with_steps(walk):
    """The feet are marked, as in the game's own walks."""
    words, end = walk.text_keys, walk.stop_time
    words.num_text_keys = 4
    words.text_keys.update_size()
    for key, (at, word) in zip(words.text_keys, ((0., b'start'), (end * .46, b'Enum: Left'), (end * .96, b'Enum: Right'), (end, b'end'))): key.time, key.value = at, word


def twice_as_far(walk):
    for key in walk.controlled_blocks[0].interpolator.data.translations.keys: key.value.y *= 2


# The game thinks that our animals walk half as far as they do. Each of these changes one thing in the walk to find out why.
CHANGES = {'': (), 'Turn': (without_turn,), 'Steps': (with_steps,), 'Far': (twice_as_far,), 'All': (without_turn, with_steps)}


def changed(raw, changes):
    file = N.Data()
    file.read(io.BytesIO(raw))
    for change in changes: change(file.roots[0])
    return written(file)


def build(out):
    for name in CHANGES: build_one(out / 'meshes' / (FOLDER + name).replace('\\', '/'), CHANGES[name])


def build_one(folder, changes):
    files = {'skeleton.nif': skeleton(BONES, (0, 0, 45), (20, 20, 45)), 'body.nif': skin(BONES, [plain_body()]), **{name: changed(movement(m, BONES), changes if name.startswith('locomotion') else ()) for name, m in MOTIONS.items()}}
    for name, raw in files.items():
        path = folder / name.replace('\\', '/')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


if __name__ == '__main__': build(Path(sys.argv[1]))
