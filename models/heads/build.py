"""build.py <person> <picture size> [step]: from the sculpture to the game's model: light mesh, painted pictures, bones, shapes."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import importlib, hair, man, make
from speech import Speech, ORDER
A = sys.argv[sys.argv.index('--') + 1:]; name, SIZE = A[0], int(A[1]); STEP = float(A[2]) if len(A) > 2 else .075
HO = V3(0, 2.5, 171)                                                                                       # where the eyes' height and the skull's middle stand on the body
fresh(); who = importlib.import_module('people.' + name).person; h = who.head; say = Speech(h); arm = make.bones(name + '_bones', man.J, man.PARENT); out = []

def spread_out(o, worth):
    """Lays the parts flat, each island as large as what it shows is worth."""
    if not o.data.uv_layers: o.data.uv_layers.new(name='UVMap')
    alone(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.003); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(o.data.loops) * 2, F); o.data.uv_layers.active.data.foreach_get('uv', uv); o.data.uv_layers.active.data.foreach_set('uv', (uv.reshape(-1, 2) * worth[:, None]).ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(margin=.004, rotate=True); bpy.ops.object.mode_set(mode='OBJECT')

def even_ears(o):
    """Stops before the long work if one ear got hardly any of the picture."""
    me = o.data; n = len(me.polygons); c = np.empty(n * 3, F); a = np.empty(n, F); nn = np.empty(n * 3, F); me.polygons.foreach_get('center', c); me.polygons.foreach_get('area', a); me.polygons.foreach_get('normal', nn); c = c.reshape(-1, 3) * 100; nn = nn.reshape(-1, 3); uv = np.empty(len(me.loops) * 2, F); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    flat = np.array([abs(sum(uv[i][0] * uv[j][1] - uv[j][0] * uv[i][1] for i, j in zip(p.loop_indices, list(p.loop_indices)[1:] + [p.loop_start]))) / 2 for p in me.polygons]); got = []
    for k in (1, -1): on = (c[:, 0] * k > 7. * h.wide) & (c[:, 2] < 2) & (c[:, 2] > -4.5) & (c[:, 1] < 1) & (c[:, 1] > -4) & (nn[:, 0] * k > .2); got.append(flat[on].sum() / max(a[on].sum(), 1e-9))
    log('picture on the ears', *['%.1f' % g for g in got])
    if min(got) < .4 * max(got): raise SystemExit('one ear is crushed')

def set_points(o, P): o.data.vertices.foreach_set('co', (P * .01).astype(F).ravel()); o.data.update()
def shaped(o, rest, moves):
    set_points(o, rest + HO); make.keys(o, {k: rest + HO + moves[k] for k in ORDER})

# ---- skin
s = who.sculpt(STEP); x, y, z = s.p.T; e = man.V3(1, 1, 1) * np.c_[np.abs(x), y, z] - h.eye
mouth = np.exp(-(np.maximum(np.abs(z - h.line(x)) - .6, 0) / .7) ** 2) * (np.abs(x) < h.mouth_w + .7) * (y > 4)
lids = np.exp(-(np.maximum(nrm(e) - 1.55, 0) / .45) ** 2) * (e[:, 1] > .1); nose = np.exp(-(nrm((s.p - V3(0, 9.8, h.base_z + .9)) / V3(2.1, 2.4, 1.6))) ** 2); ears = (np.abs(x) > 6.7 * h.wide) * (z < 2.6) * (z > -5.5) * (y < 2.) * (y > -5)
keep = np.clip(np.maximum.reduce([.9 * mouth, 1. * lids, .72 * nose, .62 * ears, .40 * (y > 3) * (z > -13) * (z < 7.5), .30 * (y > -3) * (z > -13) * (z < 2)]), 0, 1)
hi = put('hi', s.p, s.q, who.skin_material(), s.m); lo = make.thin(hi, who.own_triangles, name + '_head', keep) if hasattr(who, 'own_triangles') else thin(hi, 16800, name + '_head', keep)
inside = lambda P: (nrm((P - V3(0, 5.0, h.mouth_z - .15)) / V3(2.75, 3.6, 1.66)) < 1.03).astype(int); ear = (6.85 * h.wide + .1 + .3 * h.ear_out, -1.35, -1.25 + h.ear_z)
unwrap(lo, lambda c, n: sheet(inside, [(ear, h.ear * .93), ((-ear[0], *ear[1:]), h.ear * .93)], 1.2, -12.6, 7.2)(c, n), worth={0: .55, 1: .5, 2: 2.0, 3: 1.6, 4: .9, 5: 1.6, 6: .9, 7: .7, 8: .6}, slits=[lambda a, b: a[0] * b[0] <= 0 and a[1] < -3])
even_ears(lo); bake(lo, [hi], name + '_head', SIZE, .22, 3.); bpy.data.objects.remove(hi); P = points(lo); shaped(lo, P + say.shut(P), {k: v - say.shut(P) * (k == 'BMP') * 0 for k, v in say.moves(P).items()}); make.wear(lo, man.NAMES, man.nod(points(lo)), arm); out.append(lo)

# ---- eyes, teeth, tongue, and what is worn
rows = []; tooth = man.bone(name + '_tooth', *who.teeth_colour) if hasattr(who, 'teeth_colour') else man.bone(name + '_tooth', (.72, .62, .45), (.30, .19, .09)); gum = man.flesh(name + '_gum', (.26, .07, .055)); eye = importlib.import_module('person').eye_surface(name + '_eye', who.iris, who.white)
T = man.Teeth(h.line, h.mouth_w * .90, 9.02 + h.lips_out, (.41, .24, .78), 10, 4, getattr(who, 'crooked', 3), getattr(who, 'gone', ()), 3.4)
for low in (0, 1):
    T.front = 9.02 + h.lips_out - .30 * low; k = T.skin(low, .055); rows.append((k.p, k.q, k.m, tooth, 1100, low)); k = T.gum(low); k.p[:, 1] -= .22; k.p[:, 1] = np.where(k.p[:, 1] > 6, k.p[:, 1] - .12, k.p[:, 1]); rows.append((k.p, k.q, k.m, gum, 420, low))
p, q = mesh_of(lambda P: su(ell(P, (0, 5.4, h.mouth_z - 1.05), (1.75, 2.9, .55)), ell(P, (0, 7.6, h.mouth_z - .85), (1.2, .9, .36)), .5) + .10 * np.exp(-(P[:, 0] / .15) ** 2) * (P[:, 2] > h.mouth_z - .9), (-2.4, 1.5, h.mouth_z - 2.4), (2.4, 9.2, h.mouth_z + .4), .09); k = Skin(p, q); k.push(fbm(p, .35, 8, 3) * .03); rows.append((k.p, k.q, {'wet': np.zeros(len(p), F)}, man.flesh(name + '_tongue', (.38, .13, .10)), 420, 1))
for p, q, a in who.eyes(): rows.append((p, q[(a['angle'][q] < 1.95).all(1)], a, eye, 700, 0, 2.4))
glass = []
if who.extras:
    G, mats = who.extras(h)
    for p, q, mat, low, mk in G.rows:
        if mat == 'lens': glass.append((p, q)); continue
        rows.append((p, q, mk, mats[mat], low or max(60, int(len(q) * 1.2)), 0, .55 if mat.startswith('cloth') else 1., 'neck' if mat.startswith('cloth') else None))
hs, ls, rest, moves = [], [], [], {k: [] for k in ORDER}
for i, (p, q, m, mat, tris, jaw, *_) in enumerate(rows):
    q4 = q; tri = q4.shape[1] == 4 and (q4[:, 3] == q4[:, 2]).any()
    if tri: t = np.concatenate([q4[:, :3], q4[:, [0, 2, 3]]]); q4 = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    o = put('m%d' % i, p, q4, mat, m); hs.append(o); have = sum(len(f.vertices) - 2 for f in o.data.polygons); t = thin(o, min(tris, have), 'ml%d' % i); ls.append(t); v = points(t); rest.append(v)
    for k, d in say.moves(v, jaw).items(): moves[k].append(d)
size = [len(o.data.loops) for o in ls]; worth = np.repeat([r[6] if len(r) > 6 else 1. for r in rows], size).astype(F); bones = [r[7] if len(r) > 7 else None for r in rows]; joints = np.concatenate([man.nod(v + HO) if b == 'neck' else man.one(v, 'Bip01 Head') for v, b in zip(rest, bones)])
big = join(hs, 'parts_hi'); lo = join(ls, name + '_parts'); spread_out(lo, worth)
bake(lo, [big], name + '_parts', SIZE if getattr(who, 'clothed', False) else SIZE // 2, .05, .9); bpy.data.objects.remove(big); shaped(lo, np.concatenate(rest), {k: np.concatenate(v) for k, v in moves.items()}); make.wear(lo, man.NAMES, joints, arm); out.append(lo)

if glass:
    from person import lens
    ps = []
    for i, (p, q) in enumerate(glass): ps.append(put('glass%d' % i, p, q[:, :3]))
    o = join(ps, name + '_lens') if len(ps) > 1 else ps[0]; o.data.materials.clear(); o.data.materials.append(lens(name + '_lens')); o.data.uv_layers.new(name='UVMap'); v = points(o); shaped(o, v, say.moves(v, 0)); make.wear(o, man.NAMES, man.one(v, 'Bip01 Head'), arm); out.append(o)

# ---- hair
if who.hair:
    o = who.ribbons(s, min(SIZE, 2048), 44800 - sum(len(f.vertices) - 2 for x in out for f in x.data.polygons)); P = points(o); n = who.ribbon_roots(o); root = P[n]; nn = np.empty(len(o.data.loops) * 3, F); o.data.corner_normals.foreach_get('vector', nn)
    shaped(o, P + say.shut(root), {k: v for k, v in say.moves(root).items()}); W = man.nod(points(o)); W[P[:, 2] > -7] = man.one(np.zeros((1, 3)), 'Bip01 Head'); make.wear(o, man.NAMES, W, arm); out.append(o)
for o in out:
    for a in [a.name for a in o.data.attributes if a.domain == 'POINT' and not a.is_internal and a.name != 'position' and not a.is_required]: o.data.attributes.remove(o.data.attributes[a])
    log(o.name, len(o.data.vertices), 'points', sum(len(f.vertices) - 2 for f in o.data.polygons), 'triangles')
log('all', sum(len(f.vertices) - 2 for o in out for f in o.data.polygons))

# ---- pictures as WebP, then the two files
for im in list(bpy.data.images):
    if not im.size[0] or not im.users: continue
    f = OUT / f'{im.name}.webp'; im.file_format = 'WEBP'; im.save(filepath=str(f), quality=88); new = bpy.data.images.load(str(f)); new.colorspace_settings.name = im.colorspace_settings.name; new.alpha_mode = im.alpha_mode; new.pack(); label = im.name; im.user_remap(new); bpy.data.images.remove(im); new.name = label; new.filepath = '//' + label + '.webp'; f.unlink()
bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{name}.blend'), compress=True); make.export(OUT / f'{name}.glb', arm, out); log('blend', (OUT / f'{name}.blend').stat().st_size // 1024, 'KB')
