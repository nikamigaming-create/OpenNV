"""A heavy hooded robe of brown homespun, cut to the owned big mutant. Only the cloth is ours to keep: the body is measured, shown on the stage and thrown away.
robe.py look|bake"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_kit import *
from body import REST, UNIT, world, shapes, skinned, main_bone
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = 'mutant_robe'; rng = np.random.default_rng(31); B = Body(NAME); A = B.add; FLIP = np.array([-1, -1, 1.])      # they look along +Y, this kit along -Y
at = lambda n: REST['Bip01 ' + n][:3, 3] * UNIT * FLIP; SIDE = {1: 'L', -1: 'R'}; assert at('L UpperArm')[0] > 0
SH, EL, WR = at('L UpperArm'), at('L Forearm'), at('L Hand'); m_ = lambda p: p * [-1, 1, 1]
SHAPES = list(shapes('bare', 'base')); BODY = [(s, skinned(s, REST) * FLIP, main_bone(s)) for s in SHAPES]; LEFT_OUT = ('HeadGear', 'LoinCloth', 'GreaveR03', 'WristTies')

# ---- weights: what the skin beneath follows, evened out; below the hips the legs carry the cloth ---------------------------------------------
KEEP = {f'Bip01 {b}' for b in ('Pelvis', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Neck1', 'Head')} | {f'Bip01 {s} {b}' for s in 'LR' for b in ('Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Thigh', 'Calf')}; ORDER = sorted(KEEP)
pts, wts = [], []
for s, v, _ in BODY:
    if not s['name'].startswith('NEW_UV_lo:'): continue
    w = np.zeros((len(v), len(ORDER)))
    for n, _, i, x in s['bind']:
        n = n if n in KEEP else f'Bip01 {n.split()[1]} Hand' if 'Finger' in n else f'Bip01 {n[6]} Forearm' if 'ForeTwist' in n else f'Bip01 {n[6]} UpperArm' if 'UpArm' in n else 'Bip01 Head' if 'Pony' in n else 'Bip01 Pelvis'
        w[i, ORDER.index(n)] += x
    pts.append(v); wts.append(w)
pts, wts = np.vstack(pts), np.vstack(wts); wts /= np.maximum(wts.sum(1, keepdims=True), 1e-6); TREES = {}
def follow(v, only=None, n=40, near=.055):
    """The mean of what the nearest skin follows. With only, just the skin that follows those bones counts, so no point is left without one."""
    ok = np.array([not only or any(o in b for o in only) for b in ORDER]); out = np.zeros((len(v), len(ORDER)))
    if only not in TREES:
        own = np.nonzero(wts[:, ok].sum(1) > .3)[0]; tree = KDTree(len(own)); [tree.insert(pts[i], int(i)) for i in own]; tree.balance(); TREES[only] = tree
    tree = TREES[only]
    for k, p in enumerate(v):
        q = tree.find_n(p, n); d = np.array([x[2] for x in q]); w = np.exp(-((d - d.min()) / near) ** 2); out[k] = w @ wts[[x[1] for x in q]]
    return out * ok
def pack(W, v):
    z = v[:, 2]; W = W / np.maximum(W.sum(1, keepdims=True), 1e-6); col = lambda b: ORDER.index('Bip01 ' + b); low = np.clip((1.42 - z) / .22, 0, 1)[:, None]; L = np.zeros_like(W); side = np.clip(v[:, 0] / .26, -1, 1); leg = np.clip((1.34 - z) / .58, 0, 1) * .91; calf = np.clip((.80 - z) / .56, 0, 1) * .74
    L[:, col('Pelvis')] = 1 - leg
    for s, b in ((1, 'L'), (-1, 'R')): L[:, col(b + ' Thigh')] = leg * (1 - calf) * (.5 + .5 * s * side); L[:, col(b + ' Calf')] = leg * calf * (.5 + .5 * s * side)
    W = W * (1 - low) + L * low; top4 = np.sort(W, axis=1)[:, -4]; W[W < top4[:, None]] = 0; W /= W.sum(1, keepdims=True); return W
TORSO = ('Pelvis', 'Spine', 'Neck', 'Clavicle', 'Thigh', 'Calf'); piece_w = {}
def dressed(kind):
    """A weight function that remembers which skin the piece lies on."""
    def g(v):
        if kind == 'hood': t = np.clip((.06 - v[:, 1]) / .20, 0, 1) * np.clip((v[:, 2] - 1.98) / .16, 0, 1); W = follow(v, ('Neck', 'Spine2', 'Clavicle')); W /= np.maximum(W.sum(1, keepdims=True), 1e-6); W *= (1 - t)[:, None]; W[:, ORDER.index('Bip01 Head')] += t; W[:, ORDER.index('Bip01 Neck1')] *= .6
        elif kind[0] == 'sleeve': W = follow(v, (f'{kind[1]} UpperArm', f'{kind[1]} Forearm', f'{kind[1]} Clavicle', 'Spine2')); return four(W)
        elif kind == 'cape': W = follow(v, ('Neck', 'Spine', 'Clavicle', 'UpperArm'))
        else: W = follow(v, TORSO); return pack(W, v)
        return four(W)
    def four(W): t4 = np.sort(W, axis=1)[:, -4]; W[W < t4[:, None]] = 0; return W / np.maximum(W.sum(1, keepdims=True), 1e-6)
    return g

# ---- the cut ----------------------------------------------------------------------------------------------------------------------------------
ph = rng.uniform(0, 6.3, 12)
def hang(a, t, k0, k1): w = 1.4 * np.abs(np.sin(k0 * a + ph[0] + .7 * np.sin(2.1 * t + ph[1]))) ** .65 - .9; u = np.sin(k1 * a + ph[2] - 1.1 * t) * .5 + np.sin(3 * a + ph[3]) * .5; return w * .7 + u * .5 + .16 * np.sin(25 * a + ph[4] + 3 * t)
rows = curve([(2.24, .21, .20, .02), (2.15, .40, .27, .05), (2.02, .455, .345, .055), (1.84, .435, .355, .065), (1.62, .415, .355, .075), (1.46, .405, .345, .115), (1.34, .43, .375, .135), (1.00, .50, .455, .14), (.55, .58, .54, .125), (.08, .65, .62, .11)], 200)
def rob(z, a, out=0.):
    z, a = np.broadcast_arrays(np.asarray(z, float), np.asarray(a, float)); q = -z; w, d, c = [np.interp(q, -rows[:, 0], rows[:, i]) for i in (1, 2, 3)]; t = np.clip((2.1 - z) / 2.0, 0, 1); pinch = .30 + .70 * np.clip(np.abs(z - 1.46) / .20, 0, 1); r = hang(a, t, 6.5, 11) * .070 * t ** .6 * pinch + out; over = .050 * np.exp(-((z - 1.56) / .055) ** 2) * (.6 + .4 * np.sin(4 * a + ph[5]))   # cloth pulled up over the belt
    return np.stack([(w + r + over) * np.sin(a), c - (d + r + over) * np.cos(a), z], -1)
def ragged(a, seed, deep): k = np.random.default_rng(seed).uniform(0, 6.3, 6); w = .45 + .25 * np.sin(4 * a + k[0]) + .16 * np.sin(11 * a + k[1]) + .14 * np.sin(23 * a + k[2]) + .10 * np.sin(41 * a + k[3]); return deep * np.clip(w, 0, 1.2) ** 1.8
n = 107; a = np.linspace(-math.pi, math.pi, n); T = np.linspace(0, 1, 40)[:, None]; hem = .125 + .05 * np.cos(a) + ragged(a, 7, .13); P = rob(2.23 - (2.23 - hem) * T, a[None]); parts = {}
SHEETS = []
def cloth(P, mat, kind, atlas, thick=.018, flush=False, away=None):
    if not flush:                                                                                                     # the outer face alone, facing out: what the fitting is judged by
        v, f = grid(P); f = np.array([g for g in f if len(g) == 4]); c = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]); f = f[:, ::-1] if (c * (v[f].mean(1) - v.mean(0))).sum() < 0 else f; SHEETS.append(dict(v=v.copy(), f=f, kind=kind, push=np.zeros(len(v))))
    B.plate(P, mat, 'x', atlas, thick=thick, bevel=0, flush=flush, away=away); B.parts[-1]['kind'] = kind; return B.parts[-1]
cloth(P, 'homespun', 'torso', 'body')
for a0, z0, w, h, mat in ((.55, .62, .30, .26, 'patch'), (-.95, .42, .28, .30, 'patch2'), (2.2, .80, .34, .32, 'patch'), (-2.4, .50, .30, .28, 'patch2'), (-.62, 1.70, .20, .19, 'patch2')):
    U, S = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(-.5, .5, 9), indexing='xy'); q = rng.uniform(-.14, .14); P = rob(z0 + (S + q * U) * h, a0 + (U * (1 + .05 * np.sin(9 * S)) - q * S) * w / .55, .015); cloth(P, mat, 'torso', 'body', .010, True, (0, .10, P[..., 2].mean())); loop = np.vstack([P[0, ::2], P[2::2, -1], P[-1, -3::-2], P[-3:0:-2, 0]])
    for p in loop: d = P[4, 4] - p; d /= np.linalg.norm(d); A(tube([p - d * .013, p + d * .005, p + d * .021], .0022, 4, 3), 'rope', 'x', 'body'); B.parts[-1]['kind'] = 'torso'
def sleeve(g):
    f = (lambda p: p) if g > 0 else m_; d1 = (EL - SH) / np.linalg.norm(EL - SH); d2 = (WR - EL) / np.linalg.norm(WR - EL); ax = curve([SH - d1 * .20, SH - d1 * .04, (SH + EL) / 2, EL + V(0, .0, -.005), (EL + WR) / 2 - V(0, 0, .02), WR + d2 * .02 - V(0, 0, .045)], 24); tn = np.gradient(ax, axis=0); tn /= np.linalg.norm(tn, axis=1)[:, None]; s = np.linspace(0, 1, 24); R = np.interp(s, [0, .18, .42, .62, .82, 1], [.15, .19, .20, .20, .225, .265]); an = np.linspace(-math.pi, math.pi, 41); out = []
    for i in range(24):
        x = np.cross(tn[i], (0, 0, 1.)); x /= np.linalg.norm(x); y = np.cross(x, tn[i]); t = s[i]; w = 1 + (.085 * np.sin(5 * an + ph[6] + 2 * t + g) + .055 * np.sin(9 * an + ph[7] - 3 * t)) * (.3 + t) + .045 * math.sin(26 * t) * math.exp(-((t - .56) / .14) ** 2); down = np.clip(-np.sin(an), 0, 1) ** 1.4 * .55 * max(0, t - .45) / .55; out.append(ax[i] + (R[i] * w * np.cos(an))[:, None] * x * .92 + (R[i] * w * np.sin(an) * (1 + down))[:, None] * y + tn[i] * (ragged(an, 5 + g, .06) * (t == 1))[:, None])
    P = np.array([f(q) for q in out]); cloth(P, 'homespun', ('sleeve', SIDE[g]), 'top'); A(ring(P[-3, :-1], .012, 6), 'homespun', 'x', 'top'); B.parts[-1]['kind'] = ('sleeve', SIDE[g])
sleeve(1); sleeve(-1)
# a short cape over the shoulders, worn through at the edge
T, U = np.meshgrid(np.linspace(0, 1, 14), np.linspace(-math.pi, math.pi, 97), indexing='ij'); tear = ragged(U, 13, .14); drop = T * (.46 - tear + .05 * np.sin(2 * U + 1)); Z = 2.35 - drop + .02 * np.abs(np.sin(U)) ** 2; w = np.interp(drop, [0, .10, .20, .34, .48], [.235, .47, .645, .725, .745]); d = np.interp(drop, [0, .10, .20, .34, .48], [.235, .33, .395, .43, .45]); rf = (.030 * np.sin(8 * U + ph[8]) + .016 * np.sin(17 * U + ph[9])) * T ** 1.2
cloth(np.stack([(w + rf) * np.sin(U), .045 - (d + rf) * np.cos(U), Z], -1), 'homespun2', 'cape', 'top')
# the hood
path = curve([(0, .30, 2.10), (0, .235, 2.36), (0, .06, 2.545), (0, -.18, 2.60), (0, -.44, 2.525), (0, -.60, 2.405)], 28); t = np.linspace(0, 1, 28); hw = np.interp(t, [0, .25, .5, .75, .92, 1], [.27, .275, .255, .232, .208, .210]); dp = np.interp(t, [0, .25, .5, .75, .92, 1], [.12, .36, .50, .52, .47, .42]); an = np.linspace(-1, 1, 41); out = []
for i, p in enumerate(path): q = an * math.pi * .63; out.append(np.stack([hw[i] * np.sin(q) * (1 + .035 * np.sin(7 * an + 5 * t[i])), p[1] + .17 * np.abs(an) ** 2 * t[i] + .016 * np.sin(8 * an + 10 * t[i]), p[2] - dp[i] * (1 - np.cos(q)) / 1.40 + .014 * np.sin(13 * t[i] + 5 * an) - .020 * np.exp(-(an / .12) ** 2) * math.sin(math.pi * t[i]) + .016 * np.exp(-(an / .05) ** 2)], -1))
out = np.array(out); cloth(out, 'homespun', 'hood', 'top', .020); A(tube(out[-1], .016, 8, 48), 'homespun', 'x', 'top'); B.parts[-1]['kind'] = 'hood'
# rope, twice round and knotted, its ends hanging
ba = np.linspace(-math.pi, math.pi, 84, endpoint=False)
for turn_, z in enumerate((1.475, 1.425)):
    for k in range(3): c = 21 * ba + k * 2 * math.pi / 3; A(ring(rob(z + .013 * np.sin(c) + .008 * np.sin(2 * ba + turn_), ba, .030 + .013 * np.cos(c)), .0135, 4), 'rope', 'x', 'top'); B.parts[-1]['kind'] = 'torso'
kn = rob(1.45, .35, .055)
for off, r in ((V(0, 0, .012), .034), (V(.018, -.006, -.018), .030), (V(-.020, -.004, -.014), .028)): A(ring([kn + off + V(r * math.cos(q), -.018 * math.sin(2 * q), r * .8 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 16, endpoint=False)], .017, 6), 'rope', 'x', 'top'); B.parts[-1]['kind'] = 'torso'
for dx, L in ((.03, .62), (-.03, .48)):
    line = [V(*rob(1.43 - L * q, .35 + dx * (1 + q), .060)) for q in np.linspace(0, 1, 8)]; A(tube(line, .017, 7, 26, 16, .18), 'rope', 'x', 'top'); B.parts[-1]['kind'] = 'torso'; A(ball(.030, 10, 6), 'rope', 'x', 'top', move(*line[-1])); B.parts[-1]['kind'] = 'torso'
    for q in range(7): e = V(rng.uniform(-.022, .022), rng.uniform(-.018, .012), -rng.uniform(.06, .10)); A(tube([line[-1] - V(0, 0, .015), line[-1] + e * .6, line[-1] + e], [.006, .005, .002], 4, 4), 'rope', 'x', 'top'); B.parts[-1]['kind'] = 'torso'

# ---- fitting: in every pose the body has to stay inside ------------------------------------------------------------------------------------------
for q in B.parts:
    q['W'] = dressed(q['kind'])(q['v']); assert np.allclose(q['W'].sum(1), 1), ('points that follow nothing', q['kind'])
POSES = {None: REST} | {k: world(k) for k in ('idle', 'walk', 'walk2', 'attack', 'hit')}; INV = {b: np.linalg.inv(REST[b]) for b in ORDER}
def bent(v, W, pose):
    """Exactly what the game does: each bone's place after the inverse of its place at rest."""
    h = np.c_[v * FLIP / UNIT, np.ones(len(v))]; out = np.zeros((len(v), 3))
    for k, b in enumerate(ORDER):
        i = W[:, k] > 0
        if i.any(): out[i] += (h[i] @ (POSES[pose][b] @ INV[b]).T)[:, :3] * W[i, k:k + 1]
    return out * UNIT * FLIP
