"""What everything is made of. Wear comes from the shape: edges by looking inwards, dirt by looking outwards, streaks by gravity."""
import bpy, os, math, numpy as np
from boss_kit import Net, rgb, turn, move
from hall import wall, W, CX, CY
HERE = os.path.dirname(os.path.abspath(__file__))
# picture, where (its own x to the right, z up, y through), width, height, reach, materials, colour, strength
MARKS = [('door', wall(0) @ move(0, -.2, 1.95), 3.6, 3.6, .35, ('door',), 'e4dabb', .95),
         ('swing', move(0, 5.2, 0) @ turn('X', -90), 4.9, 2.45, .05, ('floor',), 'c9a23a', .62), ('way', move(0, 3.95, 0) @ turn('X', -90), 1.5, 2.0, .05, ('floor',), 'cfc6a8', .7),
         ('tracks', turn('Z', -45) @ move(0, 5.3, 0) @ turn('X', -90), 2.5, 3.2, .05, ('floor',), '14120f', .7), ('tracks', turn('Z', -38) @ move(.3, 5.0, 0) @ turn('X', -90), 2.5, 3.6, .05, ('floor',), '14120f', .45),
         ('boots', wall(4) @ move(-2.02, 0, 1.75), .95, .34, .06, ('concrete',), 'd8ceb0', .75), ('fluids', wall(5) @ move(1.25, 0, 2.98), 1.7, .30, .06, ('concrete',), 'd8ceb0', .75), ('grease', wall(5) @ move(-1.9, 0, 2.60), 1.1, .30, .06, ('concrete',), '9c3a22', .8), ('load', wall(6) @ move(1.95, 0, 2.25), 1.35, .28, .06, ('concrete',), 'd8ceb0', .75),
         ('honk', wall(7) @ move(0, .1, 1.72), 1.7, .44, .09, ('shutter',), 'e0d6b6', .85), ('chevron', wall(7) @ move(0, .1, .80), 2.7, .90, .09, ('shutter',), '1b1916', .8),
         ('stripes', move(0, -3.30, .52) @ turn('X', 0), 3.44, .215, .05, ('orange',), '1b1916', .85), ('stripes', move(0, -5.62, .52), 3.44, .215, .05, ('orange',), '1b1916', .85), ('stripes', wall(7) @ move(0, -.40, 3.05), 3.3, .20, .12, ('orange',), '1b1916', .85),
         ('clear', wall(0) @ move(-1.80, -.50, 2.598) @ turn('Z', -7.4) @ turn('Y', 1.2), .74, .16, .14, ('orange',), 'e4dabb', .9),]
images = {}
def picture(name, data=True):
    if name not in images: images[name] = bpy.data.images.load(f'{HERE}/art/{name}.png'); images[name].colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return images[name]

