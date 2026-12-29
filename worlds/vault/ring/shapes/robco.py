"""The three machines RobCo sold to the vault: the arbitration board over the fight, the loudspeaker under it, and the terminal that asks the questions.
They are built in full, lit and photographed from where the player's eyes are, and wear that photograph in the game. Runs inside Blender only:
bash look.sh is not for this one, see robco.sh. One unit is 1/70 metre when a machine hangs 150 units before the eyes.
"""
import math, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import kit
from kit import ball, box, pipe, turned
from strokes import GAP, SPACE, STROKES, TALL

EYE = 150.                                                               # how far before the eyes everything hangs
OLIVE, DARK, CREAM, BRASS, STEEL, RUBBER, RED = (.235, .25, .175), (.045, .047, .042), (.62, .56, .40), (.50, .34, .12), (.34, .34, .32), (.02, .02, .02), (.42, .035, .02)
AMBER, GREEN = (1., .36, .045), (.10, 1., .42)
FACES = Matrix.Rotation(math.pi / 2, 4, 'X')                             # whatever is turned on the lathe looks at the player

# ------------------------------------------------------------ surfaces
_made = {}
def _surface(name, make):
    if name not in _made:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        make(m.node_tree, m.node_tree.nodes['Principled BSDF'])
        _made[name] = m
    return _made[name]

def enamel(colour, metal=False):
    """Paint on sheet metal: rubbed off at the edges, chipped, dirty in the corners and streaked downwards."""
    def make(tree, look):
        n, link = tree.nodes, tree.links.new
        def node(kind, **inputs):
            made = n.new('ShaderNode' + kind)
            for key, value in inputs.items(): made.inputs[key.replace('_', ' ')].default_value = value
            return made
        def maths(how, a, b=0., clamp=True):
            made = n.new('ShaderNodeMath')
            made.operation = how
            made.use_clamp = clamp
            for k, value in enumerate((a, b)):
                made.inputs[k].default_value = value if isinstance(value, float) else 0
                None if isinstance(value, float) else link(value, made.inputs[k])
            return made.outputs[0]
        place = n.new('ShaderNodeNewGeometry')
        fine, rough, wide = (node('TexNoise', Scale=s, Detail=8., Roughness=.62) for s in (2.6, .75, .16))
        stretched = n.new('ShaderNodeMapping')
        stretched.inputs['Scale'].default_value = (2.2, 2.2, .16)
        streaks = node('TexNoise', Scale=1., Detail=5.)
        for t in (fine, rough, wide): link(place.outputs['Position'], t.inputs['Vector'])
        link(place.outputs['Position'], stretched.inputs['Vector'])
        link(stretched.outputs[0], streaks.inputs['Vector'])
        soft = node('Bevel', Radius=.42)
        soft.samples = 6
        dot = n.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        link(soft.outputs[0], dot.inputs[0])
        link(place.outputs['Normal'], dot.inputs[1])
        edge = maths('MULTIPLY', maths('SUBTRACT', 1., dot.outputs['Value']), 9.)
        chip = maths('MULTIPLY', maths('SUBTRACT', maths('ADD', maths('MULTIPLY', edge, .34), fine.outputs[0], False), .665, False), 22.)
        spot = maths('MULTIPLY', maths('SUBTRACT', rough.outputs[0], .628, False), 24.)
        bare = maths('MAXIMUM', chip, spot)
        shade = node('AmbientOcclusion', Distance=2.2)
        shade.samples = 8
        dirt = maths('POWER', shade.outputs['AO'], 1.6)
        paint = n.new('ShaderNodeMix')
        paint.data_type = 'RGBA'
        paint.inputs[6].default_value = (*[k * .62 for k in colour], 1)
        paint.inputs[7].default_value = (*[min(k * 1.22, 1) for k in colour], 1)
        link(wide.outputs[0], paint.inputs[0])
        run = n.new('ShaderNodeMix')
        run.data_type = 'RGBA'
        link(maths('MULTIPLY', maths('SUBTRACT', streaks.outputs[0], .56, False), 3.4), run.inputs[0])
        link(paint.outputs[2], run.inputs[6])
        run.inputs[7].default_value = (*[k * .42 + r for k, r in zip(colour, (.05, .022, .006))], 1)
        grime = n.new('ShaderNodeMix')
        grime.data_type = 'RGBA'
        link(dirt, grime.inputs[0])
        grime.inputs[6].default_value = (.022, .016, .010, 1)
        link(run.outputs[2], grime.inputs[7])
        under = n.new('ShaderNodeMix')
        under.data_type = 'RGBA'
        link(rough.outputs[0], under.inputs[0])
        under.inputs[6].default_value = (.17, .065, .022, 1)
        under.inputs[7].default_value = (.42, .40, .37, 1)
        whole = n.new('ShaderNodeMix')
        whole.data_type = 'RGBA'
        link(bare, whole.inputs[0])
        link(grime.outputs[2], whole.inputs[6])
        link(under.outputs[2], whole.inputs[7])
        link(whole.outputs[2], look.inputs['Base Color'])
        link(maths('MAXIMUM', bare, 1. if metal else 0.), look.inputs['Metallic'])
        link(maths('ADD', maths('MULTIPLY', fine.outputs[0], .35), .24 if metal else .30), look.inputs['Roughness'])
        bump = node('Bump', Strength=.35, Distance=.06)
        link(maths('SUBTRACT', maths('MULTIPLY', fine.outputs[0], .5), bare, False), bump.inputs['Height'])
        link(bump.outputs[0], look.inputs['Normal'])
    return _surface(f'enamel{colour}{metal}', make)