def covered(s, v, bones):
    """Skin that the cloth has to hide: not the hands, the face or the boots."""
    if any(k in s['name'] for k in LEFT_OUT + ('teeth', 'Teeth', 'tongue', 'bands')): return np.zeros(len(v), bool)
    hand = np.array(['Hand' in b or 'Finger' in b for b in bones]); head = np.array(['Head' in b or 'Neck1' in b for b in bones]); wrist = np.abs(v[:, 0]) > WR[0] - .06; return ~hand & ~head & ~wrist & (v[:, 2] > .20)
NAMES = np.concatenate([b[covered(s, v, b)] for s, v, b in BODY]); UNDER = {p: np.vstack([(skinned(s, POSES[p]) * FLIP)[covered(s, v, b)] for s, v, b in BODY]) for p in POSES}
for q in SHEETS: q['W'] = dressed(q['kind'])(q['v'])
seen = {}
def poke(pose, push=False):
    """Skin outside every sheet near it. With push the nearest sheet is told how far to give way there."""
    trees = [BVHTree.FromPolygons(bent(q['v'], q['W'], pose).tolist(), q['f'].tolist()) for q in SHEETS]; count = 0; worst = 0
    for n_, p in enumerate(UNDER[pose]):
        best = None; hidden = False
        for k, tr in enumerate(trees):
            if not any(o in NAMES[n_] for o in ('Clavicle', 'Arm', 'arm')) and SHEETS[k]['kind'][0] == 'sleeve': continue             # an arm beside the hip hides nothing of it
            co, no, i, d = tr.find_nearest(Vector(p), .25)
            if co is None: continue
            if (Vector(p) - co).dot(no) < 0: hidden = True; break
            if best is None or d < best[0]: best = (d, k, i)
        if hidden or best is None: continue
        count += 1; worst = max(worst, best[0])
        if push is None: key_ = (str(pose), NAMES[n_][6:], str(SHEETS[best[1]]['kind']), 'far' if best[0] > .06 else 'near'); seen[key_] = seen.get(key_, 0) + 1
        if best[0] > .06: continue
        if push: q = SHEETS[best[1]]; g = q['f'][best[2]]; q['push'][g] = np.maximum(q['push'][g], min(best[0] + .008, .03))
    return count, worst
