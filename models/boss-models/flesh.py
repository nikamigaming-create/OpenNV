"""Living bodies: volumes melted into one another, meshed as one skin. Each volume says which bones it follows and what its skin is like, and the blend of them is the weight and the look of a point."""
from boss_kit import *
import openvdb
def smooth_min(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / np.maximum(k, 1e-6); return np.minimum(a, b) - h * h * k * .25
class Flesh:
    def __init__(s, soft=.035, **skin): s.p = []; s.soft = soft; s.skin = skin                                            # skin: what a point is like where no volume says otherwise
    def chain(s, points, radii, bones, k=.04, n=None, flat=None, cut=False, share=1., ring=0., **skin):
        """A limb or strand. bones: a name, or (fraction, name) rows along it. flat: (axis, factor) makes it thinner along an axis. share: how much it has to say about weights."""
        p = curve(points, n or max(4 * len(points), 9)); t = np.linspace(0, 1, len(p)); r = np.interp(t, np.linspace(0, 1, len(radii)), radii)
        if isinstance(bones, str): bones = [(0, bones)]
        names = [b for _, b in bones]; W = np.stack([np.interp(t, [x for x, _ in bones], np.eye(len(names))[i]) for i in range(len(names))], 1); f = np.eye(3)
        if flat: a = np.array(flat[0], float); a /= np.linalg.norm(a); f = f + np.outer(a, a) * (1 / flat[1] - 1)
        s.p.append(dict(a=p, r=r, W=W, names=names, k=k, f=f, lo=(p - r[:, None] * 1.05).min(0), hi=(p + r[:, None] * 1.05).max(0), cut=cut, skin=skin, share=share)); return s
    def blob(s, at, size, bone, turned=None, k=.05, cut=False, share=1., **skin):
        m = np.eye(3) if turned is None else turned[:3, :3]; e = np.array(size, float); reach = np.abs(m * e).sum(1)
        s.p.append(dict(at=np.array(at, float), e=e, m=m, W=np.ones((1, 1)), names=[bone], k=k, lo=at - reach, hi=at + reach, cut=cut, skin=skin, share=share)); return s
    def mirror(s, first=0):
        X = np.array([-1., 1, 1]); D = np.diag(X); other = lambda b: b[:-1] + {'l': 'r', 'r': 'l'}[b[-1]] if b[-2:] in ('_l', '_r') else b
        for q in list(s.p[first:]):
            w = dict(q, names=[other(b) for b in q['names']], lo=np.array([-q['hi'][0], *q['lo'][1:]]), hi=np.array([-q['lo'][0], *q['hi'][1:]]))
            if 'a' in q: w |= dict(a=q['a'] * X, f=D @ q['f'] @ D)
            else: w |= dict(at=q['at'] * X, m=D @ q['m'] @ D)
            s.p.append(w)
        return s
    @staticmethod
    def far(q, v):
        """How far points are from a volume, and where along it."""
        if 'e' in q:
            u = (v - q['at'].astype(np.float32)) @ q['m'].astype(np.float32); e = q['e'].astype(np.float32); a = np.sqrt(((u / e) ** 2).sum(-1)); b = np.sqrt(((u / (e * e)) ** 2).sum(-1)); return a * (a - 1) / np.maximum(b, 1e-6), None
        a, r, f = q['a'], q['r'], q['f']; best = np.full(len(v), 9., np.float32); T = np.zeros(len(v), np.float32)
        for i in range(len(a) - 1):
            g = ((v - a[i].astype(np.float32)) @ f.astype(np.float32)); d = ((a[i + 1] - a[i]) @ f).astype(np.float32); t = np.clip(g @ d / max(float(d @ d), 1e-12), 0, 1); x = np.sqrt(((g - t[:, None] * d) ** 2).sum(1)) - (r[i] + (r[i + 1] - r[i]) * t).astype(np.float32); near = x < best; best[near] = x[near]; T[near] = i + t[near]
        return best, T / (len(a) - 1)
    def field(s, lo, hi, step):
        n = np.ceil((hi - lo) / step).astype(int) + 1; F = np.full(n, .2, np.float32); ax = [(lo[i] + np.arange(n[i]) * step).astype(np.float32) for i in range(3)]
        for q in s.p:
            m = q['k'] + 4 * step; i0 = np.maximum(((q['lo'] - m - lo) / step).astype(int), 0); i1 = np.minimum(((q['hi'] + m - lo) / step).astype(int) + 2, n)
            if (i1 <= i0).any(): continue
            box_ = tuple(slice(a, b) for a, b in zip(i0, i1)); G = np.stack(np.meshgrid(*[ax[i][box_[i]] for i in range(3)], indexing='ij'), -1).reshape(-1, 3); d = np.concatenate([s.far(q, G[c:c + 400000])[0] for c in range(0, len(G), 400000)]).reshape(F[box_].shape); F[box_] = -smooth_min(-F[box_], d, q['k']) if q['cut'] else smooth_min(F[box_], d, q['k'])
        return F
    def mesh(s, step=.010, target=20000, shape=None):
        """The skin, thinned to a number of triangles. shape(v, n, looks) may move points a little along their normals before that."""
        lo = np.min([q['lo'] for q in s.p if not q['cut']], 0) - .05; hi = np.max([q['hi'] for q in s.p if not q['cut']], 0) + .05; F = s.field(lo, hi, step); g = openvdb.FloatGrid(.2); g.copyFromArray(np.clip(F, -.2, .2)); p, f = g.convertToQuads(0.); v = p * step + lo
        me = bpy.data.meshes.new('skin'); me.from_pydata(v.tolist(), [], f.tolist()); bm = bmesh.new(); bm.from_mesh(me); seen = set(); keep = []                        # only the one body, not crumbs
        for q in bm.verts:
            if q in seen: continue
            island = [q]; seen.add(q)
            for x in island:
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y not in seen: seen.add(y); island.append(y)
            keep.append(island)
        keep.sort(key=len); [bmesh.ops.delete(bm, geom=i, context='VERTS') for i in keep[:-1]]
        for _ in range(2): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.to_mesh(me); bm.free(); v = np.array([q.co[:] for q in me.vertices])
        if shape: nrm = np.array([q.normal[:] for q in me.vertices]); v = v + nrm * shape(v, nrm, s.looks(v)[1])[:, None]; me.vertices.foreach_set('co', v.ravel()); me.update()
        o = bpy.data.objects.new('skin', me); bpy.context.collection.objects.link(o); tri = sum(len(q.vertices) - 2 for q in me.polygons); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, target / tri); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); v = np.array([q.co[:] for q in e.vertices]); f = [tuple(q.vertices) for q in e.polygons]; bpy.data.objects.remove(o); bpy.data.meshes.remove(me); print('skin', tri, '->', sum(len(q) - 2 for q in f), 'crumbs', len(keep) - 1, flush=True); return v, f
    def looks(s, v):
        """Weights by bone and looks by name at points on the skin."""
        v = v.astype(np.float32); D = []; T = []; P = [q for q in s.p]
        for q in P: d, t = s.far(q, v); D.append(np.abs(d) if q['cut'] else np.maximum(d, -.03)); T.append(t)
        D = np.array(D); near = np.min([d for d, q in zip(D, P) if not q['cut']], 0); W = {}; tot = np.zeros(len(v)); names = sorted(({k for q in P for k in q['skin']} | set(s.skin) | {'along'}) - {'melt'}); L = {k: np.zeros(len(v)) for k in names}; ltot = np.zeros(len(v))
        for q, d, t in zip(P, D, T):
            w = np.exp(-np.maximum(d - near, 0) / s.soft * 2.2) * q['share']; l = np.exp(-np.maximum(d - near, 0) / q['skin'].get('melt', .012)) * (3. if q['cut'] else 1.); ltot += l
            for k in names:
                x = q['skin'].get(k, s.skin.get(k, 0.))
                if k == 'along': x = t * np.linalg.norm(np.diff(q['a'], axis=0), axis=1).sum() + q['a'][0][0] * 3 if t is not None else v[:, 1]
                elif isinstance(x, (list, tuple)): x = np.interp(t, np.linspace(0, 1, len(x)), x)
                L[k] += l * x
            if q['cut']: continue
            tot += w; r = np.stack([np.interp(t, np.linspace(0, 1, len(q['W'])), q['W'][:, i]) for i in range(len(q['names']))], 1) if t is not None else np.ones((len(v), 1))
            for i, b in enumerate(q['names']): W[b] = W.get(b, 0) + w * r[:, i]
        return {b: x / tot for b, x in W.items()}, {k: x / ltot for k, x in L.items()}
    def onto(s, body, mat, atlas='body', step=.010, target=20000, shape=None, dense=1.):
        """dense: how much more picture a place gets than the rest, a number or a function of places."""
        v, f = s.mesh(step, target, shape); dense = dense(np.array([v[list(g)].mean(0) for g in f])) if callable(dense) else dense; W, L = s.looks(v); names = sorted(W); M = np.stack([W[b] for b in names], 1); t4 = np.sort(M, 1)[:, -4] if len(names) > 4 else np.zeros(len(v)); M[M < np.maximum(t4, .02)[:, None]] = 0; M /= M.sum(1, keepdims=True); body.parts.append(dict(v=v, f=f, mat=mat, bone=lambda q, M=M, names=names: {b: M[:, i] for i, b in enumerate(names)}, atlas=atlas, dense=dense, attrs=L)); return body.parts[-1]