class Skin(Net):
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; super().__init__(s.m); s.P = s.n('NewGeometry').outputs['Position']; s.L = s.n('Attribute', attribute_name='loc').outputs['Vector']; q = s.n('SeparateXYZ'); s.link(s.P, q.inputs[0]); s.z = q.outputs[2]; s.py = q.outputs[1]; q = s.n('SeparateXYZ'); s.link(s.L, q.inputs[0]); s.lx, s.ly, s.lz = q.outputs
        s.big, s.mid, s.fine = s.noise(s.P, 1.1, 5), s.noise(s.P, 7., 7, .62), s.noise(s.P, 60, 4, .6); s.patch = s.noise(s.P, 3.1, 6, .6); s.run = s.noise(s.P, 1., 5, .62, (17, 17, .55)); s.fall = s.noise(s.P, 1., 4, .6, (55, 55, 2.2))
    def far(s, reach, inside=False, samples=6):
        q = s.n('AmbientOcclusion', samples=samples, inside=inside, only_local=inside); q.inputs['Distance'].default_value = reach; return s.math('SUBTRACT', 1., q.outputs['AO'])
    def mul(s, a, b): return s.math('MULTIPLY', a, b)
    def plus(s, a, b): return s.math('ADD', a, b)
    def marks(s, col, kind, bare):
        """Stencils sprayed on this surface, worn off where the ground is bare."""
        wet = 0.
        for pic, at, w, h, reach, mats, tone, strong in MARKS:
            if kind not in mats: continue
            m = np.linalg.inv(at); k = s.n('VectorTransform') if False else None; d = []
            for row, o in ((m[0], 0), (m[1], 0), (m[2], 0)): q = s.n('VectorMath', operation='DOT_PRODUCT'); s.link(s.P, q.inputs[0]); q.inputs[1].default_value = row[:3]; d.append(s.plus(q.outputs['Value'], float(row[3])))
            c = s.n('CombineXYZ'); s.link(s.plus(s.math('DIVIDE', d[0], w), .5), c.inputs[0]); s.link(s.plus(s.math('DIVIDE', d[2], h), .5), c.inputs[1]); t = s.n('TexImage', extension='CLIP'); t.image = picture(pic); s.link(c.outputs[0], t.inputs[0])
            on = s.mul(t.outputs[0], s.math('LESS_THAN', s.math('ABSOLUTE', d[1]), reach)); worn = s.ramp(s.plus(s.mul(s.mid, .75), s.mul(s.fine, .25)), .70, .52); on = s.mul(s.mul(on, worn), s.mul(s.math('SUBTRACT', 1., bare), strong)); col = s.mix(col, rgb(tone), on)
        return col
    def done(s, col, metal, rough, high, strength=1.):
        s.for_game(col, metal, rough); b = s.n('BsdfPrincipled'); b.name = 'SEEN'; s.link(col, b.inputs['Base Color']); s.link(metal, b.inputs['Metallic']); s.link(s.math('MINIMUM', s.math('MAXIMUM', rough, .12), .97), b.inputs['Roughness']); q = s.n('Bump'); q.inputs['Strength'].default_value = strength; q.inputs['Distance'].default_value = 1; s.link(high, q.inputs['Height']); r = s.n('Bevel', samples=4); r.inputs[0].default_value = .005; s.link(r.outputs[0], q.inputs['Normal']); s.link(q.outputs[0], b.inputs['Normal']); o = s.n('OutputMaterial', name='OUT'); s.link(b.outputs[0], o.inputs[0]); return s.m
    def for_game(s, col, metal, rough):
        """What the game's own shading asks for: a colour, and how much a place shines."""
        e = s.n('Emission', name='COLOUR'); s.link(col, e.inputs[0]); smooth = s.math('SUBTRACT', 1., rough, clamp=True); shine = s.plus(s.mul(smooth, s.mul(metal, .85)), s.mul(s.mul(smooth, smooth), .35)); q = s.n('Emission', name='SHINE'); s.link(shine, q.inputs[0])
    def dirt(s, col, rough, metal, amount=.75, reach=.25):
        """Grime in the hollows, running down, and mud near the floor."""
        hollow = s.far(reach); g = s.mul(s.ramp(s.plus(hollow, s.mul(s.math('SUBTRACT', s.mid, .5), 1.1)), .25, .85), amount); r = s.mul(s.mul(s.ramp(s.fall, .54, .70), s.ramp(s.big, .40, .60)), .55 * amount); low = s.mul(s.ramp(s.plus(s.z, s.mul(s.patch, .7)), .30, 1.0, 1., 0.), .55); d = s.math('MAXIMUM', s.math('MAXIMUM', g, r), low)
        return s.mix(col, s.mix(rgb('14110d'), rgb('3f3223'), s.ramp(s.patch, .4, .65)), d), s.plus(rough, s.mul(d, .30)), s.mul(metal, s.math('SUBTRACT', 1., s.mul(d, .85))), d