def give():
    """Each sheet swells smoothly where it was told to, and all that is sewn to it goes along."""
    for q in SHEETS:
        if not q['push'].any() or q.get('full'): continue
        v, f = q['v'], q['f']; c = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]); nrm = np.zeros_like(v); [np.add.at(nrm, f[:, k], c) for k in range(4)]; nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)[:, None]
        tr = KDTree(len(v)); [tr.insert(p, i) for i, p in enumerate(v)]; tr.balance(); amount = np.zeros(len(v)); way = np.zeros_like(v)
        for i in range(len(v)): near = tr.find_range(v[i], .12); j = [x[1] for x in near]; w = np.exp(-(np.array([x[2] for x in near]) / .06) ** 2); amount[i] = (w * q['push'][j]).max(); way[i] = w @ nrm[j]
        shift = way / np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None] * amount[:, None]
        for part in B.parts:
            if part['kind'] != q['kind']: continue
            near = [tr.find_n(p, 4) for p in part['v']]; w = np.array([[1 / (x[2] + 1e-4) for x in n] for n in near]); w /= w.sum(1, keepdims=True); part['v'] = part['v'] + (shift[[[x[1] for x in n] for n in near]] * w[..., None]).sum(1)
        q['v'] = v + shift; q['push'][:] = 0; q['total'] = q.get('total', 0) + amount.max()
        if q['total'] > .035: q['full'] = True
