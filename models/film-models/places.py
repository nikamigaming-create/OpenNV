"""What the larger places are put together from: dressed stone, timber, one mesh out of many parts, and its colour at the corners."""
from kit import *
from surfaces import *
from tiles import *

ROCK, HEWN, EARTH, WOOD = 3., 1.3, 1.6, .8   # metres one picture covers
STUFF = {}                                   # the repeating surfaces of the place being built


def main_piece(n, q):
    """Which faces hang together with the greatest piece; a mesher also returns lumps that float in the air."""
    who = np.arange(n)
    while True:
        low = who[q].min(1); new = who.copy(); [np.minimum.at(new, q[:, k], low) for k in range(q.shape[1])]; new = new[new]
        if (new == who).all(): break
        who = new
    mark = who[q[:, 0]]; names, many = np.unique(mark, return_counts=True); print('pieces of rock', len(names), 'dropped', sorted(many.tolist())[:-1][-12:], flush=True); return mark == names[many.argmax()]


def box_uv(part, metres):
    f = np.array(part.f); t = part.v[f]; n = np.abs(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])); k = n.argmax(1); a = np.where((k == 0)[:, None], t[..., 1], t[..., 0]); b = np.where((k == 2)[:, None], t[..., 1], t[..., 2]); part.uv = ((np.stack([a, b], -1) + CHANCE.random(2) * 9) / metres).reshape(-1, 2); return part


def cut(size, seed, triangles, rough=.012, chips=16, deep=.035, shape=None, edge=.016, warp=None):
    """A dressed block, size across, deep and high, standing on its middle; worn edges, broken corners."""
    half = np.array(size) / 2; r = np.random.default_rng(seed); planes = []
    for _ in range(chips):
        s = r.choice([-1., 1.], 3); k = r.integers(3); a = s * r.uniform(.5, 1, 3); a[k] *= r.uniform(0, .3); a /= np.linalg.norm(a); c = s * half; c[k] = r.uniform(-1, 1) * half[k]; planes.append((c, a, r.uniform(-.6, 1.) * deep))
    def f(p):
        d = block(p, (0, 0, 0), half, edge)
        for c, a, k in planes: d = np.maximum(d, (p - vec(*c)) @ vec(*a) + k)
        q = p + vec(seed * 1.7, 0, seed * .3); a, b, who = cells(q * 7, seed); d = d + rough * (.9 * fbm(q * 4, 3, seed) + .7 * (who - .5) * step(0, .1, b - a)) + .0016 * noise(q * 30, seed + 1); return d + shape(p) if shape else d
    part = sculpt(f, -half - .05, half + .05, max(.011, max(size) / 95), triangles, STUFF['hewn']); part.n = gradient(f, part.v, .011); box_uv(part, HEWN)
    if warp is not None: a = warp(part.v); b = warp(part.v + part.n * .004); part.v = a.astype(np.float32); n = b - a; part.n = (n / length(n)[:, None]).astype(np.float32)
    return part


def placed(part, at, turn=None):
    part.move(at, turn)
    if turn is not None: part.n = part.n @ np.asarray(turn, np.float32).T
    return part


def again(part): q = part.copy(); q.n = part.n.copy(); q.uv = part.uv + CHANCE.random(2); return q


def grooves(line, wide=.012, deep=.014): return deep * step(wide, wide * .45, line)


def arch(inner, outer, spring, y0, deep, count, seed, base=0., tris=260, key=None, courses=4, shift=0.):
    """Wedges round a half circle on piers of blocks."""
    out = []; a = math.pi / count; mid = (inner + outer) / 2; r = np.random.default_rng(seed)
    for i in range(count):
        g = -math.pi / 2 + a * (i + .5); keyed = key is not None and i == count // 2; o = outer + (.20 if keyed else r.uniform(-.05, .07)); d = deep + (.12 if keyed else r.uniform(-.04, .04))
        def warp(v, g=g, o=o):
            rad = (inner + o) / 2 + v[:, 2]; t = g + v[:, 0] / mid; return np.stack([rad * np.sin(t), v[:, 1] + y0 + deep / 2, spring + rad * np.cos(t)], 1)
        b = cut((mid * a - .012, d, o - inner), seed + i, tris * (5 if keyed else 1), shape=key if keyed else None, warp=warp); out.append(b)
    high = (spring - base) / courses
    for s in (-1, 1):
        for i in range(courses): w = (outer - inner) * (1.0 if i % 2 else 1.18); out.append(placed(cut((w, deep + r.uniform(-.03, .08), high - .010), seed + 40 + i + (9 if s > 0 else 0), tris), (s * (inner + w / 2 + r.uniform(-.015, .02)), y0 + deep / 2, base + high * (i + .5))))
    return out


def spiral(x, z, turns, gap, way=1): rad, ang = np.hypot(x, z), np.arctan2(z, x * way) / (2 * math.pi); k = np.round(rad / gap - ang); return np.where(rad < turns * gap, np.abs(rad - (k + ang) * gap), 9.)


