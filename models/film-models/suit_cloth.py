"""Hangs the empty jumpsuit: a loose garment held by its cuffs and two loops at the shoulders falls slack under its own weight.
Writes suit.npz (rest places, hung places, quads)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

SIZE = float(ARGS[0]) if ARGS else .010
MASS = (float(ARGS[1]) if len(ARGS) > 1 else .012)
TIE = .055                                     # how far in from the end the rope goes round the sleeve
ARM_A, ARM_B = (.17, 0, -.075), (.84, 0, .035)  # rest line of a sleeve
AX = np.array(ARM_B) - np.array(ARM_A); AL = np.linalg.norm(AX); AX = AX / AL


def flat_limb(p, a, b, ra, rb, deep):
    """A limb whose section is an oval, thin from front to back."""
    q = p * vec(1, 1 / deep, 1)
    return limb(q, (a[0], a[1] / deep, a[2]), (b[0], b[1] / deep, b[2]), ra, rb) * min(1, deep) ** .5


def garment(p):
    q = p.copy(); q[:, 0] = np.abs(q[:, 0])
    deep = .46
    rows = np.array([(-.90, .235), (-.72, .265), (-.62, .262), (-.42, .225), (-.25, .245), (-.10, .235), (-.045, .19), (.0, .125), (.03, .085), (.2, .08)])
    half = np.interp(q[:, 2], rows[:, 0], rows[:, 1])
    y = q[:, 1] / deep
    body = np.sqrt((q[:, 0] / half) ** 2 + (y / half) ** 2 + 1e-9)
    body = (body - 1) * half * .62
    body = np.maximum(body, np.maximum(q[:, 2] - .10, -.80 - q[:, 2]))
    leg = flat_limb(q, (.128, 0, -.72), (.150, 0, -1.10), .122, .104, .5)
    leg = np.minimum(leg, flat_limb(q, (.150, 0, -1.10), (.158, 0, -1.62), .104, .092, .5))
    d = blend(body, leg, .03)
    gap = np.minimum(.006 - q[:, 0], -.84 - q[:, 2])          # the legs stay apart below the crotch
    d = np.maximum(d, gap)
    arm = flat_limb(q, ARM_A, np.array(ARM_B) + AX * .1, .108, .066, .5)
    return blend(d, arm, .05)


v, q = field_quads(garment, (-1.02, -.2, -1.8), (1.02, .2, .22), SIZE)
v = v.astype(np.float32); ax = np.abs(v[:, 0]); t = (np.stack([ax, v[:, 1], v[:, 2]], 1) - np.array(ARM_A)) @ AX
keep = (v[:, 2] < .078 - .25 * np.clip(-v[:, 1], -.02, .05)) & (v[:, 2] > -1.50) & ~((t > AL) & (v[:, 2] > -.3))
q = q[keep[q].all(1)]; used = np.unique(q); back = np.full(len(v), -1); back[used] = np.arange(len(used)); v, q = v[used], back[q]
# Relax the stair of the grid along the open edges.
me = bpy.data.meshes.new('suit'); bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('suit'); me.from_pydata(v.tolist(), [], q.tolist()); me.update()
edges = {}
for a in q:
    for i in range(4):
        e = tuple(sorted((int(a[i]), int(a[(i + 1) % 4])))); edges[e] = edges.get(e, 0) + 1
rim = [e for e, n in edges.items() if n == 1]; next_ = {}
for a, b in rim: next_.setdefault(a, []).append(b); next_.setdefault(b, []).append(a)
for _ in range(12):
    w = v.copy()
    for a, bs in next_.items(): w[a] = v[a] * .4 + .6 * v[bs].mean(0)
    v = w
print('CLOTH', len(v), len(q), 'loops at', len(rim), flush=True)
me.vertices.foreach_set('co', v.ravel())
o = bpy.data.objects.new('suit', me); bpy.context.collection.objects.link(o)

ax = np.abs(v[:, 0]); side = np.sign(v[:, 0]); t = (np.stack([ax, v[:, 1], v[:, 2]], 1) - np.array(ARM_A)) @ AX
cuff = (np.abs(t - (AL - TIE)) < .011) & (v[:, 2] > -.3)
loop = (np.abs(ax - .150) < .018) & (np.abs(v[:, 1]) < .035) & (v[:, 2] > -.08)
goal = v.copy()
# Cuffs: gathered in by the rope, pulled up and a little closer than the cloth is long.
tie = np.array(ARM_A) + AX * (AL - TIE); across = np.array([-AX[2], 0, AX[0]])
for s in (-1, 1):
    i = cuff & (side == s); r = np.stack([ax[i], v[i, 1], v[i, 2]], 1) - tie
    a, b = r @ across, r[:, 1]; g = np.arctan2(b / .5, a); n = r @ AX
    rad = .017 + .006 * np.cos(g * 6)
    up = np.array([.55, 0, .835]); cr = np.array([-up[2], 0, up[0]])      # the way the rope pulls
    new = np.array([.735, 0, .115 + (.012 if s > 0 else -.02)]) + n[:, None] * up + (rad * np.cos(g))[:, None] * cr + (rad * np.sin(g))[:, None] * np.array([0, 1, 0])
    new[:, 0] *= s; goal[i] = new
    i = loop & (side == s); goal[i] = v[i] + np.array([-s * .006, 0, -.022 - (.010 if s < 0 else 0)]); goal[i, 1] *= .4
pin = cuff | loop
o.shape_key_add(name='Basis'); k = o.shape_key_add(name='held'); k.data.foreach_set('co', goal.astype(np.float32).ravel())
k.value = 0; k.keyframe_insert('value', frame=1); k.value = 1; k.keyframe_insert('value', frame=32)
g = o.vertex_groups.new(name='pin'); g.add(np.nonzero(pin)[0].tolist(), 1, 'REPLACE')
stiff = np.clip((v[:, 2] - .012) / .015, 0, 1) * (np.abs(v[:, 0]) < .12)                     # collar, hems and the zip hold their form
stiff = np.maximum(stiff, (v[:, 2] < -1.455) * 1.); stiff = np.maximum(stiff, (np.abs(v[:, 0]) < .028) * (v[:, 1] > .02) * (v[:, 2] > -.75) * .5); stiff = np.maximum(stiff, (np.abs(v[:, 2] + .47) < .022) * (np.abs(v[:, 0]) < .3) * .6)
h = o.vertex_groups.new(name='stiff')
for i in np.nonzero(stiff > .02)[0]: h.add([int(i)], float(stiff[i]), 'REPLACE')
m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; c = m.collision_settings
s.quality = 10; s.mass = MASS; s.air_damping = 2.5; s.bending_model = 'ANGULAR'
s.tension_stiffness = s.compression_stiffness = 22; s.shear_stiffness = 9; s.bending_stiffness = 1.1; s.tension_damping = s.compression_damping = 6; s.shear_damping = 6; s.bending_damping = .5
s.vertex_group_mass = 'pin'; s.vertex_group_bending = 'stiff'; s.bending_stiffness_max = 14; s.pin_stiffness = 1
s.use_pressure = False
c.use_collision = False; c.use_self_collision = True; c.self_distance_min = .0024; c.self_friction = 2; c.collision_quality = 3
last = 140; m.point_cache.frame_end = last

sc = bpy.context.scene; import time; t0 = time.time()
for f in range(1, last + 1):
    sc.frame_set(f)
    if f % 20 == 0: print('frame', f, round(time.time() - t0), 's', flush=True)
got = arrays(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())[0]
np.savez(os.path.join(HERE, 'suit.npz'), rest=v, hung=got, quads=q, cuff=cuff, loop=loop)
print('HUNG', got.min(0), got.max(0))