def hide(name, dry, dark, raw, raw2, shell, shell2, pebble=95., relief=1., dust='8d7a5e', dusty=.55):
    """Skin from what its points say: wet (0 dry .. 1 running), raw (bare flesh with veins), shell (horn, glossy and scratched), fold (wrinkles across along)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; w = Net(m); at = w.n('NewGeometry').outputs['Position']; sep = w.n('SeparateXYZ'); w.link(at, sep.inputs[0]); z = sep.outputs[2]; at_ = lambda k: w.n('Attribute', attribute_name=k).outputs['Fac']; M, A, S_ = (lambda a, b: w.math('MULTIPLY', a, b)), (lambda a, b: w.math('ADD', a, b)), (lambda a, b: w.math('SUBTRACT', a, b))
    big, mid, fine = w.noise(at, 3.2, 5), w.noise(at, 17, 6, .62), w.noise(at, 120, 3); wet0, raw_, shell_, fold, along = [at_(k) for k in ('wet', 'raw', 'shell', 'fold', 'along')]
    edge0 = lambda x, wide: w.ramp(A(x, M(S_(mid, .5), wide)), .38, .62); R = edge0(raw_, .55); H = edge0(shell_, .22); inner = w.n('AmbientOcclusion', samples=8, inside=True, only_local=True); inner.inputs['Distance'].default_value = .012; outer = w.n('AmbientOcclusion', samples=8); outer.inputs['Distance'].default_value = .16; edge = S_(1., inner.outputs['AO']); hollow = S_(1., outer.outputs['AO'])
    # pebbled skin, larger stones between small ones; seams stay dark
    v1 = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); warp = w.n('VectorMath', operation='ADD'); wn = w.n('TexNoise'); wn.inputs['Scale'].default_value = 22; w.link(at, wn.inputs['Vector']); sc = w.n('VectorMath', operation='SCALE'); w.link(wn.outputs[1], sc.inputs[0]); sc.inputs['Scale'].default_value = .02; w.link(at, warp.inputs[0]); w.link(sc.outputs[0], warp.inputs[1]); w.link(warp.outputs[0], v1.inputs['Vector']); v1.inputs['Scale'].default_value = pebble; stone = w.ramp(v1.outputs[0], .0, .28)
    v2 = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); w.link(warp.outputs[0], v2.inputs['Vector']); v2.inputs['Scale'].default_value = pebble * .27; plate = w.ramp(v2.outputs[0], .0, .10)
    # folds run across the limb: a line of noise along it, bent by the skin
    line = w.n('TexNoise', noise_dimensions='1D'); w.link(A(along, M(S_(mid, .5), .018)), line.inputs['W']); line.inputs['Scale'].default_value = 48; line.inputs['Detail'].default_value = 3; crease = M(M(w.ramp(w.math('ABSOLUTE', S_(line.outputs[0], .5)), .0, .10, 1., 0.), fold), w.ramp(w.noise(at, 34, 3), .40, .60)); soft_line = w.n('TexNoise', noise_dimensions='1D'); w.link(A(along, M(S_(big, .5), .05)), soft_line.inputs['W']); soft_line.inputs['Scale'].default_value = 26; soft_line.inputs['Detail'].default_value = 1; swell_ = M(M(soft_line.outputs[0], fold), .0055)      # broken creases on broad soft pleats
    # veins under bare flesh
    v3 = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); w.link(warp.outputs[0], v3.inputs['Vector']); v3.inputs['Scale'].default_value = 13; vein = M(w.ramp(v3.outputs[0], .0, .055, .9, 0.), w.ramp(big, .40, .66)); v4 = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); w.link(warp.outputs[0], v4.inputs['Vector']); v4.inputs['Scale'].default_value = 41; thread = M(M(w.ramp(v4.outputs[0], .0, .09, 1., 0.), .40), w.ramp(mid, .40, .62)); vein = w.math('MAXIMUM', vein, thread)
    # horn: growth lines and scratches
    grow = w.n('TexNoise', noise_dimensions='1D'); w.link(A(along, M(big, .10)), grow.inputs['W']); grow.inputs['Scale'].default_value = 70; grow.inputs['Detail'].default_value = 4; scr = w.noise(at, 1., 3, .6, (160, 14, 70)); scratch = w.ramp(scr, .66, .72)
    skin = w.mix(rgb(dry), rgb(dark), w.ramp(big, .34, .66)); skin = w.mix(skin, rgb(dust), M(w.ramp(A(M(edge, .7), M(mid, .5)), .36, .72), dusty)); skin = w.mix(rgb('17110d'), skin, A(.42, M(M(stone, A(.55, M(plate, .45))), .58))); skin = w.mix(skin, rgb('1c1410'), M(crease, .62))
    flesh = w.mix(w.mix(rgb(raw), rgb(raw2), w.ramp(mid, .36, .66)), rgb('4a1522'), M(vein, .62)); flesh = w.mix(flesh, rgb('30100f'), M(crease, .14)); flesh = w.mix(flesh, w.mix(rgb(dry), rgb(raw), .5), w.ramp(big, .48, .72, 0., .55)); horn = w.mix(rgb(shell), rgb(shell2), w.ramp(A(M(grow.outputs[0], .30), A(M(big, .45), M(mid, .25))), .32, .72)); horn = w.mix(horn, rgb('b9a68a'), M(scratch, .30)); horn = w.mix(horn, rgb(dust), M(w.ramp(edge, .25, .8), .28))
    col = w.mix(w.mix(skin, flesh, R), horn, H); grime = w.ramp(A(hollow, M(S_(mid, .5), .7)), .30, .95); col = w.mix(col, rgb('120d0a'), M(grime, .55)); mud = M(w.ramp(A(z, M(mid, .25)), .10, .36, 1., 0.), .45); col = w.mix(col, rgb('6a563c'), mud)
    # running wet gathers in patches and hollows; dry skin is dull, so that the two lie side by side
    pool = w.ramp(A(M(wet0, 1.1), A(M(S_(mid, .5), .9), M(hollow, .25))), .42, .66); dryrough = A(.74, M(S_(fine, .5), .25)); hornrough = A(.24, A(M(scratch, .25), M(S_(mid, .5), .3))); rough = w.n('Mix'); w.link(H, rough.inputs[0]); w.link(dryrough, rough.inputs[2]); w.link(hornrough, rough.inputs[3]); r2 = w.n('Mix'); w.link(pool, r2.inputs[0]); w.link(rough.outputs[0], r2.inputs[2]); w.link(A(.13, M(fine, .10)), r2.inputs[3]); ro = w.math('ADD', r2.outputs[0], M(mud, .5), clamp=True)
    soft_ = S_(1., w.math('MAXIMUM', R, H)); high = A(swell_, A(M(soft_, A(M(stone, .0010 * relief), M(plate, .0014 * relief))), A(M(crease, M(S_(1.3, R), -.0026)), A(M(M(R, vein), .0016), A(M(mid, .0030), M(H, S_(M(grow.outputs[0], .0012), M(scratch, .0004))))))))
    sm = w.n('Bevel', samples=6); sm.inputs[0].default_value = .004; bump = w.n('Bump'); bump.inputs['Strength'].default_value = 1; bump.inputs['Distance'].default_value = 1; w.link(high, bump.inputs['Height']); w.link(sm.outputs[0], bump.inputs['Normal'])
    b = w.n('BsdfPrincipled'); w.link(col, b.inputs['Base Color']); w.link(ro, b.inputs['Roughness']); w.link(bump.outputs[0], b.inputs['Normal']); o = w.n('OutputMaterial', name='OUT'); w.link(b.outputs[0], o.inputs[0])
    ao = w.n('AmbientOcclusion', samples=8); ao.inputs['Distance'].default_value = .5; orm = w.n('CombineColor'); w.link(A(M(ao.outputs['AO'], .8), .2), orm.inputs[0]); w.link(ro, orm.inputs[1]); orm.inputs[2].default_value = 0
    for key_, source in (('base', col), ('orm', orm.outputs[0])): e = w.n('Emission', name=key_); w.link(source, e.inputs[0])
    b.name = 'normal'; w.n('TexImage', name='PICTURE'); return m

def horn(path, radii, seg=10, n=14, flat=1., edge=0.):
    """A claw, tooth or blade: a tapering curve ending in a point, flattened in its own plane, with an edge on the inside of the bend."""
    p = curve(path, n); t = np.linspace(0, 1, n); r = np.interp(t, np.linspace(0, 1, len(radii)), radii); d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; bend = p[0] + p[-1] - 2 * p[n // 2]; bend = bend if np.linalg.norm(bend) > 1e-5 else V(.01, .3, .9); v = []; a = np.arange(seg) * 2 * math.pi / seg
    for i in range(n): u = bend - d[i] * (bend @ d[i]); u /= max(np.linalg.norm(u), 1e-9); s_ = np.cross(d[i], u); c = np.cos(a); v += list(p[i] + r[i] * ((c * (1 + edge * np.maximum(c, 0) ** 6))[:, None] * u + (flat * np.sin(a) * (1 - .35 * edge * np.maximum(c, 0)))[:, None] * s_))
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(n - 1) for k in range(seg)] + [tuple(range(seg))[::-1], tuple(range(n * seg - seg, n * seg))]; return np.array(v), f

def settle(M, body, pose, free, tries=900, seed=1, floor=False):
    """Lets a dead body come to rest: small turns of the free bones, {name: degrees it may give}, are kept when they bring the mean height of the flesh above its lowest point down. floor: what stands on the ground stays there, and nothing may go below it."""
    names = list(M.j); v = np.vstack([q['v'][::7] for q in body.parts]); W = np.zeros((len(v), len(names))); n = 0
    for q in body.parts:
        g = q['bone']; g = {g: np.ones(len(q['v']))} if isinstance(g, str) else g(q['v']); k = len(q['v'][::7])
        for b, x in g.items(): W[n:n + k, names.index(b)] = np.broadcast_to(x, len(q['v']))[::7]
        n += k
    W /= W.sum(1, keepdims=True); rest = np.array([M.rest[b][:] for b in names]); turns, shift, feet = pose
    def height(t):
        L, P = M.solve(t, shift, feet); R = {}; z = np.zeros(len(v))
        for i, b in enumerate(names):
            p = M.j[b][0]; R[b] = R[p] @ L[b] if p else L[b]; on = W[:, i] > 0
            if on.any(): m = np.array(R[b].to_matrix()); z[on] += W[on, i] * ((v[on] - rest[i]) @ m[2] + P[b][2])
        return (z.mean(), z) if floor else z.mean() - z.min()
    def above(t): m, z = height(t); return m + 4 * np.maximum(-z - .004, 0).mean() + 3 * max(-z.min() - .012, 0)
    r = np.random.default_rng(seed); now = {b: np.array(turns.get(b, (0, 0, 0)), float) for b in names}; base = {b: x.copy() for b, x in now.items()}; cost = lambda t: (height if not floor else above)({b: tuple(x) for b, x in t.items()}) + .006 * np.mean([np.square((t[b] - base[b]) / a).sum() for b, a in free.items()]); best = first = cost(now); keys = list(free)
    for i in range(tries):
        t = dict(now); size = .45 * (1 - i / tries) + .04
        for b in r.choice(keys, 1 + int(r.random() < .4), replace=False): t[b] = np.clip(t[b] + r.normal(size=3) * free[b] * size, base[b] - free[b], base[b] + free[b])
        c = cost(t)
        if c < best: best, now = c, t
    print('settled from %.3f to %.3f' % (first, best), flush=True); return {b: tuple(x) for b, x in now.items() if np.abs(x).max() > 0}
def comes_to(death, final, a, b):
    """The motion, led over into the place where the body lies."""
    def f(t):
        q, shift, feet = death(t); u = min(max((t - a) / (b - a), 0), 1); u = u * u * (3 - 2 * u); w = 3.0 * math.sin(min(max((t - b) / (1 - b), 0), 1) * math.pi) * math.exp(-3 * max(t - b, 0) / (1 - b)); return {k: tuple(np.array(q.get(k, (0, 0, 0)), float) * (1 - u) + np.array(final.get(k, (0, 0, 0))) * u + (0, w if k == 'head' else 0, 0)) for k in {*q, *final}}, shift, feet
    return f