def concrete(name, tone='6f675b', alt='4c463d', floor=False):
    s = Skin(name); col = s.mix(rgb(tone), rgb(alt), s.ramp(s.plus(s.mul(s.big, .6), s.mul(s.patch, .4)), .38, .62)); col = s.mix(col, rgb('8d8473'), s.mul(s.ramp(s.mid, .54, .72), .45))
    if floor:
        c = s.n('CombineXYZ'); jx = s.math('PINGPONG', s.lx, .95); jy = s.math('PINGPONG', s.ly, .95); joint = s.math('MAXIMUM', s.ramp(jx, .012, .004), s.ramp(jy, .012, .004)); board = 0.; hole = 0.
    else:
        jx = s.math('PINGPONG', s.plus(s.lx, .71), .71); jz = s.math('PINGPONG', s.lz, .54); joint = s.math('MAXIMUM', s.ramp(jx, .013, .005), s.ramp(jz, .013, .005)); board = s.noise(s.L, 1., 3, .5, (.7, .7, 46))
        a, b = s.math('PINGPONG', s.lx, .355), s.math('PINGPONG', s.plus(s.lz, .27), .27); r = s.math('SQRT', s.plus(s.mul(a, a), s.mul(b, b))); hole = s.ramp(r, .024, .017); ring_ = s.mul(s.ramp(r, .16, .02), s.ramp(s.patch, .42, .60))
    # cracks, only here and there
    bend = s.n('VectorMath', operation='ADD'); s.link(s.P, bend.inputs[0]); n = s.n('TexNoise'); n.inputs['Scale'].default_value = 3.; s.link(s.P, n.inputs['Vector']); q = s.n('VectorMath', operation='SCALE'); s.link(n.outputs[1], q.inputs[0]); q.inputs['Scale'].default_value = .5; s.link(q.outputs[0], bend.inputs[1]); v = s.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value = .85; s.link(bend.outputs[0], v.inputs['Vector']); there = s.ramp(s.big, .56, .63); crack = s.mul(s.mul(s.ramp(v.outputs[0], .0055, .001), there), .8); near = s.mul(s.ramp(v.outputs[0], .07, .0), there)
    pits = s.ramp(s.noise(s.P, 34, 2, .5), .66, .74); edge = s.far(.02, True); chip = s.ramp(s.plus(s.mul(edge, 1.1), s.mul(s.mid, .8)), .78, .84); col = s.mix(col, rgb('a0967f'), s.mul(chip, .7)); bare = chip
    if floor:
        path = s.ramp(s.patch, .44, .62); col = s.mix(col, rgb('7d7362'), s.mul(path, .5)); oil = s.mul(s.ramp(s.noise(s.P, 1.7, 5, .55), .58, .66), .85); col = s.mix(col, rgb('15120e'), oil); scuff = s.ramp(s.noise(s.P, 1., 5, .7, (3, 40, 3)), .62, .74); col = s.mix(col, rgb('998e79'), s.mul(scuff, .3)); col = s.marks(col, 'floor', bare)
        damp = s.ramp(s.noise(s.P, .55, 4, .5), .52, .60); rough = s.math('SUBTRACT', .74, s.plus(s.mul(damp, .46), s.mul(oil, .22))); col = s.mix(col, s.mix(col, rgb('000000'), .55), s.mul(damp, .85)); col = s.mix(col, rgb('0e0c0a'), s.math('MAXIMUM', s.mul(joint, .9), s.mul(crack, .8))); hollow = s.far(.5); col = s.mix(col, rgb('120f0c'), s.mul(s.ramp(s.plus(hollow, s.mul(s.math('SUBTRACT', s.mid, .5), .9)), .20, .8), .85)); high = s.plus(s.mul(s.mul(s.mid, .006), s.math('SUBTRACT', 1., s.mul(damp, .9))), s.plus(s.mul(s.fine, .0011), s.mul(s.math('MAXIMUM', joint, crack), -.009))); return s.done(col, 0., rough, high)
    col = s.mix(col, rgb('3b352d'), s.mul(s.ramp(board, .52, .60), .22)); col = s.marks(col, 'concrete', bare)
    wet = s.mul(s.ramp(s.run, .50, .66), s.ramp(s.plus(s.big, s.mul(s.z, .035)), .46, .62)); col = s.mix(col, rgb('1f1b16'), s.mul(wet, .80)); rust = s.mul(s.ramp(s.fall, .56, .68), s.ramp(s.patch, .52, .64)); col = s.mix(col, rgb('6d3a1a'), s.mul(rust, .75)); salt = s.mul(s.mul(near, s.ramp(s.fall, .48, .66)), .45); col = s.mix(col, rgb('b8b09c'), s.mul(salt, .7)); col = s.mix(col, rgb('6d3a1a'), s.mul(ring_, .28))
    hollow = s.far(.5); col = s.mix(col, rgb('15120e'), s.mul(s.ramp(s.plus(hollow, s.mul(s.math('SUBTRACT', s.mid, .5), .9)), .22, .85), .85)); low = s.ramp(s.plus(s.z, s.mul(s.patch, 1.5)), .75, 1.7, 1., 0.); col = s.mix(col, s.mix(rgb('1c1a12'), rgb('2c3020'), s.ramp(s.mid, .45, .6)), s.mul(low, .82)); col = s.mix(col, rgb('0d0b09'), s.math('MAXIMUM', s.math('MAXIMUM', s.mul(joint, .75), s.mul(crack, .9)), s.mul(hole, .85)))
    high = s.plus(s.plus(s.mul(s.mid, .006), s.mul(s.fine, .0012)), s.plus(s.plus(s.mul(board, .0035), s.mul(pits, -.004)), s.mul(s.math('MAXIMUM', s.math('MAXIMUM', joint, crack), s.mul(hole, 2.)), -.012))); return s.done(col, 0., s.math('SUBTRACT', .86, s.mul(wet, .42)), high)

