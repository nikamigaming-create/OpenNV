"""One person: the description, the folds of their face, colours, hair, and how they are made into a model."""
import json
from pathlib import Path
from kit import *
from anatomy import Head
import man, skin, hair, gear, looks
from gear import Parts, pipe, lathe, block
from anatomy import lobe, DEFAULT

def settled(shape, broad, stern):
    """What every person here shares: a broad, short face, and at rest a low brow over eyes that sit deep. Taken down for the young."""
    d = {**DEFAULT, **shape}; b, s = broad, stern
    d['wide'] *= 1 + .085 * b; d['jaw_wide'] *= 1 + .10 * b; d['cheekbone'] += .15 * b; d['crown'] *= 1 - .03 * b; d['chin_down'] -= .40 * b; d['nose_wide'] *= 1 + .05 * b; d['mouth_w'] *= 1 + .05 * b; d['chin_wide'] *= 1 + .08 * b
    d['ear'] *= .92; d['brow_z'] -= .34 * s; d['brow_in'] += .16 * s; d['brow'] += .12 * s; d['socket'] += .12 * s; d['eye_y'] -= .18 * s; return d

class Sitter:
    """``folds(s, h)`` gives relief in centimetres, ``tone`` the colours, ``hair(R, s, h, rng)`` lays the ribbons, ``extras(h)`` what they wear on the head."""
    def __init__(self, name, shape, folds=None, tone=None, hair=None, locks=None, iris=((.05, .022, .008), (.14, .065, .022)), gaze=(0, 1, 0), extras=None, white=(.40, .34, .27), broad=1., stern=1., worn=.28):
        self.worn = worn
        shape = settled(shape, broad, stern); fit = Path(__file__).parent / 'fit' / f'{name}.json'; fit = json.loads(fit.read_text()) if fit.exists() else {}; self.view = fit.get('view')     # the portrait's camera, for the comparison pictures only
        self.head = Head(**shape); self.head.brow_drop = -.34 * stern; self.name, self.folds, self.tone, self.hair, self.locks, self.iris, self.gaze, self.extras, self.white = name, folds, tone or {}, hair, locks, iris, gaze, extras, white

    def sculpt(self, step):
        h = self.head
        p, q = mesh_of(h.solid, (-13, -13, -23.4), (13, 13.5, 13.5), step)
        s = Skin(p, q); s.fleshy = True; log('head', len(p)); s.smooth(1, .5); even = np.abs(s.p) * V3(1, 0, 0) + s.p * V3(0, 1, 1); s.smooth(int((.42 / step) ** 2 * 2), .5, np.exp(-(nrm((even - V3(h.eye_x + 2.1, 6., -.9)) / V3(1.15, 3.2, 2.0))) ** 2) * smooth01(nrm(even - h.eye), 1.55, 2.0))     # the lids run out into the cheek without a gully
        if self.folds: s.push(self.folds(s, h) * (1 + .45 * self.worn) + self.weathered(s, h))
        s.m['cup'] = s.cup(7 if step > .09 else 10)
        skin.paint(s, h, **self.tone)
        return s

    def weathered(self, s, h):
        """The middle size of relief that catches a lamp from the side: lumps, slack and hollows of a millimetre or two."""
        p = s.p; e = nrm(np.abs(p) * V3(1, 0, 0) + p * V3(0, 1, 1) - h.eye); calm = smooth01(e, 1.6, 2.6) * (1 - np.exp(-((p[:, 2] - h.mouth_z) / 1.) ** 2) * (np.abs(p[:, 0]) < h.mouth_w) * (p[:, 1] > 5)); drawn = p + 1.2 * np.stack([noise(p, 2.6, 71), noise(p, 2.6, 72), noise(p, 2.6, 73)], 1)
        slack = smooth01(ridged(drawn * V3(1.5, 1., .55), 1.5, 74, 2), .35, 1.) - .4; dents = -smooth01(.30 - cells(p, 1.7, 75)[0], 0, .25); return self.worn * calm * (.085 * fbm(p, 1.7, 76, 3) + .075 * slack * smooth01(p[:, 1], -1, 4) + .05 * dents)

    def skin_material(self): return skin.surface(self.name + '_skin', {**skin.LIGHT, **self.tone})

    def ribbon_roots(self, o):
        """For every point of the ribbons, the point where its own ribbon leaves the skin."""
        return self.root_of

    def ribbons(self, s, size=1024, budget=26000):
        R = hair.Ribbons(); self.hair(R, s, self.head, np.random.default_rng(7)); R.fit(budget); self.root_of = np.concatenate(R.roots); o = hair.ribbon_object(self.name + '_hair', R, hair.atlas(size, **self.locks)); log('ribbons', 2 * len(o.data.polygons), 'triangles'); return o

    hollow = ()                                                                                                 # an empty socket, counted the same way
    milky = ()                                                                                                  # 1: a blind eye at the left of the picture, -1: at the right
    def eyes(self):
        h = self.head; out = []
        for k in (1, -1):
            if k in self.hollow: continue
            p, q, a = eyeball(h, k, self.gaze); a['milk'] = np.full(len(p), float(k in self.milky), F); out.append((p, q, a))
        return out

    def show_parts(self, how, s):
        m = eye_surface(self.name + '_eye', self.iris, self.white)
        for p, q, a in self.eyes(): put('eye', p, q, m, a)
        if self.extras: G, mats = self.extras(self.head); mats['lens'] = lens(self.name + '_lens'); gear.objects(G, mats, 'extras')
        if self.hair and how != 'clay': self.ribbons(s)