def shining(colour, strength):
    return _surface(f'shines{colour}{strength}', lambda tree, look: (setattr(look.inputs['Base Color'], 'default_value', (0, 0, 0, 1)), setattr(look.inputs['Emission Color'], 'default_value', (*colour, 1)), setattr(look.inputs['Emission Strength'], 'default_value', strength)))
def plain(colour, rough, metal=0., coat=0.):
    return _surface(f'plain{colour}{rough}{metal}{coat}', lambda tree, look: [setattr(look.inputs[k], 'default_value', v) for k, v in (('Base Color', (*colour, 1)), ('Roughness', rough), ('Metallic', metal), ('Coat Weight', coat), ('Coat Roughness', .06))])
def gem():
    return _surface('gem', lambda tree, look: [setattr(look.inputs[k], 'default_value', v) for k, v in (('Base Color', (.8, .03, .015, 1)), ('Emission Color', (1., .035, .01, 1)), ('Emission Strength', .95), ('Roughness', .1), ('Coat Weight', 1.))])
def glass(tint=(1, 1, 1), rough=.03):
    return _surface(f'glass{tint}', lambda tree, look: [setattr(look.inputs[k], 'default_value', v) for k, v in (('Base Color', (*tint, 1)), ('Roughness', rough), ('Transmission Weight', 1.), ('IOR', 1.25))])

def screen():
    """The dark glass of a picture tube: a little of its green is always there, more in the middle."""
    def make(tree, look):
        n, link = tree.nodes, tree.links.new
        at = n.new('ShaderNodeTexCoord')
        ball_ = n.new('ShaderNodeTexGradient')
        ball_.gradient_type = 'SPHERICAL'
        to = n.new('ShaderNodeMapping')
        to.inputs['Location'].default_value = (-1.1, -1.1, -1.1)
        to.inputs['Scale'].default_value = (2.2, 2.2, 2.2)
        link(at.outputs['Generated'], to.inputs['Vector'])
        link(to.outputs[0], ball_.inputs[0])
        ramp = n.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (.0016, .010, .005, 1)
        ramp.color_ramp.elements[1].color = (.004, .036, .016, 1)
        link(ball_.outputs[0], ramp.inputs[0])
        link(ramp.outputs[0], look.inputs['Emission Color'])
        look.inputs['Emission Strength'].default_value = 1.
        look.inputs['Base Color'].default_value = (.004, .008, .006, 1)
        look.inputs['Roughness'].default_value = .20
        look.inputs['Specular IOR Level'].default_value = .10
        look.inputs['Coat Weight'].default_value = .04
    return _surface('screen', make)