def paint(name, tone, alt, chips=.0, under='5a2f1c', gloss=.42, rust=.6, dirt=.75, marks=None, fade=.25):
    """Paint over primer over iron: chipped on edges, scratched, streaked with rust below every chip."""
    s = Skin(name); col = s.mix(rgb(tone), rgb(alt), s.ramp(s.plus(s.mul(s.big, .55), s.mul(s.patch, .45)), .40, .60)); edge = s.far(.018, True); col = s.mix(col, rgb('cfc4a4'), s.mul(s.plus(s.ramp(s.mid, .50, .74), s.ramp(edge, .1, .6)), fade * .5)); col = s.marks(col, marks or name, 0.)
    scratch = s.math('MAXIMUM', s.ramp(s.noise(s.P, 1., 3, .7, (2.2, 90, 14)), .685, .72), s.ramp(s.noise(s.P, 1., 3, .7, (80, 5, 60)), .70, .74)); worn = s.plus(s.plus(s.mul(edge, 1.05), s.mul(s.mid, .85)), s.plus(s.mul(s.math('SUBTRACT', s.patch, .5), .8), chips)); chip = s.math('MAXIMUM', s.ramp(worn, .655, .675), s.mul(scratch, .55)); core = s.ramp(worn, .70, .725)
    halo = s.mul(s.ramp(worn, .56, .66), s.math('SUBTRACT', 1., core)); col = s.mix(col, rgb('6b3a1c'), s.mul(halo, .35 * rust)); col = s.mix(col, rgb(under), chip); iron = s.mix(rgb('4a443b'), rgb('a39a8a'), s.ramp(edge, .3, .85)); iron = s.mix(iron, rgb('5a3018'), s.mul(s.ramp(s.fine, .48, .62), rust)); col = s.mix(col, iron, core); runs = s.mul(s.mul(s.ramp(s.fall, .55, .68), s.ramp(s.patch, .48, .62)), rust); col = s.mix(col, rgb('63351a'), s.mul(runs, .7))
    rough = s.plus(gloss, s.plus(s.mul(s.math('SUBTRACT', s.fine, .5), .3), s.mul(s.ramp(s.patch, .4, .6), .12))); col, rough, metal, d = s.dirt(col, rough, s.mul(core, .8), dirt); return s.done(col, metal, rough, s.plus(s.plus(s.mul(chip, -.0011), s.mul(s.mid, .0022)), s.mul(s.fine, .0003)))

def metal(name, tone, alt, bright, rough=.42, rust=.5, green=0., grain=.0025, dirt=.7, cast=False):
    s = Skin(name); col = s.mix(rgb(tone), rgb(alt), s.ramp(s.plus(s.mul(s.big, .5), s.mul(s.patch, .5)), .38, .62)); edge = s.far(.016, True); worn = s.ramp(s.plus(s.mul(edge, .95), s.mul(s.mid, .55)), .52, .88); col = s.mix(col, rgb(bright), worn); col = s.marks(col, name, 0.)
    spots = s.mul(s.ramp(s.plus(s.mul(s.mid, .6), s.mul(s.patch, .4)), .47, .60), rust); tone2 = s.mix(rgb('3d2213'), rgb('8a4a1e'), s.ramp(s.fine, .40, .62)); col = s.mix(col, tone2, spots); runs = s.mul(s.mul(s.ramp(s.fall, .54, .68), s.ramp(s.big, .42, .56)), rust); col = s.mix(col, rgb('7a421c'), s.mul(runs, .7))
    if cast: salt = s.mul(s.ramp(s.run, .56, .68), s.ramp(s.patch, .50, .62)); col = s.mix(col, rgb('8f8672'), s.mul(salt, .40)); wet = s.mul(s.ramp(s.run, .44, .32), s.ramp(s.big, .50, .62)); col = s.mix(col, rgb('0f0d0b'), s.mul(wet, .7))
    if green: g = s.mul(s.ramp(s.plus(s.mul(s.patch, .7), s.mul(s.far(.08), .4)), .46, .66), green); col = s.mix(col, rgb('4f7a68'), g); spots = s.math('MAXIMUM', spots, g)
    r = s.plus(s.math('SUBTRACT', rough, s.mul(worn, .12)), s.plus(s.mul(spots, .36), s.mul(s.math('SUBTRACT', s.fine, .5), .22))); col, r, m, d = s.dirt(col, r, s.math('SUBTRACT', .95, s.mul(spots, .85)), dirt); return s.done(col, m, r, s.plus(s.mul(s.mid, grain), s.plus(s.mul(s.fine, grain * .35), s.mul(spots, .0006))))

