"""The hand that rises out of the vat once more: a thin forearm and hand, skin like old bark, with bones so that it can close.

    blender -b -t 3 --python hand.py -- [draft]

Stands upright with the wrist at 0 and the palm to the front (-Y, +Z in the game); the thumb is on the right as one looks at the palm.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soft import *                                                            # noqa: F403
from mathutils import Vector

DRAFT = 'draft' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
mm = .001


def finger(root, side, bend, lengths):
    """Joints of a finger, from the knuckle to the tip. side: degrees towards the thumb, bend: degrees at each joint."""
    p, joints, total = V(*root) * mm, [V(*root) * mm], 0
    for long, b in zip(lengths, bend):
        total += math.radians(b)
        s = math.radians(side)
        way = V(math.sin(s) * math.cos(total), -math.sin(total), math.cos(s) * math.cos(total))
        p = p + way * long * mm
        joints.append(p)
    return joints


FINGERS = {
    'index': (finger((27, 1, 93), 8, (6, 12, 8), (43, 26, 20)), (9.8, 7.5, 8.9, 6.6, 7.5, 5.7)),
    'middle': (finger((5, 4, 98), 1, (3, 10, 8), (48, 30, 21)), (10.2, 7.7, 9.2, 6.8, 7.7, 5.8)),
    'ring': (finger((-16, 3, 92), -6, (7, 14, 8), (44, 28, 21)), (9.6, 7.3, 8.8, 6.5, 7.4, 5.6)),
    'little': (finger((-33, 0, 82), -13, (10, 14, 10), (36, 22, 18)), (8.6, 6.4, 7.5, 5.6, 6.4, 4.9)),
    'thumb': ([V(20, -10, 20) * mm, V(49, -24, 52) * mm, V(66, -31, 84) * mm, V(77, -36, 111) * mm], (12.5, 9.2, 10.4, 7.9, 8.9, 6.4)),
}
WRISTS = [V(13, 3, 10) * mm, V(4, 4, 11) * mm, V(-6, 4, 11) * mm, V(-15, 2, 9) * mm]


def bony(p, joints, radii):
    """A finger: thick at the joints, thin between them, with a flatter pad on the inside."""
    d = None
    for i in range(3):
        a, b = joints[i], joints[i + 1]
        middle = (a + b) / 2
        ra, rm, rb = radii[2 * i] * mm, radii[2 * i + 1] * mm, (radii[2 * i + 2] if i < 2 else radii[5] * .92) * mm
        if i == 2:
            rm = radii[5] * 1.06 * mm
        part = join(cone(p, a, middle, ra, rm), cone(p, middle, b, rm, rb), 4 * mm)
        inside = V(0, -1, 0) - (b - a) * (V(0, -1, 0) @ (b - a)) / ((b - a) @ (b - a))
        pad = cone(p, a + (b - a) * .30 + inside * rm * .30, a + (b - a) * .74 + inside * rm * .34, rm * .72, rm * .72)
        part = join(part, pad, 4 * mm)
        d = part if d is None else join(d, part, 2.5 * mm)
    return d


def arm(p):
    """Forearm and wrist, wider than deep."""
    side = V(0, 1, 0)
    wrist = cone(p, V(0, 0, 14) * mm, V(0, 0, -46) * mm, 25 * mm, 23.5 * mm, (side, .66))
    lower = cone(p, V(0, 0, -40) * mm, V(-4, 2, -360) * mm, 23 * mm, 43 * mm, (side, .80))
    muscle = egg(p, V(8, -6, -230) * mm, V(27, 25, 105) * mm)
    return join(join(wrist, lower, 14 * mm), muscle, 16 * mm)


def hand(p):
    d = arm(p)
    names = list(FINGERS)
    palm = egg(p, V(-3, -3, 52) * mm, V(40, 12, 50) * mm)
    palm = join(palm, egg(p, V(-29, -7, 34) * mm, V(12.5, 13, 34) * mm), 10 * mm)              # the ball below the little finger
    for name, wrist in zip(names[:4], WRISTS):
        knuckle = FINGERS[name][0][0]
        palm = join(palm, cone(p, wrist, knuckle, 7.5 * mm, 8.8 * mm), 7 * mm)
        palm = join(palm, cone(p, wrist + V(0, 9, -30) * mm, knuckle + V(0, 8.0, -4) * mm, 1.7 * mm, 2.3 * mm), 4 * mm)      # sinew on the back
        palm = join(palm, egg(p, knuckle + V(0, -10, -4) * mm, V(8.5, 5, 7) * mm), 7 * mm)      # pads below the fingers
    d = join(d, palm, 13 * mm)
    a, b = FINGERS['thumb'][0][:2]
    d = join(d, cone(p, a + V(-3, -1, 4) * mm, a + (b - a) * .72 + V(-3, 1, 0) * mm, 13.5 * mm, 11 * mm), 12 * mm)              # the ball of the thumb
    d = join(d, egg(p, V(-22, 9, -14) * mm, V(8, 7, 9) * mm), 7 * mm)                           # the end of the elbow bone
    d = join(d, egg(p, V(20, 0, -6) * mm, V(7, 8, 12) * mm), 8 * mm)
    for x, k, r in ((-3, .0, 2.6), (6, .4, 2.1), (-14, .7, 1.8)):                                 # sinews inside the wrist
        d = join(d, cone(p, V(x * .7, -13.5, 6) * mm, V(x * 1.3, -19.5, -105) * mm, r * .8 * mm, r * mm), 5 * mm)
    for name in names:
        d = join(d, bony(p, *FINGERS[name]), (7 if name == 'thumb' else 5) * mm)
    return d


def fingers_near(p):
    return np.stack([np.min([np.linalg.norm(p - a - np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a), axis=1) for a, b in zip(j[:-1], j[1:])], axis=0) for j, _ in FINGERS.values()], 1)


def creased(p, n):
    """Folds across the inside of the joints and the lines of the palm, as depth."""
    deep = np.zeros(len(p))
    inside = smooth(.15, .75, -n[:, 1])
    outside = smooth(.2, .8, n[:, 1])
    near = fingers_near(p)
    own = near.argmin(1)
    for i, (joints, radii) in enumerate(FINGERS.values()):
        here = (own == i) & (near[:, i] < 16 * mm)
        for k in (0, 1, 2):
            way = joints[k + 1] - joints[k]
            way = way / np.linalg.norm(way)
            s = (p - joints[k]) @ way
            wave = .5 * mm * np.sin(p[:, 0] / (2.2 * mm))
            if k > 0:
                for shift, d in ((0, 1.), (2.6, .55), (-2.4, .5)):
                    deep += here * inside * d * .9 * mm * np.exp(-((s + wave - shift * mm) / (.62 * mm)) ** 2)
                for shift in np.arange(-5, 5.1, 1.7):
                    deep += here * outside * .5 * mm * np.exp(-((s + wave * 1.5 - shift * mm) / (.5 * mm)) ** 2)
            elif i < 4:
                deep += here * inside * .8 * mm * np.exp(-((s - 13 * mm + wave) / (.7 * mm)) ** 2)
    x, z = p[:, 0] / mm, p[:, 2] / mm
    for line in ([(27, 72), (14, 66), (6, 48), (6, 26), (10, 12)], [(29, 74), (10, 64), (-14, 50), (-30, 40)], [(-38, 62), (-20, 66), (0, 76), (14, 88)], [(1, 60), (-1, 40), (2, 16)]):
        far = np.full(len(p), 99.)
        for a, b in zip(line[:-1], line[1:]):
            a, b = V(*a), V(*b)
            q = np.stack([x, z], 1) - a
            t = np.clip((q @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
            far = np.minimum(far, np.linalg.norm(q - t[:, None] * (b - a), axis=1))
        deep += inside * (own_palm(near)) * 1.1 * mm * np.exp(-(far / .9) ** 2)
    for z0 in (4, 0.5, -5):
        deep += inside * .8 * mm * np.exp(-((z - z0 - .05 * x * x / 10 + 1.2 * np.sin(x / 5)) / .8) ** 2) * (np.abs(x) < 26)
    return deep


def own_palm(near):
    return smooth(8 * mm, 13 * mm, near[:, :4].min(1))


def nail(p):
    """How much of a nail is here: only at the backs of the ends."""
    near, out = fingers_near(p), np.zeros(len(p))
    own = near.argmin(1)
    for i, (joints, radii) in enumerate(FINGERS.values()):
        a, b = joints[2], joints[3]
        way = (b - a) / np.linalg.norm(b - a)
        s = (p - a) @ way / np.linalg.norm(b - a)
        back = V(0, 1, 0) - way * way[1]
        back /= np.linalg.norm(back)
        q = p - a - ((p - a) @ way)[:, None] * way
        up = q @ back / np.maximum(np.linalg.norm(q, axis=1), 1e-6)
        out = np.maximum(out, (own == i) * smooth(.42, .47, s) * smooth(.55, .68, up))
    return out


print('SHAPE')
rough, quads = surface(hand, V(-62, -62, -330) * mm, V(98, 52, 225) * mm, (1.6 if DRAFT else .85) * mm)
rough, n = rough, normals_of(hand, rough, .6 * mm)
print('POINTS', len(rough))
p0 = rough
long = p0 * (1, 1, .22)                                                       # along the arm everything is drawn out
folds = fbm(long + 5, 5 * mm, 3)
bark = cells(p0 * (1, 1, .55), 4.6 * mm)
scale = cells(p0 + 1, 2.0 * mm, 7)
big = fbm(p0, 26 * mm, 4)
sound = own_palm(fingers_near(p0)) * smooth(0, .6, -n[:, 1]) * smooth(-.02, .01, p0[:, 2])
nails = nail(p0)
crack = smooth(.16, .02, bark) * smooth(-.35, .35, big + .25)
fine = smooth(.12, .0, scale)
deep = creased(p0, n)
lift = (.55 * folds - .85 * crack * (1 - .5 * sound) - .16 * fine + .5 * big) * mm * (1 - .85 * nails) - deep * (1 - nails) + nails * .7 * mm
veins = np.exp(-(noise(p0 * (1, 1, .28) + 40, 15 * mm) / .055) ** 2) * smooth(-.01, -.05, p0[:, 2]) * smooth(-.1, .5, big + .2)
lift += veins * .9 * mm
p1 = p0 + n * lift[:, None]
# Colour: dried umber skin, paler where it stands out, near black in the cracks; what it was dipped in runs down from every fold.
dark, umber, ash, pale = srgb('17100b'), srgb('4a3424'), srgb('7d6650'), srgb('a08a70')
c = mix(umber, ash, smooth(-.5, .7, big + .5 * folds)[:, None])
c = mix(c, pale, (.65 * smooth(.25, .6, bark) * smooth(.1, .7, folds + big))[:, None])
scorched = smooth(.05, .45, fbm(p0 * (1, 1, .6) + 11, 34 * mm, 4) + .12)
c = mix(c, srgb('241812'), (.82 * scorched)[:, None])
c = mix(c, dark, np.clip(.85 * crack + .35 * fine + smooth(.2 * mm, .9 * mm, deep), 0, .95)[:, None])
c = mix(c, srgb('6a5a40'), (nails * .8)[:, None])
runs = smooth(.16, .5, fbm(p0 * (1, 1, .10) + 23, 9 * mm, 3) + .18 * smooth(.02, -.25, p0[:, 2]))
wet = np.clip(runs + .55 * crack * smooth(-.2, .3, big) + .5 * smooth(.3 * mm, .9 * mm, deep), 0, 1)
c = mix(c, srgb('41701c'), (.50 * wet)[:, None])
p1 += n * (.45 * mm * runs)[:, None]
orm = np.stack([np.clip(1 - .6 * crack - smooth(.2 * mm, 1. * mm, deep) * .5, .2, 1), np.clip(.62 + .16 * scorched - .46 * wet - .1 * nails, .10, 1), np.zeros(len(p0))], 1)
high = make('fine', p1, quads, {'colour': c, 'surface': orm})
low = thinned(high, 'film_vat_hand', 9000 if DRAFT else 26000)
low.data.name = 'vat_hand'
print('LOW', len(low.data.polygons))
look = baked(high, low, 1024 if DRAFT else 2048, 2.5 * mm)
look.name = 'vat_hand'
bpy.data.objects.remove(high)

# Bones: every finger closes about its own side.
frame = bpy.data.objects.new('film_vat_hand_bones', bpy.data.armatures.new('film_vat_hand_bones'))
bpy.context.scene.collection.objects.link(frame)
pick(frame)
bpy.ops.object.mode_set(mode='EDIT')
root = frame.data.edit_bones.new('arm')
root.head, root.tail = (0, 0, -.33), (0, 0, 0)
wrist = frame.data.edit_bones.new('palm')
wrist.head, wrist.tail, wrist.parent = (0, 0, 0), (0, 0, .09), root
for name, (joints, _) in FINGERS.items():
    before = wrist
    for k in range(3):
        b = frame.data.edit_bones.new(f'{name}_{k + 1}')
        b.head, b.tail, b.parent = joints[k], joints[k + 1], before
        way = Vector(joints[k + 1] - joints[k]).normalized()
        inward = Vector((-.72, -.62, .05)) if name == 'thumb' else Vector((0, -1, 0))
        inward = (inward - way * inward.dot(way)).normalized()                # where the finger goes when it closes
        b.align_roll(inward)                                                  # its own Z looks there, so X is the hinge
        before = b
bpy.ops.object.mode_set(mode='OBJECT')
q = np.array([v.co for v in low.data.vertices])
near = fingers_near(q)
share = np.exp(-(near - near.min(1, keepdims=True)) / (1.3 * mm))
share /= share.sum(1, keepdims=True)
left = np.ones(len(q))
weights = {}
for i, (name, (joints, radii)) in enumerate(FINGERS.items()):
    open_ = []
    for k in range(3):
        way = (joints[k + 1] - joints[k]) / np.linalg.norm(joints[k + 1] - joints[k])
        soft_ = radii[2 * k] * mm * (.95 if k == 0 else .62)
        open_.append(smooth(-soft_, soft_, (q - joints[k]) @ way))
    if name == 'thumb':
        open_[0] = open_[0] * smooth(34 * mm, 14 * mm, near[:, i])
    else:
        open_[0] = open_[0] * smooth(24 * mm, 14 * mm, near[:, i])
    a, b, c_ = open_[0] * share[:, i], open_[1], open_[2]
    weights[f'{name}_1'], weights[f'{name}_2'], weights[f'{name}_3'] = a * (1 - b), a * b * (1 - c_), a * b * c_
    left = left - a
hold = smooth(-.028, .012, q[:, 2])
weights['palm'], weights['arm'] = left * hold, left * (1 - hold)
for name, w in weights.items():
    g = low.vertex_groups.new(name=name)
    for v in np.nonzero(w > .004)[0]:
        g.add([int(v)], float(w[v]), 'REPLACE')
low.parent = frame
m = low.modifiers.new('bones', 'ARMATURE')
m.object = frame


def pose(*bend):
    def set_():
        for (name, _), b in zip(FINGERS.items(), bend):
            for k in range(3):
                bone = frame.pose.bones[f'{name}_{k + 1}']
                bone.rotation_mode = 'XYZ'
                bone.rotation_euler = (math.radians(b[k]), 0, 0)
        bpy.context.view_layer.update()
    return set_


if not DRAFT:
    keep('film_vat_hand', [low, frame])
flat = pose(*[(0, 0, 0)] * 5)
claw = pose((25, 55, 35), (15, 50, 35), (25, 60, 40), (30, 60, 40), (15, 25, 30))
fist = pose((70, 95, 50), (72, 98, 52), (74, 98, 52), (76, 95, 50), (35, 45, 40))
eye = V(.10, -.75, .16)
photograph('hand', [(eye, (0, 0, .01), 55, flat), (eye, (0, 0, .01), 55, claw), (eye, (0, 0, .01), 55, fist), ((0, .8, .15), (0, 0, .01), 55, flat), ((.12, -.32, .16), (.01, 0, .09), 50, flat), ((.12, -.32, .16), (.01, 0, .09), 50, claw)],
           [((-.6, -.5, .7), 14, (1, .95, .85), .3), ((.7, .4, .3), 12, (.6, 1, .5), .3), ((0, -.6, -.5), 5, (.4, 1, .3), .5)], sky=.03)