def worn(thing, surface):
    thing.data.materials.clear()
    thing.data.materials.append(surface)
    return thing

# ------------------------------------------------------------ shapes
def slab(low, high, surface, bevel=.5, steps=4):
    size = [b - a for a, b in zip(low, high)]
    thing = box(size, (1, 1, 1), [(a + b) / 2 for a, b in zip(low, high)], bevel)
    thing.modifiers['edge'].segments = steps
    return worn(thing, surface)

def cut(thing, low, high, bevel, sharp=False):
    """An opening with rounded corners. A sharp one keeps its raw edge, which some rim has to cover."""
    tool = box([b - a for a, b in zip(low, high)], (1, 1, 1), [(a + b) / 2 for a, b in zip(low, high)], bevel)
    tool.modifiers['edge'].segments = 5
    kit.parts[kit._now].remove(tool)
    tool.hide_render = True
    tool.display_type = 'WIRE'
    m = thing.modifiers.new('cut', 'BOOLEAN')
    m.object = tool
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    if not sharp: thing.modifiers.move(len(thing.modifiers) - 1, 0)
    return thing

def bulged(x, z, wide, tall, y, out, surface, cells=(48, 24)):
    """The front of a picture tube: a sheet that comes towards the eyes in its middle."""
    a, b = cells
    v, f = [], []
    for j in range(b + 1):
        for i in range(a + 1):
            s, t = 2 * i / a - 1, 2 * j / b - 1
            v.append((x + s * wide / 2, y - out * (1 - s ** 4) * (1 - t ** 4), z + t * tall / 2))
    for j in range(b):
        for i in range(a):
            k = j * (a + 1) + i
            f.append((k, k + 1, k + a + 2, k + a + 1))
    mesh = bpy.data.meshes.new('tube')
    mesh.from_pydata(v, [], f)
    mesh.update()
    return worn(kit._keep(mesh, (1, 1, 1), 0, True, 0), surface)

def raised(text, x, z, tall, y, surface, thick=.36, out=.22):
    """Letters of metal on a plate, x their middle."""
    scale = tall / TALL
    wide = sum(SPACE if k == ' ' else STROKES[k][0] + GAP * 2 for k in text) - GAP * 2
    at = -wide / 2
    for letter in text:
        if letter == ' ':
            at += SPACE
            continue
        for s in STROKES[letter][1]:
            p = np.clip(np.array(s, float), (0, 1), (STROKES[letter][0], TALL - 1))
            points = [(x + (at + u) * scale, y - out / 2, z + (w - TALL / 2) * scale) for u, w in p]
            worn(pipe(points, thick * tall / 4, (1, 1, 1), 8), surface)
        at += STROKES[letter][0] + GAP * 2

def hanging(points):
    """A cable through a few points, without a kink."""
    p = np.array([points[0], *points, points[-1]], float)
    t = np.linspace(0, 1, 9)[:-1, None]
    way = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.concatenate([*way, p[-1:]]).tolist()

def screw(x, z, y, r=.42):
    worn(turned([(r, 0), (r, .22), (r * .8, .34), (.01, .36)], (1, 1, 1), (x, y, z), 14, turn=FACES), enamel(STEEL, True))
    worn(box((r * 1.5, .1, r * .3), (0, 0, 0), (x, y - .36, z), .0, turn=Matrix.Rotation(x * 7 + z, 4, 'Y')), plain((.01, .01, .01), .8))
