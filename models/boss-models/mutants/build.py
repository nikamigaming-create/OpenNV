"""build.py marcus|harry <step> <picture size>: from sculpture to the model the game loads. Step 1 is final. After build_lt.py of a colleague."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; import heads, skins, rigs, trunk as B, talk; from gear import objects; from looks import bone, flesh; from make import *
A = sys.argv[sys.argv.index('--') + 1:]; who, Q, SIZE = A[0], float(A[1]), int(A[2]); fresh(); H = heads.BY[who](); B.MORE = rigs.MORE[who]; HX, HO = rigs.HX, rigs.HO; place = lambda P: P * HX + HO
J, PA = dict(B.J), B.PARENT; names = list(J); mats = skins.gear(); skin = skins.hide(who); HEAD = names.index('Bip01 Head'); drop = lambda *os: [bpy.data.objects.remove(o) for o in os]
lids = {np.sign(e['at'][0]): (e['at'], e['r'], 19, 15) for e in H.eyes}; face = talk.Face(H.line, H.wide - .4, H.arch[0] + 1.6, (-1.5, -2.5), 13., H.gap * 1.05, [lids.get(k, (None, 0, 0, 0)) for k in (-1, 1)], 6.5, 2.4); face.under = 13.
arm = bones(who + '_bones', J, PA); out = []; only = lambda o: wear(o, names, np.repeat(np.eye(len(names), dtype=F)[HEAD][None], len(o.data.vertices), 0), arm)
# ---- the head
s = H.sculpt(.13 * Q); hi = put('head_hi', place(s.p), s.q, skin.m, s.m); x, y, z = s.p.T
keep = np.exp(-(np.abs(z - H.line(x)) / 3.) ** 2) * (y > 5) * (np.abs(x) < H.wide + 1) + .35 * (y > 3) * (z > -20) + .5 * s.m['wart']
for e in H.eyes: keep = keep + np.exp(-(nrm(s.p - V3(*e['at']) - V3(0, e['r'], 0)) / 3.2) ** 2)
lo = thin(hi, 14500, who + '_head', np.clip(keep, 0, 1)); c0, c1 = H.cave; ears = [((k * H.ear_at[0], H.ear_at[1], H.ear_at[2]), 1.55) for k in (-1, 1)]
cut = sheet(lambda P: (nrm((P - V3(*c0)) / V3(*c1)) < 1.03).astype(int), ears, 3.2, -22., 8.6); unwrap(lo, lambda c, n: cut((c - HO) / HX, n), worth=WORTH, slits=[lambda a, b: (a[0] * b[0] <= 0) and a[1] < HO[1] - 2]); bake(lo, [hi], who + '_head', SIZE, .35, 7.); drop(hi)
P = (points(lo) - HO) / HX; keys(lo, face.shapes(P), place)
def nod(P):
    d = V3(0, .81, .58); a = smooth01((P - V3(*J['Bip01 Head'])) @ d, -10, 1.5); b = smooth01((P - V3(*J['Bip01 Neck'])) @ d, -9, 3); W = np.zeros((len(P), len(names)), F); W[:, HEAD] = a; W[:, names.index('Bip01 Neck1')] = (1 - a) * b; W[:, names.index('Bip01 Spine2')] = (1 - a) * (1 - b); return cap(W)
wear(lo, names, nod(points(lo)), arm); out.append(lo)
# ---- mouth and eyes in one small picture
tooth, gum, eye, hs, ls, hold = bone('tooth', (.27, .185, .078), (.12, .070, .028)), flesh('gum'), skins.eye(who), [], [], []
for low in (0, 1):
    for k, m, n in ((H.teeth(low), tooth, 1500), (H.gums(low), gum, 700)): o = put('m', k.p, k.q, m, k.m); hs.append(o); ls.append(thin(o, n, 'ml')); hold.append(low)
for p, q, m in H.eyeballs(): o = put('eye', p, q, eye.m, m); hs.append(o); ls.append(thin(o, 900, 'el')); hold.append(0)
forms = {}
for o, low in zip(ls, hold):
    for k, v in face.shapes(points(o), fixed=low).items(): forms.setdefault(k, []).append(v)
hi = join(hs, 'mouth_hi'); lo = join(ls, who + '_mouth'); smart(lo); bake(lo, [hi], who + '_mouth', SIZE // 2, .15, 2.); drop(hi); lo.data.vertices.foreach_set('co', (place(points(lo)) * .01).ravel()); lo.data.update(); keys(lo, {k: np.concatenate(v) for k, v in forms.items()}, place); only(lo); out.append(lo)
# ---- what the head wears
def within(G, share, least, most):
    """The same shares, drawn in alike until the whole set keeps to so many triangles."""
    rows = [(len(q) * (1 if np.shape(q)[1] == 3 else 2), p, low) for p, q, _, low, _ in G.rows]; total = lambda f: sum(max(least, min(n, n * low) if low else n * share(n, p) * f) for n, p, low in rows); a, b = .02, 1.
    if total(1.) > most:
        for _ in range(30): m = (a + b) / 2; a, b = (m, b) if total(m) < most else (a, m)
    else: a = 1.
    log('shares', round(a, 3), 'of', round(total(1.)), 'parts', len(rows)); return lambda n, p: share(n, p) * a
def lighter(G, name, share, least, cage, ambient, *skin_):
    share = within(G, share, least, 48000 if 'harness' in name else 15000)
    hi = objects(G, mats, name + '_hi'); ls, W = light_parts(G, share, 'g', *skin_, least=least); lo = join(ls, name); lo.data.validate(); smart(lo); log(name, len(lo.data.polygons)); bake(lo, [hi], name, SIZE, cage, ambient); drop(hi); return lo, W
G = rigs.HEADGEAR[who](H); G.rows = [(place(p), *r) for p, *r in G.rows]; lo, _ = lighter(G, who + '_headgear', lambda n, p: .3 if n < 200 else .20 if n < 2500 else .08 if n < 12000 else .03, 10, .2, 5.); only(lo); out.append(lo)
# ---- body
def thick(n):
    if 'Finger' in n: return 3.4
    return next((r for k, r in (('Hand', 7.5), ('Forearm', 11), ('UpperArm', 14), ('Clavicle', 15), ('Pelvis', 24), ('Spine2', 30), ('Spine1', 26), ('Spine', 22), ('Neck1', 14), ('Neck', 16), ('Thigh', 20), ('Calf', 14), ('Foot', 13), ('Toe0', 12)) if n.endswith(k)), None)
tips = {f'Bip01 {s} Finger{f}2': np.array(t) * [k, 1, 1] for s, k in (('R', 1), ('L', -1)) for f, t in B.TIP.items()}; tips.update({f'Bip01 {s} Toe0': (19.5 * k, 24, 2) for s, k in (('R', 1), ('L', -1))})
def allow(n, P):
    side = -1 if ' L ' in n else 1 if ' R ' in n else 0; x = P[:, 0] * side
    return smooth01(46 - np.abs(P[:, 0]), 0, 14) if not side else smooth01(x, 6, 20) if 'Clavicle' in n else smooth01(x, -2, 3)
s = B.flesh_skin(.36 * Q); hi = put('body_hi', s.p, s.q, skin.m, s.m); x, y, z = s.p.T; lo = thin(hi, 19000, who + '_body', np.clip(.55 * (np.abs(x) > 93) + .25 * (y > 0), 0, 1))
def pieces(c, n):
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]; along = (x - 39) * .785 - (z - 204) * .62; side = np.sign(c[:, 0]) * 10; palm = (n @ V3(0, 0, -1) - .55 * n[:, 0] * np.sign(c[:, 0])) > 0; return np.where(along > 66, np.where(palm, 3, 4) + side, np.where(along > 7, 5 + side, np.where(y > -14, 1, 2)))
unwrap(lo, pieces, slits=[lambda a, b: abs(a[0]) > 42 and (a[2] - (204 - (abs(a[0]) - 39) * .79)) < 0 and (a[1] + 8) * (b[1] + 8) <= 0]); bake(lo, [hi], who + '_body', SIZE, 1., 14.); drop(hi)
_, W = limbs(points(lo), J, PA, tips, thick, allow); W = even(lo, W, 4); wear(lo, names, W, arm); out.append(lo); BP, BW = points(lo), W
# ---- trousers and boots
hs, ls, ws = [], [], []; s = B.cloth_skin(.42 * Q); o = put('trousers', s.p, s.q, mats[rigs.WEARS[who]], s.m); hs.append(o); t = thin(o, 6500, 'tl'); ls.append(t); no = ('Clav', 'Arm', 'arm', 'Hand', 'Finger', 'Toe')
_, w = limbs(points(t), J, PA, tips, thick, lambda n, P: allow(n, P) * (0. if any(k in n for k in no) else 1.)); ws.append(even(t, w, 6)); TP, TW = points(t), ws[0]
for i in (1, -1):
    s = B.boot_skin(.36 * Q, i); o = put('boot%d' % i, s.p, s.q, mats['boot'], s.m); hs.append(o); ls.append(thin(o, 2600, 'bl%d' % i)); p, q = mesh_of(B.sole, (4, -34, -1), (36, 30, 5), .25); o = put('sole%d' % i, p * V3(i, 1, 1), q[:, ::i], mats['solerubber']); hs.append(o); ls.append(thin(o, 900, 'sl%d' % i))
    for t in ls[-2:]: _, w = limbs(points(t), J, PA, tips, thick, lambda n, P: 1. if n.endswith(('Calf', 'Foot', 'Toe0')) and (' R ' if i > 0 else ' L ') in n else 0.); ws.append(w)
hi = join(hs, 'cloth_hi'); lo = join(ls, who + '_clothes'); W = np.concatenate(ws); smart(lo, angle=66); bake(lo, [hi], who + '_clothes', SIZE, .9, 10.); drop(hi); wear(lo, names, W, arm); out.append(lo)
# ---- all that is strapped on; without bones of its own a piece follows the nearest skin or cloth
G = rigs.BODYGEAR[who](H); lo, W = lighter(G, who + '_harness', lambda n, p: .22 if n < 200 else .13 if n < 2500 else .038 if n < 12000 else .0125, 12, .45, 9., np.concatenate([BP, TP]), np.concatenate([BW, TW]), names); wear(lo, names, W, arm); out.append(lo)
for o in out: log(o.name, len(o.data.vertices), len(o.data.polygons))
log('triangles', sum(len(o.data.polygons) for o in out)); bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{who}.blend'), compress=True); export(OUT / f'{who}.glb', arm, out)