def tread():
    """Chequer plate: raised lozenges, bright where boots go."""
    s = Skin('tread'); def_ = []
    for turn_ in (0, 1):
        x, y = s.lx, s.ly; o = turn_ * .5; a = s.math('PINGPONG', s.plus(s.math('DIVIDE', x, .06), o), 1.) if False else None
    u = s.math('DIVIDE', s.lx, .034); v = s.math('DIVIDE', s.ly, .034); q = s.n('CombineXYZ'); cu, cv = s.math('FLOOR', u), s.math('FLOOR', v); odd = s.math('MODULO', s.math('ABSOLUTE', s.plus(cu, cv)), 2.); fu, fv = s.math('SUBTRACT', s.math('SUBTRACT', u, cu), .5), s.math('SUBTRACT', s.math('SUBTRACT', v, cv), .5); p, w = s.plus(fu, fv), s.math('SUBTRACT', fu, fv); long = s.plus(s.mul(p, odd), s.mul(w, s.math('SUBTRACT', 1., odd))); short = s.plus(s.mul(w, odd), s.mul(p, s.math('SUBTRACT', 1., odd))); r = s.plus(s.mul(s.mul(long, long), 1.25), s.mul(s.mul(short, short), 14.)); loz = s.ramp(r, .62, .34)
    way = s.ramp(s.math('ABSOLUTE', s.plus(s.lx, s.mul(s.math('SUBTRACT', s.patch, .5), .8))), .75, .15); col = s.mix(rgb('3a3631'), rgb('2a2723'), s.ramp(s.patch, .4, .6)); rust = s.mul(s.ramp(s.plus(s.mid, s.mul(s.patch, .4)), .66, .80), s.math('SUBTRACT', 1., s.mul(way, .8))); top = s.mul(loz, s.plus(.35, s.mul(way, .65))); col = s.mix(col, rgb('a89f90'), s.mul(top, .85)); col = s.mix(col, rgb('6a3a1c'), s.mul(rust, .8)); col = s.mix(col, rgb('0f0d0b'), s.mul(s.math('SUBTRACT', 1., loz), s.mul(s.ramp(s.mid, .42, .6), .65))); col, r2, m, d = s.dirt(col, s.math('SUBTRACT', .58, s.mul(top, .28)), s.math('SUBTRACT', .92, s.mul(rust, .8)), .5); return s.done(col, m, r2, s.plus(s.mul(loz, .0022), s.mul(s.mid, .0015)))

def wood(name, tone, alt, axis):
    s = Skin(name); st = [9, 9, 9]; st[axis] = .55; g = s.noise(s.L, 1., 6, .65, tuple(st)); st = [70, 70, 70]; st[axis] = 1.6; h = s.noise(s.L, 1., 4, .6, tuple(st)); col = s.mix(rgb(tone), rgb(alt), s.ramp(s.plus(s.mul(g, .6), s.mul(h, .4)), .38, .62)); edge = s.far(.02, True); worn = s.ramp(s.plus(edge, s.mul(s.mid, .6)), .55, .95); col = s.mix(col, rgb('9a7a50'), s.mul(worn, .7)); claw = s.mul(s.ramp(s.noise(s.P, 1., 2, .6, (46, 46, 5)), .62, .66), s.mul(s.ramp(s.z, 1.15, .75), s.math('GREATER_THAN', s.ly, -9.) if False else s.ramp(s.py, 2., 3.))); col = s.mix(col, rgb('b08c5c'), s.mul(claw, .8)); col, r, m, d = s.dirt(col, .70, 0., .8); return s.done(col, 0., r, s.plus(s.plus(s.mul(h, .003), s.mul(g, .003)), s.mul(claw, -.003)))

def soft(name, tone, alt, rough=.75, weave=0., pale='6d6353', stripe=None, crack=False, dirt=.6):
    s = Skin(name); col = s.mix(rgb(tone), rgb(alt), s.ramp(s.patch, .38, .62)); high = s.plus(s.mul(s.mid, .003), s.mul(s.fine, .0008))
    if stripe:
        q = s.math('PINGPONG', s.lx, .16); col = s.mix(col, rgb(stripe[0]), s.ramp(q, .050, .046)); q2 = s.math('PINGPONG', s.plus(s.lx, .08), .16); col = s.mix(col, rgb(stripe[1]), s.ramp(q2, .020, .016))
    if weave: a, b = s.math('SINE', s.mul(s.lx, weave)), s.math('SINE', s.mul(s.plus(s.lz, s.ly), weave)); high = s.plus(high, s.mul(s.plus(a, b), .0006)); col = s.mix(col, rgb('0d0b09'), s.mul(s.ramp(s.plus(a, b), .2, -1.2), .30))
    if crack: v = s.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value = 95; s.link(s.P, v.inputs['Vector']); k = s.mul(s.ramp(v.outputs[0], .05, .0), s.ramp(s.patch, .54, .68)); col = s.mix(col, rgb('8d7a62'), s.mul(k, .42)); high = s.plus(high, s.mul(k, -.0015)); tear = s.mul(s.ramp(s.noise(s.P, 6, 5, .6), .69, .70), 1.); col = s.mix(col, rgb('c2a878'), tear)
    edge = s.far(.02, True); col = s.mix(col, rgb(pale), s.mul(s.ramp(s.plus(edge, s.mul(s.mid, .6)), .5, 1.), .55)); col, r, m, d = s.dirt(col, rough, 0., dirt, .12); return s.done(col, 0., r, high)