def knob(x, z, y, r):
    worn(turned([(r * 1.25, 0), (r * 1.25, .3), (r, .5), (r * .92, 1.7), (r * .7, 1.95), (.01, 2.)], (1, 1, 1), (x, y, z), 36, turn=FACES), plain(DARK, .32, 0, .4))
    worn(box((r * .18, .2, r * .9), (0, 0, 0), (x + r * .2, y - 2., z + r * .3), .03, turn=Matrix.Rotation(.6, 4, 'Y')), plain(CREAM, .5))

# ------------------------------------------------------------ the arbitration board
SEGMENTS, FIRST, PITCH = 20, 17.6, 3.1                                   # tubes on each side, where the innermost one stands, and how far apart they are
TUBES, NAMES = 4.35, -4.4                                                # height of the row of tubes and of the name screens
JEWELS = (71.4, 78.6)

def board(lit):
    body, trim = enamel(OLIVE), enamel(DARK)
    head = cut(slab((-15, -3.4, -10.8), (15, 9, 10.8), body, 1.5), (-11.6, -6, -5), (11.6, 3, 8.6), 1.6)
    slab((-13.2, 1.5, -6), (13.2, 3, 9.6), trim, .1)
    rim = cut(slab((-12.9, -4.1, -6.2), (12.9, -2.6, 9.7), trim, .55), (-11, -6, -4.5), (11, 0, 8.1), 1.4)
    bulged(0, 1.8, 23, 13.6, .7, 1.7, screen())
    slab((-8.2, -3.9, -10), (8.2, -3.2, -7), enamel(BRASS, True), .22)
    raised('ROBCO', 0, -8.5, 1.9, -3.95, plain((.03, .025, .02), .4))
    [knob(s * 11.4, -8.5, -3.4, .95) for s in (-1, 1)]
    for s in (-1, 1):
        side = lambda a, c: (min(s * a, s * c), max(s * a, s * c))
        wing = slab((side(14, 87)[0], -1.6, -8.6), (side(14, 87)[1], 7, 8.6), body, 1.2)
        a, c = side(FIRST - PITCH * .5 - .5, FIRST + PITCH * (SEGMENTS - .5) + .5)
        cut(wing, (a, -5, TUBES - 3.05), (c, 3.4, TUBES + 3.05), .7)
        a, c = side(16.4, 66.4)
        cut(wing, (a, -5, NAMES - 2.75), (c, 2.4, NAMES + 2.75), .9)
        a, c = side(16, 67)
        bulged((a + c) / 2, NAMES, c - a, 6., .9, .9, screen(), (96, 12))
        a, c = side(15, 81.6)
        slab((a, 3.2, 0), (c, 4, 8.2), plain((.012, .010, .008), .45), .05)
        cut(slab((side(15.9, 66.9)[0], -2.05, NAMES - 3.25), (side(15.9, 66.9)[1], -1.2, NAMES + 3.25), trim, .3), (side(17, 65.8)[0], -5, NAMES - 2.35), (side(17, 65.8)[1], 2, NAMES + 2.35), .8)
        for k in range(SEGMENTS):
            x = s * (FIRST + PITCH * k)
            profile = [(1.05, -2.35), (1.12, -2.), (1.12, 1.5), (.95, 2.05), (.5, 2.4), (.02, 2.5)]
            worn(turned(profile, (1, 1, 1), (x, .9, TUBES), 24), glass((1., .82, .55) if lit else (.75, .78, .76)))
            worn(turned([(1.25, -2.9), (1.25, -2.2), (1.1, -2.05)], (1, 1, 1), (x, .9, TUBES), 20), enamel(BRASS, True))
            wire = [(x + .42 * math.cos(a * .9), .9 + .42 * math.sin(a * .9), TUBES - 1.8 + a * .118) for a in range(30)]
            worn(pipe(wire, .13, (1, 1, 1), 6), shining(AMBER, 13.) if lit else plain((.10, .09, .08), .4, 1.))
            worn(pipe([(x, .9, TUBES - 2.2), (x, .9, TUBES + 1.9)], .30, (1, 1, 1), 8), shining((1., .24, .02), 5.) if lit else plain((.05, .045, .04), .5, 1.))
        for x in JEWELS:
            worn(turned([(2.55, 0), (2.55, .5), (2.1, .9), (1.95, .3)], (1, 1, 1), (s * x, -1.6, NAMES), 40, turn=FACES), enamel(BRASS, True))
            jewel = worn(turned([(1.95, .2), (1.85, .8), (1.4, 1.35), (.7, 1.65), (.02, 1.7)], (1, 1, 1), (s * x, -1.6, NAMES), 10, smooth=False, turn=FACES), gem() if lit else plain((.16, .008, .006), .10, 0, 1.))
        raised('POINTS', s * 75, NAMES + 3.75, .95, -1.6, plain(CREAM, .5), .30)
        raised('COMPOSURE', s * 25.5, .12, .95, -1.6, plain(CREAM, .5), .30)
        for z in (-6.8, -5.3, -3.8, -2.3):
            slab((side(82.4, 85.8)[0], -1.75, z), (side(82.4, 85.8)[1], -1.2, z + .7), plain((.008, .008, .008), .7), .1)
        for z in (6.9, -7.3): screw(s * 84.6, z, -1.6)
        screw(s * 84.6, .4, -1.6)
        worn(pipe([(s * 46, 3, 8), (s * 46, 3, 30)], 1.5, (1, 1, 1), 20), enamel(STEEL, True))
        worn(turned([(2.6, 0), (2.6, .7), (1.9, 1.1)], (1, 1, 1), (s * 46, 3, 8.4), 24), enamel(DARK))
        worn(pipe(hanging([(s * 27, 4, 7.5), (s * 25, 2, 10.6), (s * 19, 2, 12.4), (s * 13, 3, 11.6), (s * 10, 5, 9)]), .62, (1, 1, 1), 12), plain(RUBBER, .5))
    [screw(s * 13.3, z, -3.4, .36) for s in (-1, 1) for z in (9.6, -9.6)]