def timber(path, radii, sides, tip=0., seed=0, flat=0.):
    """A trunk with its picture run along the grain; tip: length of the point cut at its end."""
    path = smooth_path(path, len(radii)); t, a, b = frames(path); n = len(path); g = np.arange(sides + 1) / sides * 2 * math.pi; run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; wob = 1 + .09 * noise(np.stack([np.tile(np.cos(g), n) * .9 + seed * 3.3, np.tile(np.sin(g), n) * .9, np.repeat(run, sides + 1) * 1.6], 1), 5).reshape(n, sides + 1)
    r = np.asarray(radii)[:, None] * wob; v = path[:, None] + r[..., None] * (np.cos(g)[None, :, None] * a[:, None] + np.sin(g)[None, :, None] * b[:, None]); around = max(1, round(2 * math.pi * max(radii) / WOOD * 2) / 2)
    uv = np.stack([np.tile(g / (2 * math.pi) * around, n) + seed * .37, np.repeat(run, sides + 1) / WOOD / 1.4 + seed * .21], 1); p = Part(v.reshape(-1, 3), grid_faces(n, sides + 1), STUFF['timber'], uv=uv)
    nn = (np.cos(g)[None, :, None] * a[:, None] + np.sin(g)[None, :, None] * b[:, None]).reshape(-1, 3); slope = np.gradient(np.asarray(radii), np.maximum(run, 1e-6)); p.n = nn - np.repeat(t * slope[:, None], sides + 1, 0); p.n = (p.n / length(p.n)[:, None]).astype(np.float32); f = np.array(p.f); p.uv = uv[f].reshape(-1, 2); return p


def pillar(finer=1.):
    """Three drums on a foot, cut with bands of signs, and a square cap for the bowl."""
    out = [placed(cut((.92, .92, .26), 301, int(420 * finer), deep=.05), (0, 0, .11)), placed(cut((.80, .80, .17), 302, int(380 * finer), deep=.04), (0, 0, 1.915))]
    for i, (z, r0, r1) in enumerate(((.24, .345, .325), (.78, .325, .312), (1.31, .312, .325))):
        h = .52
        def f(p, r0=r0, r1=r1, i=i):
            r = np.hypot(p[:, 0], p[:, 1]); ang = np.arctan2(p[:, 0], -p[:, 1]); t = (p[:, 2] + h / 2) / h; rad = r0 + (r1 - r0) * t; d = np.maximum(r - rad, np.abs(p[:, 2]) - h / 2 + .004); d = -blend(-d, -(np.abs(p[:, 2]) - h / 2 + .02 + (r - rad) * .8), .02); s = ang * r0; w = 2 * math.pi * r0
            if i == 0: line = np.minimum(np.abs(p[:, 2] + .02 - .075 * (np.abs(((s / w * 14) % 1) - .5) * 4 - 1)) * .55, np.minimum(np.abs(p[:, 2] - .135), np.abs(p[:, 2] + .165)))
            elif i == 1: u = ((s / w * 6 + .5) % 1 - .5) * w / 6; line = np.minimum(spiral(u, p[:, 2], 3.2, .042), np.minimum(np.abs(p[:, 2] - .18), np.abs(p[:, 2] + .18)))
            else: u = ((s / w * 18) % 1 - .5) * w / 18; line = np.minimum(np.where(np.abs(p[:, 2]) < .12, np.abs(u), 9), np.minimum(np.abs(p[:, 2] - .15), np.abs(p[:, 2] + .15)))
            q = p + vec(i * 3., 0, 0); a, b, who = cells(q * 6, i); chip = np.maximum(0, noise(q * 3.1, 40 + i) - .28) * .16 * step(.13, .25, np.abs(p[:, 2])); return d + grooves(line, .013, .017) * (.5 + .5 * step(-.5, 0, noise(q * 4, 8))) + .008 * fbm(q * 4, 3, i) + .006 * (who - .5) + chip
        part = sculpt(f, (-.42, -.42, -.29), (.42, .42, .29), .0105, int(1350 * finer), STUFF['hewn']); part.n = gradient(f, part.v, .009); fc = np.array(part.f); t = part.v[fc]; side = np.abs(t[..., 2].max(1) - t[..., 2].min(1)) > .002; g = np.arctan2(t[..., 0], -t[..., 1]); g = np.where(np.abs(g - g[:, :1]) > math.pi, g - np.sign(g) * 2 * math.pi, g); uv = np.where(side[:, None, None], np.stack([g * .34, t[..., 2]], -1), t[..., :2]); part.uv = ((uv + CHANCE.random(2) * 5) / HEWN).reshape(-1, 2); out.append(placed(part, (0, 0, z + h / 2), turned(z=40 * i)))
    return out