def flatpicture(name, pic, w, h, glow=0., wear=True, polar=False):
    s = Skin(name); c = s.n('CombineXYZ'); s.link(s.plus(s.math('DIVIDE', s.lx, w), .5), c.inputs[0]); s.link(s.plus(s.math('DIVIDE', s.ly if polar else s.lz, h), .5), c.inputs[1]); t = s.n('TexImage', extension='EXTEND'); t.image = picture(pic, False); s.link(c.outputs[0], t.inputs[0]); col = t.outputs[0]
    if glow: return glowing(s, col, glow)
    if wear: worn = s.ramp(s.plus(s.mul(s.mid, .8), s.mul(s.patch, .4)), .70, .73); halo = s.ramp(s.plus(s.mul(s.mid, .8), s.mul(s.patch, .4)), .63, .72); col = s.mix(col, rgb('6b3a1c'), s.mul(halo, .55)); col = s.mix(col, s.mix(rgb('3d2213'), rgb('6e3c1a'), s.fine), worn); runs = s.mul(s.ramp(s.fall, .54, .68), s.ramp(s.patch, .42, .58)); col = s.mix(col, rgb('4a2a14'), s.mul(runs, .6)); col, r, m, d = s.dirt(col, .5, 0., .6); return s.done(col, m, r, s.mul(worn, -.001))
    return s.done(col, 0., .3, 0.)
def glowing(s, col, strength):
    e = s.n('Emission'); s.link(col, e.inputs[0]); s.link(strength, e.inputs[1]); o = s.n('OutputMaterial', name='OUT'); s.link(e.outputs[0], o.inputs[0]); s.m.cycles.emission_sampling = 'NONE'; return s.m
def glow(name, tone, strength):
    s = Skin(name); return glowing(s, rgb(tone), strength)

def beyond(name, tone, dark, strength):
    """A lit room behind the door: shapes one cannot make out, brighter towards its lamp."""
    s = Skin(name); n = s.noise(s.L, 1., 2, .4, (5, 5, 2.2)); k = s.plus(s.mul(s.ramp(n, .40, .58), .55), s.mul(s.ramp(s.math('ABSOLUTE', s.plus(s.lx, .1)), 1.1, .05), .45)); return glowing(s, s.mix(rgb(dark), rgb(tone), k), strength)
def eye():
    """Thick amber glass, lit from behind, dirty towards its rim."""
    s = Skin('eye'); r = s.math('SQRT', s.plus(s.mul(s.lx, s.lx), s.mul(s.ly, s.ly))); return glowing(s, s.mix(rgb('ffc164'), rgb('a83c06'), s.ramp(s.plus(r, s.mul(s.math('SUBTRACT', s.mid, .5), .15)), .02, .24)), s.plus(1.0, s.mul(s.ramp(r, .20, .0), 2.2)))
def wired():
    s = Skin('wired'); g = s.math('MAXIMUM', s.ramp(s.math('PINGPONG', s.plus(s.lx, s.lz), .025), .003, .0015), s.ramp(s.math('PINGPONG', s.math('SUBTRACT', s.lx, s.lz), .025), .003, .0015)); return glowing(s, s.mix(s.mix(rgb('a9d4ff'), rgb('38597a'), s.ramp(s.plus(s.mul(s.patch, .6), s.mul(s.mid, .5)), .45, .68)), rgb('0c1118'), g), 2.4)
def lightbox():
    s = Skin('lightbox'); return glowing(s, s.mix(rgb('ffdf9e'), rgb('a8662a'), s.ramp(s.plus(s.math('ABSOLUTE', s.math('SUBTRACT', s.lz, 2.84)), s.mul(s.mid, .14)), .10, .22)), 1.9)