def eyeball(h, k, gaze):
    """An eye with its cornea standing out, turned towards ``gaze``; it knows where the lids shade it."""
    g = V3(*gaze); g = g / np.linalg.norm(g); c = h.eye * V3(k, 1, 1); r = h.eye_r; a = np.r_[np.linspace(0, .62, 18), np.linspace(.68, np.pi, 14)]
    p, q = man.lathe([(max(r * np.sin(t), .001) * (1 + 0), r * np.cos(t) + .075 * r * np.exp(-(t / .42) ** 4)) for t in a[::-1]], c, g, 48); v = (p - c); e = v * V3(k, 1, 1); u, l = h.slit(e[:, 0]); f = np.arccos(np.clip(v @ g / nrm(v), -1, 1)); side = v - g * (v @ g)[:, None]; side = side / np.maximum(nrm(side), 1e-6)[:, None]
    return p, q, {'angle': f, 'shade': np.clip(smooth01(e[:, 2] - u, -.42, .06) * .85 + smooth01(l - e[:, 2], -.14, .05) * .6 + smooth01(np.abs(e[:, 0]), .8, 1.35) * .5, 0, 1), 'ray': side}

def eye_surface(name, iris, white):
    m = Mat(name); f = m.attr('angle'); shade = m.attr('shade'); ray = m.attr('ray', True); sc = m.new('VectorMath', operation='SCALE'); m.lk(ray, sc.inputs[0]); sc.inputs['Scale'].default_value = .01; fib = m.noise(.16, 4, .7, at=sc.outputs[0]); fib2 = m.noise(.05, 3, .6, at=sc.outputs[0]); edge = .475
    vein = m.noise(.20, 6, .7, warp=1.8); c = m.mix(m.mul(m.mul(m.ramp(vein, .50, .56), m.ramp(vein, .56, .62, 1, 0)), m.ramp(f, .55, 1.1, .25, .9)), white, (.45, .09, .06)); c = m.mix(m.ramp(f, .7, 1.25, 0, .55), c, (.42, .20, .14))
    i = m.mix(m.ramp(m.add(m.mul(fib, .6), m.mul(fib2, .4)), .40, .60), iris[0], tuple(min(1, v * 1.25) for v in iris[1])); i = m.mix(m.ramp(f, .20, .33, .45, 0), i, tuple(min(1, v * 1.5) for v in iris[1])); i = m.mix(m.ramp(f, edge - .09, edge, 0, .85), i, tuple(v * .18 for v in iris[0])); i = m.mix(m.ramp(f, .165, .19, 1, 0), i, (.002, .002, .002))
    i = m.mix(m.mul(m.attr('milk'), m.ramp(m.noise(.3, 4, .6, at=sc.outputs[0]), .25, .75, .42, .74)), i, (.33, .36, .35)); c = m.mix(m.ramp(f, edge - .02, edge + .03), i, c); c = m.mix(m.mul(shade, .72), c, (.05, .018, .012)); m.done(c, .07, 0.); return m.m

def lens(name):
    """Clear glass: seen by its shine more than by itself."""
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.60, .68, .74, 1); b.inputs['Roughness'].default_value = .04; b.inputs['Alpha'].default_value = .13; m.use_backface_culling = False; return m