def speaker(lit):
    body, trim = enamel(OLIVE), enamel(DARK)
    cut(slab((-67, -1.6, -4.4), (67, 5, 4.4), body, 1.1), (-56.6, -5, -3.2), (64.6, 3, 3.2), .9, sharp=True)
    cut(slab((-57.3, -2.1, -3.8), (65.3, -1.2, 3.8), trim, .3), (-55.8, -5, -2.75), (63.8, 2, 2.75), .8)
    bulged(4, 0, 122, 7, .8, .8, screen(), (128, 12))
    worn(turned([(3.5, 0), (3.5, .7), (3.1, 1.), (2.95, .3), (.5, -.4)], (1, 1, 1), (-61.9, -1.6, 0), 44, turn=FACES), enamel(BRASS, True))
    for k in range(-3, 4):
        half = math.sqrt(2.9 ** 2 - (k * .8) ** 2)
        worn(pipe([(-61.9 - half, -2.2, k * .8), (-61.9 + half, -2.2, k * .8)], .2, (1, 1, 1), 8), enamel(STEEL, True))
    [screw(x, z, -1.6, .32) for x in (-66, 66) for z in (-3.4, 3.4)]

def terminal(lit):
    body, trim = enamel(OLIVE), enamel(DARK)
    cut(slab((-66, -4, -45), (66, 30, 45), body, 6., 8), (-57, -12, -31), (57, 12, 39), 5., sharp=True)
    cut(slab((-60, -6.2, -34), (60, -2, 42), trim, 2.2), (-55.5, -12, -29.5), (55.5, 4, 37.5), 5.)
    bulged(0, 4, 116, 72, 3., 5.6, screen(), (64, 48))
    slab((-24, -5.2, -42), (24, -3.4, -36.4), enamel(BRASS, True), .4)
    raised('ROBCO INDUSTRIES', 0, -39.2, 2.6, -5.25, plain((.03, .025, .02), .4), .33)
    [knob(x, -39, -4, 2.1) for x in (-52, -44)]
    worn(turned([(2.6, 0), (2.6, .7), (2.1, 1.), (2., .4)], (1, 1, 1), (50, -4, -39.2), 36, turn=FACES), enamel(BRASS, True))
    worn(turned([(2., .3), (1.7, 1.2), (.9, 1.8), (.02, 1.9)], (1, 1, 1), (50, -4, -39.2), 24, turn=FACES), gem())
    for x in range(30, 45, 2): slab((x, -4.2, -42), (x + 1, -3.4, -36.5), plain((.008, .008, .008), .7), .2)
    [screw(x, z, -4, .9) for x in (-62.6, 62.6) for z in (-41, 41)]