def fire_bowl(at, seed=5):
    """A beaten bronze bowl with old coals; at is the middle of its rim."""
    at = np.array(at, float); out = []; iron = metal('beaten_bronze', srgb('7a5a34'), srgb('241a12'), .45, 2.5, .8); r = np.random.default_rng(seed); coal = plain('charcoal', (srgb('2b2724'), srgb('0d0b0a')), .9, grain=90, relief=.003, wear=.25)
    side = [(.10, -.285), (.16, -.29), (.17, -.27), (.13, -.25), (.26, -.215), (.38, -.13), (.455, -.03), (.475, .0), (.50, .008), (.505, .020), (.49, .030), (.462, .022), (.435, -.02), (.36, -.105), (.24, -.165), (.001, -.18)]
    b = lathe(side, 40, iron, .0); x, y, z = b.v.T.copy(); dents = noise(b.v * 7, seed) * .010 + np.clip(noise(b.v * 18, 8), -.4, 1) * .004; rr = np.hypot(x, y); k = 1 + dents / np.maximum(rr, .1) * (rr > .12); b.v = np.stack([x * k, y * k, z + dents * .6 * (rr > .3)], 1).astype(np.float32); b.extra[:] = 0; out.append(b.move(at))
    for i in range(24):
        a, q = r.uniform(0, 6.28), .33 * math.sqrt(r.random()); w = r.uniform(.03, .07); c = lathe([(.001, -.6), (.62, -.5), (.9, 0), (.6, .5), (.001, .62)], 6, coal, .5, seed=i); c.v = c.v * vec(w * r.uniform(.8, 1.9), w, w * .8); c.smooth = False; out.append(c.move(at + np.array([q * math.cos(a), q * math.sin(a), -.155 + .32 * q * q + r.uniform(.0, .045)]), turned(*r.uniform(-40, 40, 2), r.uniform(0, 360))))
    for k in range(3): a = 2 * math.pi * k / 3 + .5; w = np.array([math.cos(a), math.sin(a), 0]); g = np.linspace(0, 2 * math.pi, 15); out.append(tube(at + w * .527 + np.stack([np.cos(a) * .055 * np.cos(g), np.sin(a) * .055 * np.cos(g), .055 * np.sin(g) - .035], 1), .009, 6, iron, caps=False))
    return out


def assemble(name, parts):
    mats = list({p.mat.name: p.mat for p in parts}.values()); index = {m.name: i for i, m in enumerate(mats)}; v, f, uv, n, kind, extra, at = [], [], [], [], [], [], 0
    for p in parts:
        v.append(p.v); f += [[int(i) + at for i in q] for q in p.f]; uv.append(np.asarray(p.uv).reshape(-1, 2)); kind += [index[p.mat.name]] * len(p.f); extra.append(p.extra); at += len(p.v)
        if getattr(p, 'n', None) is None:
            t = np.array([q[:3] for q in p.f]); c = np.cross(p.v[t[:, 1]] - p.v[t[:, 0]], p.v[t[:, 2]] - p.v[t[:, 0]]); m = np.zeros_like(p.v); [np.add.at(m, t[:, k], c) for k in range(3)]; p.n = m / np.maximum(length(m), 1e-9)[:, None]
        n.append(p.n)
    v = np.concatenate(v); me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], f); [me.materials.append(m) for m in mats]; me.polygons.foreach_set('material_index', kind); me.polygons.foreach_set('use_smooth', [True] * len(f)); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate(uv).astype(np.float32).ravel()); a = me.attributes.new('extra', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.concatenate(extra)); me.normals_split_custom_set_from_vertices(np.concatenate(n).astype(np.float32).tolist()); me.validate(clean_customdata=False)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def tint(objects, paint):
    """One colour per point, baked: paint(t, x, y, z, position) gives it as nodes."""
    sc = engine(24); keep = {}; m = bpy.data.materials.new('tint'); t = Tree(m); x, y, z = t.place(); pos = t.point(x, y, z)
    e = t.nodes.new('ShaderNodeEmission'); t.put(e.inputs[0], paint(t, x, y, z, pos)); t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
    for o in objects: a = o.data.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER'); o.data.color_attributes.active_color = a; keep[o.name] = [m_ for m_ in o.data.materials]
    for o in objects:
        idx = np.empty(len(o.data.polygons), np.int32); o.data.polygons.foreach_get('material_index', idx); o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set('material_index', idx * 0); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; sc.render.bake.target = 'VERTEX_COLORS'; bpy.ops.object.bake(type='EMIT', target='VERTEX_COLORS'); o.data.materials.clear(); [o.data.materials.append(k) for k in keep[o.name]]; o.data.polygons.foreach_set('material_index', idx)
        c = np.empty(len(o.data.loops) * 4, np.float32); a = o.data.color_attributes['Color']; a.data.foreach_get('color', c); at = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', at); c = c.reshape(-1, 4); n = len(o.data.vertices); total = np.stack([np.bincount(at, c[:, k], n) for k in range(4)], 1) / np.maximum(np.bincount(at, minlength=n), 1)[:, None]; o.data.color_attributes.remove(a); a = o.data.color_attributes.new('Color', 'BYTE_COLOR', 'POINT'); a.data.foreach_set('color', total.astype(np.float32).ravel()); o.data.color_attributes.active_color = a; print('tint', o.name, c.reshape(-1, 4).mean(0).round(2), flush=True)
    sc.render.bake.target = 'IMAGE_TEXTURES'