def glass(name, tone, rough=.05):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = rgb(tone); b.inputs['Roughness'].default_value = rough; b.name = 'SEEN'
    for part, value in (('COLOUR', rgb(tone)), ('SHINE', (.6, .6, .6, 1))): e = m.node_tree.nodes.new('ShaderNodeEmission'); e.name = part; e.inputs[0].default_value = value
    return m

MAKE = {'concrete': lambda n: concrete(n), 'floor': lambda n: concrete(n, '5f574c', '3e3932', True), 'grout': lambda n: soft(n, '6a6255', '4a443a', .9),
    'cast': lambda n: metal(n, '453f37', '302c26', '8a8072', .60, .40, grain=.0045, cast=True), 'iron': lambda n: metal(n, '3a3833', '282622', '857d70', .54, .34), 'rivet': lambda n: metal(n, '4a443b', '332f29', '8f8676', .5, .5), 'steel': lambda n: metal(n, '7b766c', '56524a', 'c4bdae', .34, .28, dirt=.55), 'chrome': lambda n: metal(n, 'b0aca2', '8a867c', 'e2ddd0', .16, .12, dirt=.4), 'brass': lambda n: metal(n, '8a6a30', '56401c', 'd8b468', .34, 0., .35, dirt=.55), 'copper': lambda n: metal(n, '8a5230', '55321d', 'd39a68', .38, 0., .55), 'galv': lambda n: metal(n, '6f706c', '53544f', '9c9c94', .48, .22), 'grate': lambda n: metal(n, '45413a', '2c2925', 'a39b8c', .46, .40, dirt=.35), 'rusty': lambda n: metal(n, '4a3324', '33241a', '6f5a48', .72, .92, grain=.004), 'glassy': lambda n: glass(n, 'b9b6aa'),
    'segment': lambda n: paint(n, '6f7164', '474a40', .055, under='4a3a2c', gloss=.55, rust=1., dirt=1., fade=.2), 'in_cream': lambda n: paint(n, 'eee4c8', 'dccfa8', -.14, dirt=.25, rust=.3, gloss=.3), 'in_mustard': lambda n: paint(n, 'e0a83a', 'c88e24', -.14, dirt=.25, rust=.3, gloss=.3), 'in_teal': lambda n: paint(n, '7fc4b4', '62a596', -.14, dirt=.25, rust=.3, gloss=.3), 'in_red': lambda n: paint(n, 'd8553a', 'b8402a', -.14, dirt=.25, rust=.3, gloss=.3),
    'rim': lambda n: paint(n, '5b6059', '474d48', .03, under='4a3426', gloss=.44, rust=.45, dirt=.6), 'works': lambda n: paint(n, '5a6258', '434a42', .02, gloss=.5, rust=.7), 'works2': lambda n: paint(n, '4a5a58', '37443f', .0, gloss=.46, rust=.6), 'tube_warm': lambda n: glow(n, 'ffb45c', 2.),
    'board_red': lambda n: paint(n, '93301f', '6e2014', .0, gloss=.5, rust=.9, dirt=.6, fade=.5), 'board_teal': lambda n: paint(n, '2f6863', '214b48', .0, gloss=.5, rust=.9, dirt=.6, fade=.5), 'board_cream': lambda n: paint(n, 'cdbf95', 'a89a70', -.05, gloss=.5, rust=.9, dirt=.5, fade=.3), 'face_cream': lambda n: paint(n, 'd8caa0', 'b8a97f', -.05, gloss=.45, rust=.8, dirt=.6), 'neon_red': lambda n: glow(n, 'ff2408', 5.), 'neon_teal': lambda n: glow(n, '35e8d8', 4.), 'neon_dead': lambda n: glass(n, '6a5f56', .12), 'panel_light': lambda n: glow(n, 'c9a765', .55),
    'door': lambda n: paint(n, '2f5a48', '20402f', -.035, gloss=.40, dirt=.62), 'green': lambda n: paint(n, '3b5a4a', '2a4034'), 'green2': lambda n: paint(n, '4c5f50', '37473c', .0), 'orange': lambda n: paint(n, 'b4561a', '8a3c10', .0, gloss=.44), 'cream': lambda n: paint(n, 'b3a681', '8b7e5c', -.01), 'grey': lambda n: paint(n, '5f6a70', '444d52', .0), 'railing': lambda n: paint(n, '9c8f6c', '6f6448', .05), 'shutter': lambda n: paint(n, 'a8501a', '7c3610', .01), 'sheet': lambda n: paint(n, '3a4640', '29332e', .03, rust=.9), 'sheet_cream': lambda n: paint(n, 'c0b48e', '978a66', .0, rust=.9), 'knob_red': lambda n: paint(n, '9c2416', '6e160c', -.03), 'jacket': None,
    'tin_red': lambda n: paint(n, '9c2c1c', '6e1c10', .02), 'tin_cream': lambda n: paint(n, 'c2b48c', '94865f', .02), 'tin_teal': lambda n: paint(n, '2f7a72', '1f524c', .02), 'tin_mustard': lambda n: paint(n, 'b9831f', '855a10', .02), 'enamel': lambda n: paint(n, 'e6dcc0', 'cfc3a2', -.06, dirt=.35, rust=.7, gloss=.3), 'enamel_blue': lambda n: paint(n, '2f4f74', '223a56', -.13, dirt=.4, gloss=.26), 'enamel_green': lambda n: paint(n, '1f4a38', '143226', -.02, gloss=.3), 'letter_cream': lambda n: paint(n, 'e2d6b2', 'c0b38c', -.03, dirt=.3), 'letter_white': lambda n: paint(n, 'e4dabc', 'c2b694', -.03, dirt=.3), 'letter_red': lambda n: paint(n, 'a02a18', '741a0e', -.02, dirt=.4), 'letter_steel': lambda n: metal(n, '8f8a80', '6a665d', 'd6cfc0', .3, .3, dirt=.3),
    'tread': lambda n: tread(), 'rubber': lambda n: soft(n, '1f1d1b', '151412', .62), 'tyre': lambda n: soft(n, '262320', '191715', .85, pale='5c5346'), 'black': lambda n: soft(n, '161514', '0f0e0d', .4, dirt=.3), 'leather': lambda n: soft(n, '5a3a22', '3a2415', .55, pale='8a6440'), 'vinyl': lambda n: soft(n, '7a2418', '55160e', .42, crack=True, pale='a8583c'), 'canvas': lambda n: soft(n, '6a5a3a', '4c4029', .9, 420., '8f7e58'), 'sheep': lambda n: soft(n, 'b8a888', '8f8064', .95), 'blanket': lambda n: soft(n, '5c2c20', '43201a', .95, 300., '8a6a50', ('c0a468', '2b5a58')), 'paper': lambda n: soft(n, 'c8b890', 'a89870', .9), 'kibble': lambda n: soft(n, '5a3a1e', '3c2412', .9), 'coffee': lambda n: glass(n, '1a0d05', .08), 'water': lambda n: glass(n, '1c2a2c', .03), 'cable_red': lambda n: soft(n, '5c1c14', '3c120c', .6), 'cable_yellow': lambda n: soft(n, '8a6a1c', '5c4612', .6), 'dark': lambda n: soft(n, '14120f', '0c0b09', .9),
    'dial': lambda n: flatpicture(n, 'dial', .13, .13, wear=False, polar=True), 'radio_dial': lambda n: flatpicture(n, 'radio', .24, .075, 1.8, polar=True),
    'eye': lambda n: eye(), 'wired': lambda n: wired(), 'lightbox': lambda n: lightbox(), 'bulb': lambda n: glow(n, 'ffcf90', 14.), 'bulb_dead': lambda n: glass(n, '4a4438'), 'neon': lambda n: glow(n, 'ff1a04', 11.), 'lamp_warm': lambda n: glow(n, 'ffc27a', 7.), 'headlamp': lambda n: glow(n, 'ffe0b0', 5.), 'marker': lambda n: glow(n, 'ff8a1e', 5.), 'jewel_red': lambda n: glow(n, 'ff2a14', 3.), 'jewel_green': lambda n: glow(n, '4aff8a', 2.), 'under': lambda n: glow(n, '7fe0c8', 3.), 'tube_cold': lambda n: glow(n, 'c4e2ff', 6.), 'spill': lambda n: beyond(n, 'ffb050', '5c1e06', 1.5), 'spill_cold': lambda n: beyond(n, 'b4d8ff', '1c3450', 2.0), 'daylight': lambda n: glow(n, 'a8c8e8', 2.2)}
SIZE = {'longhaul': (1.55, .62), 'lastgas': (1.05, .78), 'dog': (.62, .78), 'miles': (.78, 1.0)}
def make(name):
    if name.startswith('road_'): return flatpicture(name, name[5:], *SIZE[name[5:]])
    if name.startswith('wood'): return wood(name, *(('3f2a1a', '2a1b10') if 'dark' in name else ('6a4c2e', '47301c')), 'xyz'.index(name[-1]))
    return MAKE[name](name)
