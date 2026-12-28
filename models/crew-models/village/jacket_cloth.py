"""Lets the empty upper half of the old jumpsuit fall into its folds: its collar hangs from cords, its cuffs are pulled out by ropes.

    blender -b -P jacket_cloth.py        writes work/jacket.npz (rest places, hung places, quads)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *

SIZE, LAST = .0105, 110
ARM_A, ARM_B = np.array([.155, 0, -.085]), np.array([.60, 0, -.53])
LONG = np.linalg.norm(ARM_B - ARM_A)
WAY = (ARM_B - ARM_A) / LONG
OVER = np.array([-WAY[2], 0, WAY[0]])        # the way from a sleeve's middle to its upper edge
HEM, NECK = -.66, .080


def flat_limb(p, a, b, ra, rb, deep):
    """A limb whose section is an oval, thin from front to back."""
    q = p * vec(1, 1 / deep, 1)
    return limb(q, (a[0], a[1] / deep, a[2]), (b[0], b[1] / deep, b[2]), ra, rb) * deep ** .5


def garment(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    rows = np.array([(-.90, .285), (-.66, .275), (-.42, .235), (-.25, .245), (-.10, .230), (-.045, .165), (.0, .108), (.03, .084), (.2, .086)])
    half = np.interp(q[:, 2], rows[:, 0], rows[:, 1])
    y = q[:, 1] / .50
    body = (np.sqrt((q[:, 0] / half) ** 2 + (y / half) ** 2 + 1e-9) - 1) * half * .62
    body = np.maximum(body, np.maximum(q[:, 2] - .10, -.80 - q[:, 2]))
    return blend(body, flat_limb(q, ARM_A, ARM_B + WAY * .1, .112, .082, .5), .05)


v, q = field_quads(garment, (-.95, -.2, -.86), (.95, .2, .16), SIZE)
v = v.astype(np.float32)
right = lambda v: np.stack([np.abs(v[:, 0]), v[:, 1], v[:, 2]], 1)
t = (right(v) - ARM_A) @ WAY
# What is cut away leaves the openings: the neck, the hem and the ends of the sleeves.
keep = (v[:, 2] < NECK) & ((v[:, 2] > HEM) | ((t > .22) & (np.abs(v[:, 0]) > .30))) & (t < LONG)
q = q[keep[q].all(1)]
used = np.unique(q)
back = np.full(len(v), -1)
back[used] = np.arange(len(used))
v, q = v[used], back[q]
edges = {}
for a in q:
    for i in range(4):
        e = tuple(sorted((int(a[i]), int(a[(i + 1) % 4]))))
        edges[e] = edges.get(e, 0) + 1
beside = {}
for (a, b), n in edges.items():
    if n == 1:
        beside.setdefault(a, []).append(b)
        beside.setdefault(b, []).append(a)
for _ in range(12):
    w = v.copy()
    for a, bs in beside.items(): w[a] = v[a] * .4 + .6 * v[bs].mean(0)
    v = w
print('cloth', len(v), len(q), flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('jacket')
me.from_pydata(v.tolist(), [], q.tolist())
me.update()
o = bpy.data.objects.new('jacket', me)
bpy.context.collection.objects.link(o)
r = right(v)
t, up = (r - ARM_A) @ WAY, (r - ARM_A) @ OVER
side = np.sign(v[:, 0])
# A rope holds each cuff by its upper edge, so the sleeve hangs open below it. The cuffs are nearer than the sleeve is long, so
# there is cloth to spare. Two cords hold the collar at its sides, drawn together by the weight.
cuff = (t > LONG - .035) & (up > .045)
loop = (np.abs(r[:, 0] - .080) < .022) & (v[:, 2] > .045)
goal = v.copy()
for s, pulls in ((-1, -.030), (1, -.045)): goal[cuff & (side == s)] += np.array([s * WAY[0] * pulls, 0, WAY[2] * pulls + (-.085 if s < 0 else -.12)])
goal[loop] += np.c_[-side[loop] * .030, 0 * side[loop], .006 * side[loop]]
o.shape_key_add(name='Basis')
key = o.shape_key_add(name='held')
key.data.foreach_set('co', goal.astype(np.float32).ravel())
key.value = 0
key.keyframe_insert('value', frame=1)
key.value = 1
key.keyframe_insert('value', frame=25)
o.vertex_groups.new(name='pin').add(np.nonzero(cuff | loop)[0].tolist(), 1, 'REPLACE')
stiff = np.maximum((v[:, 2] > .01) * (r[:, 0] < .13) * 1., (r[:, 0] < .034) * (v[:, 1] < 0) * .55)
stiff = np.maximum(stiff, (v[:, 2] < HEM + .02) * (r[:, 0] < .3) * .5)
group = o.vertex_groups.new(name='stiff')
for i in np.nonzero(stiff > .02)[0]: group.add([int(i)], float(stiff[i]), 'REPLACE')
waist = o.vertex_groups.new(name='waist')
for i in np.nonzero((np.abs(v[:, 2] - HEM - .05) < .035) & (r[:, 0] < .32))[0]: waist.add([int(i)], 1, 'REPLACE')
m = o.modifiers.new('cloth', 'CLOTH')
s, c = m.settings, m.collision_settings
s.quality, s.mass, s.air_damping, s.bending_model = 9, .10, 2.5, 'ANGULAR'
s.tension_stiffness = s.compression_stiffness = 22
s.shear_stiffness, s.bending_stiffness, s.bending_stiffness_max = 6, .35, 6
s.tension_damping = s.compression_damping = s.shear_damping = 6
s.vertex_group_mass, s.vertex_group_bending, s.pin_stiffness = 'pin', 'stiff', 1
# A cord once ran through the waist and still draws it together. Everywhere else the old cloth has gone slack.
s.vertex_group_shrink, s.shrink_min, s.shrink_max = 'waist', -.05, .27
c.use_collision, c.use_self_collision, c.self_distance_min, c.self_friction = False, True, .0026, 2
m.point_cache.frame_end = LAST
for f in range(1, LAST + 1):
    bpy.context.scene.frame_set(f)
    if f % 15 == 0: print('frame', f, flush=True)
got = arrays(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())[0]
np.savez(os.path.join(HERE, 'work', 'jacket.npz'), rest=v, hung=got, quads=q)
print('MADE jacket', got.min(0).round(2), got.max(0).round(2))
