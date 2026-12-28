"""Finds how the arms have to turn for the hands to lie on the arms of the chair."""
import sys
sys.path.insert(0, 'D:/code/OpenNV/local/crew-models/village')
from stage_elder import *
clear()
bpy.ops.import_scene.gltf(filepath=ROOT + '/runtime/assets/classic/props/film_bone_chair.glb')
P = []
for o in bpy.context.selected_objects:
    if o.type == 'MESH':
        o.rotation_mode = 'XYZ'
        q = np.array([o.matrix_world @ v.co for v in o.data.vertices]); q[:, :2] *= -1; P.append((o.name, q))
for name, q in P: print(name, q.min(0).round(2), q.max(0).round(2))
bones = max(P, key=lambda p: len(p[1]))[1]
q = np.concatenate([p for _, p in P])
for y in np.arange(-.3, .5, .1):
    near = q[(q[:, 0] < -.28) & (abs(q[:, 1] - y) < .03) & (q[:, 2] > .5) & (q[:, 2] < .95)]
    if len(near): print('arm y %.1f x %.2f..%.2f top %.3f' % (y, near[:, 0].min(), near[:, 0].max(), near[:, 2].max()))
clear()
who = Person('elder')
rest = who.world('sit')
R = np.random.default_rng(1)
s = .0142875
for side, sign in (('L', -1), ('R', 1)):
    names = [f'Bip01 {side} UpperArm', f'Bip01 {side} Forearm', f'Bip01 {side} Hand']
    fingers = [b[0] for b in who.bones if b[0].startswith(f'Bip01 {side} Finger')]
    tip = [f for f in fingers if f.endswith('Finger2')][0]
    want = {names[1]: ((sign * .41, -.02, .86), .3), names[2]: ((sign * .40, float(sys.argv[-1]), .80), 1), tip: ((sign * .40, float(sys.argv[-1]) + .10, .775), 1)}
    def miss(a):
        w = bearing(who, rest, SUNK | {n: a[3 * i:3 * i + 3] for i, n in enumerate(names)})
        return sum(k * np.linalg.norm(w[n][:3, 3] * s - np.array(p)) for n, (p, k) in want.items()) + .00012 * (a ** 2).mean() ** .5 * 10 + .00002 * (a[6:] ** 2).mean(), w
    best = np.zeros(9); low, w = miss(best); width = 30
    for turn in range(1):
        a = best + R.normal(0, width, 9) * (R.random(9) < .5)
        m, v = miss(a)
        if m < low: best, low, w = a, m, v
        if turn % 250 == 249: width *= .62
    print(side, round(low, 3), [tuple(best[3 * i:3 * i + 3].round().astype(int)) for i in range(3)], [(n, (w[n][:3, 3] * s).round(3)) for n in want])
for side, turns in (('L', [(26, 13, -68), (35, -2, 33), (4, 11, -31)]), ('R', [(26, -13, 68), (35, 2, -33), (4, -11, 31)]), ('Rnow', [(-31, 0, 19), (62, -74, -23), (-6, 1, 2)]), ('none', [(0, 0, 0)] * 3)):
    for s_ in ('LR' if side == 'none' else side[0]):
        names = [f'Bip01 {s_} UpperArm', f'Bip01 {s_} Forearm', f'Bip01 {s_} Hand']
        w = bearing(who, rest, SUNK | dict(zip(names, turns)))
        print('TRY', side, s_, [(w[n][:3, 3] * s).round(3).tolist() for n in names])
