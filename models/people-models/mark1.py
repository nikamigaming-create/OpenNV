"""The first advanced power armour: cuts every plate, joins, hoses, gauntlets and the horned helmet."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mark1_shapes import *
PX_BODY, PX_HEAD = .00095, .00052
HEAD = one(Head=1); UP = one(RUpArmTwistBone=.35, R_UpperArm=.65); FORE = one(R_Forearm=1)
def cowl_weights(p): out = smooth(.20, .38, p[:, 0]); return {'Bip01 Spine2': 1 - .45 * out, 'Bip01 R Clavicle': .45 * out}
def pauldron_weights(p): return {'Bip01 R Clavicle': np.full(len(p), .30), 'Bip01 RUpArmTwistBone': np.full(len(p), .70)}
def torso(p): w = trunk_weights(p); out = {}; [out.__setitem__(b if 'Arm' not in b and 'Clav' not in b else 'Bip01 Spine2', out.get(b if 'Arm' not in b and 'Clav' not in b else 'Bip01 Spine2', 0) + k) for b, k in w.items()]; return out
def sleeve_weights(p):
    along = (p - ELBOW) @ ((WRIST - ARM0) / np.linalg.norm(WRIST - ARM0)); fore = smooth(-.055, .055, along); hand = smooth(.20, .25, along); top = smooth(-.15, -.25, along); return {'Bip01 R UpperArm': (1 - fore) * (1 - top) , 'Bip01 RUpArmTwistBone': (1 - fore) * top, 'Bip01 R Forearm': fore * (1 - hand), 'Bip01 R Hand': fore * hand}
BODY = [
    Plate('cowl', cowl, .40, .92, draw_cowl, 22, 44, cowl_weights, (.12, 0, 1.45), ('top', 'bottom'), .010),
    Plate('breast', breast, .33, .30, draw_breast, 20, 18, lambda p: torso(p), (0, 0, 1.3), ('top', 'bottom', 'right')),
    Plate('belly', belly, .21, .28, draw_belly, 25, 16, lambda p: torso(p), (0, 0, 1.1), ('top', 'bottom', 'right')),
    Plate('back', back, .43, .27, draw_back, 18, 14, lambda p: torso(p), (0, 0, 1.2), ('top', 'bottom', 'right')),
    Plate('pack', pack, .36, .21, draw_pack, 28, 20, one(Spine2=.75, Spine1=.25), (0, 0, 1.28), ('top', 'bottom'), puff=.4),
    Plate('pauldron', pauldron, .26, .54, draw_pauldron, 16, 30, pauldron_weights, ARM0 + [.08, 0, -.04]),
    Plate('lame', lame(.150, .062, .083, .078, 150), .066, .38, draw_lame, 5, 24, UP, ARM0 + [.15, 0, -.09]),
    Plate('elbow', elbow, .14, .20, draw_cup, 12, 14, one(R_UpperArm=.5, R_Forearm=.5), ELBOW),
    Plate('vambrace', vambrace, .19, .38, draw_vambrace, 14, 30, FORE, (ELBOW + WRIST) / 2, ('top', 'bottom')),
    Plate('thigh', thigh, .34, .44, draw_thigh, 16, 26, one(R_Thigh=1), (.10, .02, .70)),
    Plate('knee', knee, .19, .21, draw_cup, 13, 16, one(R_Thigh=.5, R_Calf=.5), (.10, .02, .51)),
    Plate('greave', greave, .33, .50, draw_greave, 18, 34, one(R_Calf=1), (.10, -.01, .30), ('top', 'bottom')),
    Plate('boot', boot, .19, .70, draw_boot, 14, 40, boot_weights, (.10, .03, .06), ('top',)),
    Plate('tasset', tasset, .24, .25, draw_tasset, 13, 14, one(Pelvis=.45, R_Thigh=.55), (.05, .02, .90)),
    Plate('cod', cod, .21, .10, draw_cod, 13, 9, one(Pelvis=1), (0, 0, .9), ('bottom', 'right')),
    Plate('rump', rump, .19, .17, draw_cod, 9, 10, one(Pelvis=.75, R_Thigh=.25), (0, 0, .9), ('bottom', 'right')),
    Plate('belt', belt, .066, .56, draw_belt, 7, 40, one(Pelvis=.8, Spine=.2), (0, .02, 1.02), ('top', 'bottom'))]
SOFT = [Plate('under', under, .56, 1.0, lambda c, P: None, 25, 36, lambda p: torso(p), (0, .02, 1.25), ()),
    Plate('sleeve', sleeve, .52, .36, lambda c, P: None, 42, 14, sleeve_weights, ELBOW, ()),
    Plate('gorget', gorget, .125, .60, lambda c, P: None, 12, 30, lambda p: {'Bip01 Neck': smooth(1.60, 1.52, p[:, 2]) * .5 + .3, 'Bip01 Spine2': smooth(1.56, 1.50, p[:, 2]) * .2 + .0001, 'Bip01 Head': smooth(1.54, 1.61, p[:, 2]) * .7}, (0, 0, 1.55), ())]
HELM = Plate('shell', shell, .36, .42, draw_shell, 52, 54, HEAD, (0, 0, 1.72), ('bottom',), .006)

def body_charts():
    k = {}
    for i, p in enumerate(BODY): k[p.name] = p.chart(PX_BODY, 400 + i * 41)
    for i, (p, bands) in enumerate(zip(SOFT, ((.0060, .024), (.0050, .021), (.0060, .018)))): c = Chart(p.high, p.wide, PX_BODY, 900 + i * 53); c.slow = canvas(c, c.seed, bands=bands).astype(np.float32); k[p.name] = c
    for half in ('outer', 'inner'):
        wide, high = (.40, .90) if half == 'outer' else (.17, .72); c = Chart(high, wide, PX_BODY, 1200 + len(k)); top = LEG.top if half == 'outer' else LEG.crotch; Z = top + (LEG.end - top) * c.y / high; near = np.exp(-((Z - .51) / .10) ** 2); c.slow = canvas(c, c.seed).astype(np.float32); rib = near * .005 * ridge(c.y / .022, 2.2); c.height += rib; c.slow = c.slow + rib.astype(np.float32); c.colour *= (1 - .35 * near * (1 - ridge(c.y / .022, 2.2)))[..., None]; k[half] = c
    for name, high, wide, draw in (('hose', .30, .06, lambda c: rubber(c, c.seed)), ('glove', .16, .16, lambda c: canvas(c, c.seed, '3a332a', '1c1813')), ('bar', .30, .06, lambda c: steel(c, c.seed, wear=1.6)), ('finger', .06, .04, lambda c: (rim(c, .004, .0012), steel(c, c.seed, wear=1.5))), ('hand', .11, .10, lambda c: (raised(c, rect(c.x, c.y, .05, .055, .07, .07, .01), .003), rivet(c, .03, .035), rivet(c, .07, .035), rim(c, .006, .002), steel(c, c.seed, wear=1.4)))):
        c = Chart(high, wide, PX_BODY, 1500 + len(k) * 31); draw(c); k[name] = c
    return packed(2048, k), k
def head_charts():
    k = {}; bone = dict(tone=srgb('8f8266'), dark=srgb('5a5140'), bright=srgb('c9bea2')); k['shell'] = HELM.chart(PX_HEAD, 77)
    def horn(c): q = ridge(c.y / .0135, 2.4); c.height += .0030 * q; mid = fbm(c.shape, .010 / c.px, c.seed, 4); c.colour[:] = mix(np.broadcast_to(srgb('6a5a44'), (*c.shape, 3)) * (.25 + .85 * q + .10 * mid)[..., None], np.broadcast_to(srgb('1a1510'), (*c.shape, 3)), (1 - q) * .7); c.rough[:] = .55 + .08 * mid; c.metal[:] = .15
    for name, high, wide, draw in (('horn', .27, .05, horn), ('bar', .16, .04, lambda c: steel(c, c.seed, wear=1.7)), ('hose', .16, .04, lambda c: rubber(c, c.seed, .0095, .0024)), ('cap', .06, .05, lambda c: (rim(c, .004, .0014), steel(c, c.seed, bone, wear=1.5)))): c = Chart(high, wide, PX_HEAD, 300 + 17 * len(k)); draw(c); k[name] = c
    return packed(1024, k), k
def lens_charts():
    a = Atlas(128); c = Chart(.030, .030, .00026, 5); r = np.hypot(c.x / c.wide - .5, c.y / c.high - .5) * 2; net = ridge(c.x / .0021, 6) * ridge(c.y / .0021, 6); c.colour[:] = mix(np.broadcast_to(srgb('ffd21a'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('c07a00'), (*c.shape, 3)), smooth(.35, 1.0, r) * .85) * (.72 + .28 * net)[..., None]; c.rough[:] = .12; return a, {'lens': a.put(c, 2)}

FINGERS = {n: [np.array(p) for p in q] for n, q in dict(Thumb1=[(.652, .030, 1.205), (.685, .068, 1.172), (.712, .088, 1.150), (.735, .102, 1.130)], Finger1=[(.728, .042, 1.190), (.770, .052, 1.165), (.792, .057, 1.147), (.815, .062, 1.126)], Finger2=[(.732, .019, 1.186), (.777, .027, 1.160), (.802, .031, 1.140), (.826, .035, 1.118)], Finger3=[(.724, -.004, 1.176), (.765, .002, 1.150), (.789, .005, 1.131), (.811, .008, 1.110)], Finger4=[(.716, -.025, 1.164), (.748, -.022, 1.141), (.768, -.020, 1.124), (.787, -.018, 1.106)]).items()}
for n, q in FINGERS.items():
    for i, p in enumerate(q[:3]):
        for S, m in (('R', 1), ('L', -1)): JOINTS[f'Bip01 {S} {n}{i or ""}'] = (f'Bip01 {S} Hand' if i == 0 else f'Bip01 {S} {n}{i - 1 or ""}', (round(p[0], 2) * m, round(p[1], 2), round(p[2], 2)))

def gauntlet(q, a, k):
    """A glove whose fingers bend, with a plate on the back of the hand and on every joint."""
    d = (FINGERS['Finger2'][0] - WRIST) / np.linalg.norm(FINGERS['Finger2'][0] - WRIST); up = np.array([.45, 0, .89]); up -= d * up.dot(d); up /= np.linalg.norm(up); across = np.cross(up, d); across *= np.sign(across[1]); c = k['glove']
    T, S = np.meshgrid(np.linspace(0, 1, 12), np.linspace(0, 1, 19), indexing='ij'); wide = curve([(0, .036), (.35, .045), (.75, .052), (1, .047)], T)[..., 0]; thick = curve([(0, .030), (.35, .027), (.8, .022), (1, .015)], T)[..., 0]; phi = 2 * np.pi * S; x, y = oval(phi, 2.6); P = WRIST + d * (-.030 + .150 * T)[..., None] + across * (x * wide + .010 * T)[..., None] + up * (y * thick)[..., None]
    back = smooth(.0, .035, (P - WRIST) @ d); q.sheet(P, a, c, one(R_Hand=1), flip=((P - P.mean(1, keepdims=True)) * grid_normals(P)).sum() < 0); q.add(np.vstack([P[-1, :-1], P[-1, :-1].mean(0)]), [(i, (i + 1) % 18, 18) for i in range(18)], np.dstack(a.uv(c, np.full(19, .5), np.full(19, .9))), one(R_Hand=1)(None))
    T, S = np.meshgrid(np.linspace(0, 1, 10), np.linspace(0, 1, 12), indexing='ij'); phi = np.radians(20 + 140 * S); P = WRIST + d * (.012 + .092 * T)[..., None] + across * (.053 * C_(phi) * (.86 + .14 * T) + .010 * T)[..., None] + up * (.010 + (.024 - .005 * T) * S_(phi) ** .7)[..., None]; N = grid_normals(P); f = (N @ up).sum() < 0; q.sheet(P, a, k['hand'], one(R_Hand=1), flip=f, rolled=ALL, thick=.004, plain=True)
    for n, pts in FINGERS.items():
        fat = .0150 if n == 'Thumb1' else .0128 if n != 'Finger4' else .0115; path = spline(pts, 15)[0]; line = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; joints = [np.argmin(np.linalg.norm(path - p, axis=1)) for p in pts]; bend = [line[j] for j in joints]
        def weights(p, bend=bend, path=path, line=line, n=n):
            at = line[np.linalg.norm(p[:, None] - path[None], axis=2).argmin(1)]; one_, two = smooth(bend[1] - .008, bend[1] + .008, at), smooth(bend[2] - .007, bend[2] + .007, at); return {f'Bip01 R {n}': 1 - one_, f'Bip01 R {n}1': one_ * (1 - two), f'Bip01 R {n}2': two}
        r = fat * np.array([1.05, 1.03, 1, 1, 1.02, 1.04, 1.02, .98, .96, 1.0, .99, .95, .90, .78, .45]); q.tube(np.vstack([pts[0] - d * .012, path]) if n != 'Thumb1' else np.vstack([pts[0] - (pts[1] - pts[0]) * .4, path]), np.r_[r[0], r], a, c, weights, 7)
        for i in range(3):
            A, B = pts[i], pts[i + 1]; g = (B - A) / np.linalg.norm(B - A); o = up - g * up.dot(g) if n != 'Thumb1' else np.array([.2, .45, .87]) - g * g.dot([.2, .45, .87]); o /= np.linalg.norm(o); s = np.cross(o, g); L = np.linalg.norm(B - A); T, S = np.meshgrid(np.linspace(0, 1, 4), np.linspace(0, 1, 7), indexing='ij'); phi = np.radians(10 + 160 * S); rr = fat * (1.24 - .05 * i) * (.9 + .12 * S_(np.pi * T)); P = A + g * (L * (.10 + .78 * T))[..., None] + s * (rr * C_(phi))[..., None] + o * (rr * S_(phi))[..., None]; f = ((P - (A + B) / 2) * grid_normals(P)).sum() < 0; q.sheet(P, a, k['finger'], one(**{f'R_{n}{i or ""}': 1}), flip=f, rolled=('top', 'bottom'), thick=.0025, plain=True)

def ribbed(q, path, r, high, ring, a, c, weights, sides=12):
    """A hose whose ribs stand out in its outline too."""
    p, long = spline(path, 200); n = max(int(long / ring * 3), 12); p, long = spline(path, n + 1); t = np.linspace(0, 1, n + 1); rr = np.interp(t, np.linspace(0, 1, len(np.atleast_1d(r))), np.atleast_1d(r)) if np.ndim(r) else np.full(n + 1, r); q.tube(p, rr + high * np.array([0, .9, .9])[np.arange(n + 1) % 3], a, c, weights, sides, along=c.high * 1.0)

def suit():
    """All of it but the helmet."""
    a, k = kept('mark1', body_charts, open(HERE + '/steel.py').read(), open(HERE + '/mark1_shapes.py').read(), body_charts); steel_ = Piece('armour', 'steel'); soft = Piece('padding', 'steel')
    for p in BODY: both(steel_, lambda q, p=p: p.cut(q, a, k[p.name]))
    SOFT[0].cut(soft, a, k['under']); both(soft, lambda q: SOFT[1].cut(q, a, k['sleeve'])); SOFT[2].cut(soft, a, k['gorget'])
    legs = trousers_of(a, k); soft.v += legs.v; soft.f += [tuple(i + soft.count for i in f) for f in legs.f]; soft.uv += legs.uv; soft.w += legs.w; soft.count += legs.count
    both(steel_, lambda q: gauntlet(q, a, k))
    def fittings(q):
        bar, hose = k['bar'], k['hose']
        for at, out, r in ((ARM0 + [.120, .110, -.012], (.2, .97, .1), .015), (ARM0 + [.100, -.125, .010], (.2, -.97, .1), .015)): at = np.array(at); o = np.array(out) / np.linalg.norm(out); q.turned(at - o * .012, at + o * .016, [(0, r * 1.5), (.35, r * 1.5), (.42, r * 1.05), (.75, r), (.92, r * .8), (.93, r * .45), (1, 0)], a, bar, lambda p: pauldron_weights(p), 14)
        q.turned((.150, .172, 1.415), (.158, .232, 1.405), [(0, .026), (.55, .026), (.62, .021), (.85, .021), (.90, .014), (.70, .012), (.71, 0)], a, bar, one(Spine2=1), 16)
        ribbed(q, [(.156, .222, 1.408), (.160, .262, 1.385), (.150, .268, 1.320), (.142, .246, 1.255), (.140, .205, 1.215)], .0105, .0028, .011, a, hose, lambda p: torso(p), 10)
        def tail(p): k = smooth(1.05, 1.13, p[:, 2]); return {'Bip01 Spine2': .75 * k, 'Bip01 Spine1': .25 * k, 'Bip01 Spine': .4 * (1 - k), 'Bip01 Pelvis': .6 * (1 - k)}
        ribbed(q, [(.085, -.200, 1.180), (.088, -.206, 1.110), (.105, -.200, 1.070), (.130, -.165, 1.045), (.145, -.120, 1.030)], .0110, .0028, .011, a, hose, tail, 10)
        ribbed(q, [(.100, -.200, 1.415), (.110, -.215, 1.470), (.120, -.235, 1.535), (.130, -.255, 1.575)], .0140, .0030, .012, a, hose, one(Spine2=1), 10)
        # Two lamps of dull iron on the belt box, a ring to lift the whole by.
        q.turned((.098, .118, .435), (.098, .150, .437), [(0, .016), (.5, .016), (.6, .012), (.95, .011), (1, 0)], a, bar, one(R_Calf=1), 12)
    both(steel_, fittings); return [steel_, soft], a
def trousers_of(a, k):
    from arroyo import trousers
    return trousers(a, {(s, h): k[h] for s in (1, -1) for h in ('outer', 'inner')}, LEG, fine=.62)

def helmet():
    a, k = kept('mark1_head', head_charts, open(HERE + '/steel.py').read(), open(HERE + '/mark1_shapes.py').read(), head_charts); la, lk = lens_charts(); h = Piece('helmet', 'helm'); both(h, lambda q: HELM.cut(q, a, k['shell'])); eyes = Piece('helmet_eyes', 'lens')
    def lens(q):
        # An almond of glass, bulging a little, set into its pit.
        R, A = np.meshgrid(np.linspace(0, 1, 8), np.linspace(0, 2 * np.pi, 33), indexing='ij'); g = np.radians(24); u = .0355 * R * C_(A); v0 = .0200 * R * S_(A); v = v0 * (1 - .30 * smooth(-.03, .035, u)); x = .0530 + u * math.cos(g) - v * math.sin(g); z = 1.7440 + u * math.sin(g) + v * math.cos(g); base = front_at(np.array([.0530]), np.array([1.744]))[0]; edge = front_at(x, z); y = edge + .0068 + .0045 * (1 - R ** 2); P = np.stack([x, y, z], -1); i = np.arange(8 * 33).reshape(8, 33); q.add(P.reshape(-1, 3), np.c_[i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()], np.dstack(la.uv(lk['lens'], .5 + .49 * R * C_(A), .5 - .49 * R * S_(A))), HEAD(None))
    both(eyes, lens)
    def fittings(q):
        horn, bar, hose, cap = k['horn'], k['bar'], k['hose'], k['cap']; long = .235
        ribbed(q, [(.052, .052, 1.862), (.080, .058, 1.896), (.118, .040, 1.905), (.152, .002, 1.880), (.168, -.040, 1.830), (.166, -.066, 1.772), (.150, -.060, 1.718), (.132, -.028, 1.692)], [.0190, .0250, .0275, .0270, .0255, .0235, .0205, .0170], .0034, .0135, a, horn, HEAD, 11)
        ribbed(q, [(.026, .062, 1.872), (.034, .058, 1.906), (.044, .020, 1.920), (.050, -.030, 1.908), (.050, -.070, 1.878)], [.0100, .0135, .0145, .0135, .0100], .0024, .0100, a, horn, HEAD, 8)
        for at, out, r, l in (((.044, .046, 1.856), (.4, .1, 1.), .0245, .020), ((.112, -.020, 1.690), (1, -.1, 0.), .0230, .026), ((.108, .030, 1.725), (1, .25, 0.), .0170, .030)): at = np.array(at); o = np.array(out) / np.linalg.norm(out); q.turned(at - o * .012, at + o * l, [(0, r), (.55, r), (.62, r * .86), (.86, r * .86), (.95, r * .72), (1, 0)], a, cap, HEAD, 16)
        for at, out in (((.050, .150, 1.612), (.86, .42, -.25)),): at = np.array(at); o = np.array(out) / np.linalg.norm(out); q.turned(at - o * .010, at + o * .042, [(0, .0165), (.30, .0165), (.34, .0205), (.80, .0205), (.88, .0170), (.90, .0110), (.80, .0100), (.81, 0)], a, cap, HEAD, 16)
        # A frame of wire from the cheek down round the jaw, and the hoses that feed the snout.
        pts = [(.070, front_at(np.array([.070]), np.array([1.700]))[0] + .010, 1.700)] + [(x, front_at(np.array([x]), np.array([z]))[0] + .012, z) for x, z in ((.052, 1.668), (.044, 1.635), (.036, 1.602), (.024, 1.584), (0, 1.578))]; path = spline(pts, 40)[0]; q.tube(path, .0036, a, bar, HEAD, 8); q.tube(path + [.010, -.012, 0], .0028, a, bar, HEAD, 7)
        for i in (8, 20, 31): q.tube(np.stack([path[i], path[i] + [.004, -.012, .002], path[i] + [.004, -.026, .003]]), .0030, a, bar, HEAD, 6)
        def drop(p): d = smooth(1.60, 1.47, p[:, 2]); return {'Bip01 Head': 1 - d, 'Bip01 Spine2': d}
        ribbed(q, [(.072, .142, 1.612), (.098, .176, 1.590), (.118, .205, 1.545), (.128, .222, 1.490), (.132, .222, 1.445), (.146, .200, 1.418)], .0115, .0026, .0100, a, hose, drop, 10)
    both(h, fittings); return [h, eyes], a, la

def lamp(name, atlas, strength):
    """Glass that shines in its own colour."""
    m = surface(name, atlas); t = m.node_tree; b = t.nodes['Principled BSDF']; x = next(n for n in t.nodes if n.type == 'TEX_IMAGE' and n.image.name.endswith('colour')); t.links.new(x.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = strength; return m

def everything():
    body, a = suit(); head, h, l = helmet(); return body + head, {'steel': surface('mark1_steel', a), 'helm': surface('mark1_helmet', h), 'lens': lamp('mark1_lens', l, 1.4)}
if __name__ == '__main__':
    from stage import *
    clear(); pieces, m = everything(); print({p.name: sum(len(f) - 2 for f in p.f) for p in pieces}); studio(); man = Person('man'); poses = ('stand', 'walk1', 'sit', 'arms', 'walk2')
    for i, pose in enumerate(poses):
        w = man.world(pose)
        for p in pieces: wear(p, man, w, m, (i * -1.5, 0, 0))
    out = f'{HERE}/out/p_'; V = {'row': ((-3.0, 0, .95), (.3, 10, 1.6), 50, (2000, 900)), 'front': ((0, 0, .95), (.0, 3.6, 1.3), 58, (800, 1250)), 'three': ((0, 0, .95), (2.3, 2.8, 1.3), 58, (800, 1250)), 'side': ((0, 0, .95), (3.6, .1, 1.2), 58, (800, 1250)), 'back': ((0, 0, .95), (.9, -3.5, 1.4), 58, (800, 1250)), 'head': ((0, .02, 1.70), (-.45, 1.25, 1.74), 62, (1200, 1000)), 'headside': ((0, .02, 1.68), (1.25, .35, 1.75), 60, (1200, 1000)), 'chest': ((0, 0, 1.32), (.8, 1.7, 1.45), 55, (1200, 1000)), 'sit': ((-3.0, .2, .8), (-2.4, 2.8, 1.4), 60, (1000, 1000)), 'arms': ((-4.5, 0, 1.4), (-3.6, 2.6, 1.5), 60, (1000, 1000))}
    only = [q for q in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else []
    for n, v in V.items():
        if not only or n in only or 'round' in only and n in ('front', 'three', 'side', 'back'): shoot(out + n + '.jpg', *v)
    if not only or 'round' in only: sheet(out, ['front', 'three', 'side', 'back'])