print('as cut', {str(p): poke(p, None) for p in POSES}, seen, flush=True); seen.clear()
for round_ in range(8):
    if not any([poke(p, True)[0] for p in POSES]): break
    give()
print('left', {str(p): poke(p, None) for p in POSES}, seen, 'given', {str(q['kind']): round(q.get('total', 0), 3) for q in SHEETS}, flush=True)

# ---- surfaces, bones ---------------------------------------------------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
LOOKS |= {'homespun': dict(kind='cloth', tone='5a4431', alt='3f2f22', pale='8d765a'), 'homespun2': dict(kind='cloth', tone='4b3929', alt='33271c', pale='7d684f'), 'patch': dict(kind='cloth', tone='6b6047', alt='4f4735', pale='978a6c'), 'patch2': dict(kind='cloth', tone='3f3a35', alt='2c2925', pale='6b645b'), 'rope': dict(kind='cloth', tone='9a845c', alt='6f5d3f', pale='bda97f', weave=60)}
mats = {k: surface(k, LOOKS[k], .85) for k in {q['mat'] for q in B.parts}}
def stage(pose, x, deg):
    """The cloth and the body in a pose, only to be looked at."""
    made_ = []
    for s, v, b in BODY:
        if any(k in s['name'] for k in LEFT_OUT): continue
        me = bpy.data.meshes.new('body'); me.from_pydata((skinned(s, POSES[pose]) * FLIP).tolist(), [], s['f'].tolist()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(SKIN); o = bpy.data.objects.new('body', me); bpy.context.collection.objects.link(o); made_.append(o)
    for q in B.parts: me = bpy.data.meshes.new('cloth'); me.from_pydata(bent(q['v'], q['W'], pose).tolist(), [], [list(g) for g in q['f']]); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(mats[q['mat']]); o = bpy.data.objects.new('cloth', me); bpy.context.collection.objects.link(o); made_.append(o)
    for o in made_: o.location.x = x; o.rotation_euler.z = math.radians(deg)
    return made_
def skin(): m = bpy.data.materials.new('skin'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = rgb('7f8a55'); return m
SKIN = skin(); print('triangles', B.triangles())
if 'look' in ARG:
    daylight(); o = stage('idle', 0, 0)
    for nme, d in (('front', 0), ('three', -38), ('left', 90), ('back', 180)): shoot(f'robe-{nme}', (0, 0, 1.15), d, 4.6, 1.7, samples=10)
    shoot('robe-face', (0, -.45, 2.0), -24, 2.0, 1.95, samples=14); [bpy.data.objects.remove(q) for q in o]
    for i, p in enumerate((None, 'walk', 'walk2', 'attack', 'hit')): stage(p, (i - 2) * 2.5, 30)
    shoot('robe-row', (0, 0, 1.2), 0, 17, 2.0, (1800, 520), 44, 12)
if 'bake' in ARG:
    for q in B.parts: q['v'] = q['v'] * FLIP; q['bone'] = (lambda W: lambda v: {b: W[:, k] for k, b in enumerate(ORDER) if W[:, k].any()})(q['W'])
    used = [b for k, b in enumerate(ORDER) if any(q['W'][:, k].any() for q in B.parts)]; arm = rig(NAME, {'Bip01 Pelvis': (None, REST['Bip01 Pelvis'][:3, 3] * UNIT)} | {b: ('Bip01 Pelvis', REST[b][:3, 3] * UNIT) for b in used if b != 'Bip01 Pelvis'}); made = build(B, mats, arm); print('pieces', {o.name: len(o.data.polygons) for o in made.values()}, 'bones', used)
    bake(list(made.values()), 2048, 6); save(arm, list(made.values()), NAME, 'people', False)