# name: builder, where its middle is over the eyes, half its size with a margin, and the size of its photograph
MACHINES = {'Board': (board, 37., (89., 13.), (2048, 300)), 'Speaker': (speaker, -44.4, (68.5, 5.2), (2048, 156)), 'Terminal': (terminal, 0., (67.5, 46.5), (1800, 1240))}

def photographed(name, lit, samples):
    build, high, half, size = MACHINES[name]
    kit.fresh()
    _made.clear()
    kit.part(name)
    build(lit)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    try:
        cards = bpy.context.preferences.addons['cycles'].preferences
        cards.compute_device_type = 'OPTIX'
        cards.get_devices()
        [setattr(d, 'use', d.type == 'OPTIX') for d in cards.devices]
        scene.cycles.device = 'GPU'
    except Exception as why: print('on the processor:', why)
    world = bpy.data.worlds.new('w')
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (.055, .058, .066, 1)
    def lamp(at, to, energy, wide, colour):
        light = bpy.data.lights.new('lamp', 'AREA')
        light.energy = energy
        light.size = wide
        light.color = colour
        thing = bpy.data.objects.new('lamp', light)
        thing.location = at
        thing.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(thing)
    lamp((-60, -120, 90), (0, 0, 0), 190000, 40, (1., .90, .74))
    lamp((90, -70, -70), (20, 0, 0), 42000, 60, (.62, .76, 1.))
    lamp((0, 30, 90), (0, 6, 5), 60000, 60, (1., .85, .62))
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    bpy.context.collection.objects.link(eye)
    scene.camera = eye
    eye.location = (0, -EYE, -high)
    eye.rotation_euler = (math.pi / 2, 0, 0)
    lens = eye.data
    lens.sensor_width = 36
    lens.lens = 36 * EYE / (2 * half[0])
    lens.shift_y = high / (2 * half[0])
    lens.clip_end = 1000
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.film_transparent = True
    scene.render.filepath = str(HERE.parent / 'obj' / f'robco-{name}{"On" if lit else ""}.png')
    bpy.ops.render.render(write_still=True)

def shaped(name):
    """What the photograph is put on: everything that stands out, as points and triangles."""
    graph = bpy.context.evaluated_depsgraph_get()
    vs, ts, count = [], [], 0
    for thing in kit.parts[name]:
        mesh = thing.evaluated_get(graph).to_mesh()
        mesh.calc_loop_triangles()
        m = np.array(thing.matrix_world)
        v = np.array([p.co[:] for p in mesh.vertices]) @ m[:3, :3].T + m[:3, 3]
        t = np.array([k.vertices[:] for k in mesh.loop_triangles])
        if np.linalg.det(m[:3, :3]) < 0: t = t[:, ::-1]
        vs.append(v)
        ts.append(t + count)
        count += len(v)
    return np.concatenate(vs), np.concatenate(ts)

if __name__ == '__main__':
    wanted, samples = sys.argv[sys.argv.index('--') + 1], int(sys.argv[sys.argv.index('--') + 2])
    name = wanted.removesuffix('On')
    photographed(name, wanted.endswith('On'), samples)
    if not wanted.endswith('On'):
        v, t = shaped(name)
        np.savez_compressed(HERE / f'robco-{name}.npz', v=v, t=t)
        print(name, len(t), 'triangles')
