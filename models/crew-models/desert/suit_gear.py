"""The worn vault suit, part three: plate, straps, belt, pouches, bandage and boots."""
from suit_cloth import *

OLD_STEEL = dict(tone=srgb('a29d92'), dark=srgb('5d574d'), bright=srgb('e2ddd0'))
STRAP = dict(tone=srgb('574b3d'), dark=srgb('2f2820'), pale=srgb('857862'))
POUCH = dict(tone=srgb('3d342a'), dark=srgb('17130f'), pale=srgb('83745a'))
GREY = dict(tone=srgb('8d867a'), dark=srgb('4a443b'), pale=srgb('c9c1b1'))
PADDING = dict(tone=srgb('4b4034'), dark=srgb('1e1914'), pale=srgb('8b7b62'))

# ---- the charts ----
def dusty(c, much, seed): c.colour[:] = mix(c.colour, np.broadcast_to(DUST, c.colour.shape), np.clip(much * (.8 + .22 * fbm(c.shape, .03 / c.px, seed, 4)), 0, .7)); c.rough[:] = np.clip(c.rough + .25 * much, 0, 1); c.metal *= np.clip(1 - much, 0, 1)
def hammered(c):
    """The shoulder plate: beaten by hand, dented, scored to the bright metal, brown where the wet stood."""
    px, sh = c.px, c.shape; u, w = 2 * c.x / c.wide - 1, 2 * c.y / c.high - 1; c.height += .0011 * noise(sh, .022 / px, c.seed) + .0010 * noise(sh, .06 / px, c.seed + 1)
    for du, dw, size, turn, deep in ((.25, .38, .15, .5, .0042), (-.35, .15, .12, 2., .0030), (.55, -.2, .13, 1., .0036), (.05, .66, .11, 2.6, .0028), (-.1, -.5, .14, .2, .0034)): a, b = (u - du) * np.cos(turn) + (w - dw) * np.sin(turn), (w - dw) * np.cos(turn) - (u - du) * np.sin(turn); d = np.hypot(a, b * 2.1) / size; c.height -= deep * np.exp(-d ** 2)
    c.height -= .0010 * scratches(sh, px, c.seed + 5, 46, .11, .0011, 24); steel(c, c.seed + 9, OLD_STEEL, wear=1.5, dirt=.75, metal=.70); edge = np.minimum(np.minimum(c.x, c.wide - c.x), np.minimum(c.y, c.high - c.y)); dusty(c, .10 + .35 * smooth(.02, .0, edge), c.seed + 20)
    c.colour[:] = mix(c.colour, np.broadcast_to(srgb('3a2a1c'), c.colour.shape), .6 * smooth(.012, .002, edge)); c.rough[:] = np.clip(c.rough, .34, 1)
def sewn_leather(c, look, seed, dust=.15, inset=.007, step=.0065, shine=.25, tone='a8966e', edges='lrtb'):
    m = [stitches(c, at, step, step * .62, .0010, along=along, seed=seed + i, tone=None) for i, (key, at, along) in enumerate((('l', inset, 'v'), ('r', c.wide - inset, 'v'), ('t', inset, 'u'), ('b', c.high - inset, 'u'))) if key in edges]
    leather(c, **look, seed=seed, shine=shine, crack=1.3); edge_wear(c, look['pale'], both='t' not in edges); [sinew(c, *q, tone=srgb(tone)) for q in m]; dusty(c, dust, seed + 70)
def edge_wear(c, tone, both=True):
    d = np.minimum(c.x, c.wide - c.x) if both else np.minimum(np.minimum(c.x, c.wide - c.x), np.minimum(c.y, c.high - c.y)); n = noise(c.shape, .006 / c.px, c.seed + 91); c.colour[:] = mix(c.colour, np.broadcast_to(tone, c.colour.shape), smooth(.0035, .0005, d + .0011 * n) * .75); c.height -= .0010 * smooth(.003, 0, d)
def flap_leather(c):
    """Pale raw leather, smeared and scorched, with a bead sewn round it."""
    d = np.minimum(np.minimum(c.x, c.wide - c.x), np.minimum(c.y, c.high - c.y)); c.height += .0022 * smooth(.0085, .0070, d) - .0012 * np.exp(-((d - .0095) / .0014) ** 2) + .0016 * noise(c.shape, .035 / c.px, c.seed); hide(c, **GREY, seed=c.seed, worn=1.2, dirt=.25); smear = smooth(.35, 1.5, fbm(c.shape, .030 / c.px, c.seed + 3, 5, angle=35, stretch=2.2)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('2b2620'), c.colour.shape), smear * .72); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('3a332a'), c.colour.shape), .7 * smooth(.0085, .0070, d)); dusty(c, .12, c.seed + 9)
def strap_leather(c):
    """Harness leather: thick, dry, its grain drawn out lengthwise, with buckle holes."""
    grainy = noise(c.shape, .0014 / c.px, c.seed + 1, 90, 5); c.height += .00022 * grainy + .0004 * noise(c.shape, .010 / c.px, c.seed + 2, 90, 2); sewn_leather(c, STRAP, c.seed, .22, .0050, .0060, .15, edges='lr'); c.colour *= (1 + .10 * grainy)[..., None]; c.rough[:] = np.maximum(c.rough, .74)
def bandage_linen(c):
    """Strips of linen wound over each other, soaked and dried again and again."""
    lap = c.y / c.high * 10 + c.x / c.wide + .07 * noise(c.shape, .05 / c.px, c.seed, 0, 3); q = lap - np.floor(lap); px = c.px; edge = np.exp(-(q / .05) ** 2) + np.exp(-((q - 1) / .05) ** 2); c.height += .0026 * q ** 1.4 + .0012 * folds(c.shape, .012 / px, c.seed + 1, -8, .8) - .0008 * np.exp(-(q / .06) ** 2)
    weave = np.sin(2 * np.pi * c.x / (2.6 * px)) * np.sin(2 * np.pi * c.y / (2.6 * px)); c.height += .00010 * weave; big, mid = fbm(c.shape, .07 / px, c.seed + 5, 4), fbm(c.shape, .014 / px, c.seed + 6, 5); deep = np.clip(c.hollow(.004), -2, 2)
    col = np.broadcast_to(srgb('9a8a72'), (*c.shape, 3)) * (1 + .12 * noise(c.shape, 1.6, c.seed + 7) * .5 + .08 * mid)[..., None]; col = mix(col, np.broadcast_to(srgb('5c4c3a'), col.shape), np.clip(.40 + .22 * big + .25 * mid + .35 * np.clip(deep, 0, 1), 0, .9)); blood = smooth(-.05, 1.25, fbm(c.shape, .045 / px, c.seed + 11, 5) + .5 * smooth(.35, .0, c.y / c.high)); col = mix(col, np.broadcast_to(srgb('54201a'), col.shape), blood * .78); col = mix(col, np.broadcast_to(srgb('241a14'), col.shape), .7 * smooth(.10, .0, q))
    c.colour[:] = np.clip(col, .004, .8); c.rough[:] = .93
def pouch_leather(c):
    """Round the body of a pouch: sewn at the bottom and the sides, scuffed below."""
    c.height += .0018 * noise(c.shape, .03 / c.px, c.seed); sewn_leather(c, POUCH, c.seed, .16, .008, .0055, .35, edges='b')
def pouch_flap(c):
    d = np.minimum(np.minimum(c.x, c.wide - c.x), c.high - c.y); c.height += .0016 * smooth(.0055, .0045, d) + .0012 * noise(c.shape, .022 / c.px, c.seed); groove(c, d - .0072, .0011, .0007); m = stitches(c, c.high - .011, .0050, .0033, .0009, along='u', seed=c.seed); leather(c, **POUCH, seed=c.seed, shine=.45, crack=1.6); sinew(c, *m, tone=srgb('8d7d5d')); rubbed = smooth(.007, .001, d + .002 * noise(c.shape, .006 / c.px, c.seed + 3)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('94825f'), c.colour.shape), rubbed * .55); dusty(c, .14, c.seed + 8)
def belt_leather(c): groove(c, c.y * 0 + np.abs(c.x - c.wide / 2) - c.wide * .28, .0012, .0010); sewn_leather(c, POUCH, c.seed, .14, .0052, .0060, .35, edges='lr')
def boot_leather(c, P):
    Y, Z = map_of(c, P[..., 1]), map_of(c, P[..., 2]); c.height += .0050 * smooth(.030, .028, Z); groove(c, Z - .033, .0018, .0025); [groove(c, np.where((Z > .034) & (Z < .12), Y - at, 9), .0050, .0018) for at in (.052, .066, .082)]; c.height += .0042 * folds(c.shape, .030 / c.px, c.seed + 3, 8, 1.1) * np.exp(-((Z - .165) / .045) ** 2) + .0016 * noise(c.shape, .05 / c.px, c.seed + 4); c.height += .0026 * (smooth(.012, .010, np.abs(Z - .372)) + smooth(.011, .009, np.abs(Z - .235))); m = stitches(c, np.interp(c.y, [0, c.high], [0, 0]) + .012, along='u', seed=c.seed); leather(c, srgb('3a3028'), srgb('1f1914'), srgb('5e5040'), c.seed, .2, 1.); sinew(c, *m, tone=srgb('85775a')); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('191613'), c.colour.shape), .8 * smooth(.034, .030, Z)); dusty(c, .10 + .38 * smooth(.12, .02, Z), c.seed + 5)
def bright_bar(c):
    """Wire and buckles, rubbed bright all over, with brown only where the wet stood."""
    worn, fine = fbm(c.shape, .016 / c.px, c.seed, 4), noise(c.shape, .0025 / c.px, c.seed + 5, 90, 6); c.height += .0002 * worn; c.colour[:] = mix(np.broadcast_to(srgb('a5a199'), (*c.shape, 3)) * (1 + .06 * fine + .06 * worn)[..., None], np.broadcast_to(srgb('4a3a2a'), (*c.shape, 3)), .75 * smooth(.7, 1.8, worn)); c.metal[:] = .95 - .6 * smooth(.7, 1.8, worn); c.rough[:] = .42 + .22 * smooth(.2, 1.6, worn)
def shell_chart(c): c.height += .0004 * noise(c.shape, .004 / c.px, c.seed); v = c.y / c.high; case = smooth(.32, .30, v); col = mix(np.broadcast_to(srgb('4c5424'), (*c.shape, 3)).copy(), np.broadcast_to(srgb('b08a45'), (*c.shape, 3)), case); c.height -= .0008 * np.exp(-((v - .31) / .02) ** 2); c.colour[:] = col * (1 + .12 * fbm(c.shape, .008 / c.px, c.seed + 1, 4))[..., None]; c.rough[:] = .55 - .15 * case; c.metal[:] = .9 * case; dusty(c, .15, c.seed + 2)

# The shaft is cut to the leg, and the foot is the same for both.
SHAFT = {'man': [(.415, .010, .186, -.107, .084), (.38, .010, .185, -.108, .082), (.30, .013, .181, -.106, .075), (.22, .021, .165, -.092, .066), (.165, .028, .157, -.088, .066), (.135, .031, .158, -.094, .072)], 'woman': [(.415, .012, .163, -.092, .076), (.38, .013, .162, -.096, .071), (.30, .019, .155, -.097, .062), (.22, .027, .143, -.092, .058), (.165, .030, .144, -.092, .062), (.135, .031, .150, -.096, .070)]}
FOOT = [ (.105, .030, .166, -.106, .100), (.080, .026, .172, -.110, .146), (.055, .023, .177, -.113, .180), (.030, .021, .180, -.115, .197), (.001, .022, .179, -.114, .196)]
def boot(t, s, who='man'): z = .410 - .409 * t ** .85; BOOT = SHAFT[who] + FOOT; phi = np.radians(-90 + 360 * s); a, b, k, f = np.moveaxis(curve(BOOT, z), -1, 0); ox, oy = oval(phi, 2.7); y = (f + k) / 2 + (f - k) / 2 * oy; x = (a + b) / 2 + (b - a) / 2 * ox * (1 - .16 * smooth(.10, .19, y) - .10 * np.exp(-((y - .0) / .05) ** 2) * smooth(.09, .03, z)); return np.stack([x, y, z], -1)
def boot_weights(p): r = p[:, 0] > 0; toe = smooth(.095, .150, p[:, 1]) * smooth(.14, .09, p[:, 2]); shaft = smooth(.09, .17, p[:, 2]); return {f'Bip01 {S} {b}': k * side for S, side in (('R', r * 1.), ('L', 1. - r)) for b, k in (('Foot', (1 - toe) * (1 - shaft)), ('Toe0', toe * (1 - shaft)), ('Calf', shaft))}

def gear_charts():
    a = Atlas(2048 // K); k = {}
    t, s = np.meshgrid(np.linspace(0, 1, 70), np.linspace(0, 1, 80), indexing='ij'); B = boot(t, s)
    for i, (name, high, wide, px, draw) in sorted(enumerate((('plate', .30, .30, .00036, hammered), ('pad', .32, .32, .0005, lambda c: (c.__setattr__('height', c.height + .0020 * noise(c.shape, .04 / c.px, 3)), sewn_leather(c, PADDING, 33, .22, .010, .0075, .2))), ('strap', .36, .048, .00036, strap_leather), ('belt', .36, .058, .00040, belt_leather), ('bandage', .34, .34, .00050, bandage_linen), ('flap', .135, .125, .00030, flap_leather),
            ('pouch', .09, .22, .00050, pouch_leather), ('pouch_flap', .10, .075, .00032, pouch_flap), ('boot', .43, .62, .00105, lambda c: boot_leather(c, B)), ('bar', .16, .040, .0004, bright_bar), ('shell', .070, .066, .00045, shell_chart))), key=lambda row: -row[1][1] / row[1][3]): c = Chart(high, wide, px * K, 1000 + i * 57); draw(c); k[name] = a.put(c)
    return a, k

# ---- cut and set ----
def facing(P, middle): return ((P - middle) * grid_normals(P)).sum() < 0
def stud(p, a, k, at, out, r, weights, high=.5): out = np.array(out, float) / np.linalg.norm(out); at = np.array(at, float); p.turned(at - out * r * .3, at + out * r * high, [(0, r), (.35, r), (.7, r * .82), (.92, r * .45), (1, 0)], a, k['bar'], as_one(weights, at), 14)
def rolled_wire(p, a, k, points, r, weights, n=80, closed=False): path = spline(np.r_[points, points[:1]] if closed else points, n)[0]; p.tube(path, r, a, k['bar'], weights, 8, along=.16, caps=not closed)
def buckle(p, a, k, at, across, up, out, wide, high, weights, r=.0042):
    """A square frame with round corners and one pin."""
    q = np.linspace(0, 2 * np.pi, 49); c, s = np.sign(np.cos(q)) * np.abs(np.cos(q)) ** .32, np.sign(np.sin(q)) * np.abs(np.sin(q)) ** .32; at, across, up, out = (np.array(v, float) for v in (at, across, up, out)); w = as_one(weights, at)
    path = at + across * (c * wide / 2)[:, None] + up * (s * high / 2)[:, None] + out * (.003 - .004 * (c * 1.) ** 2)[:, None]; p.tube(path, r, a, k['bar'], w, 8, along=.16, caps=False); p.tube(spline([at + up * high / 2 + out * .004, at + out * .0085, at - up * high * .52 + out * .006], 8)[0], r * .72, a, k['bar'], w, 7, along=.16)

def dome(u, w, off=0., low=60., side=80., point=.34):
    """The form of the plate. u goes from the neck to beyond the arm, w from the front to the back, both from -1 to 1."""
    pole, over, behind = np.array([.14, 0, .990]), np.array([.990, 0, -.14]), np.array([0, -1., 0]); a = np.radians(-38 + (low + 38) * (u + 1) / 2); b = np.radians(side * w * (1 - point * np.maximum(u, 0) ** 2.2 - .08 * np.maximum(-u, 0) ** 2)); flare = .040 * smooth(.30, 1, u) ** 1.4; ridge_ = .0040 * np.exp(-((u + .62) / .10) ** 2) + .0050 * np.exp(-(w / .20) ** 2) * smooth(-.5, .1, u)
    v = pole * (np.cos(a) * np.cos(b))[..., None] * (.112 + off) + over * (np.sin(a) * np.cos(b))[..., None] * (.172 + off) + behind * np.sin(b)[..., None] * (.140 + off); n = v / np.linalg.norm(v, axis=-1, keepdims=True); return np.array([.178, -.046, 1.466]) + v + n * ridge_[..., None] + over * flare[..., None] + pole * (.014 * smooth(.45, 1, u))[..., None]
def plate_weights(p): n = np.ones(len(p)); return {'Bip01 L Clavicle': .60 * n, 'Bip01 LUpArmTwistBone': .12 * n, 'Bip01 Spine2': .28 * n}
def pad_weights(p): x = -p[:, 0]; arm = .24 + .36 * smooth(.20, .32, x); return {'Bip01 L Clavicle': .90 - arm, 'Bip01 LUpArmTwistBone': arm, 'Bip01 Spine2': .10 + 0 * x}
def shoulder(who, p, a, k):
    """Steel over leather over the left shoulder. It is drawn on the right and turned over."""
    left = np.array([-1, 1, 1]); shift = np.array([0, 0, 0.]) if who is Man else np.array([-.012, .004, -.016])
    def layer(chart, n, m, weights, thick, **form):
        u, w = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); P = (dome(u, w, **form) + shift) * left; middle = (np.array([.172, -.04, 1.42]) + shift) * left; flip = facing(P, middle); c = k[chart]; H = sample(c.kept_height, (w * .5 + .5) * (c.shape[0] - 1), (u * .5 + .5) * (c.shape[1] - 1)) if chart == 'plate' else 0 * u; P = P + grid_normals(P, flip) * H[..., None]
        class Turned: pass
        t = Turned(); t.c = c; p.sheet(P, a, t, weights, flip=flip, rolled=('top', 'bottom', 'left', 'right'), thick=thick); return P
    edge = lambda P: np.r_[P[:, 0], P[-1, 1:], P[-2::-1, -1], P[0, -2:0:-1]]
    P = layer('plate', 40, 40, plate_weights, .0045); rim_ = edge(P); p.tube(spline(np.r_[rim_, rim_[:1]], 150)[0], .0066, a, k['bar'], plate_weights, 9, along=.16, caps=False)
    Q = layer('pad', 30, 34, pad_weights, .007, off=-.0100, low=78., side=97., point=.12); rim_ = edge(Q); p.tube(spline(np.r_[rim_, rim_[:1]], 120)[0], .0046, a, k['strap'], pad_weights, 8, along=.36, caps=False)
    for u, w in ((-.80, -.62), (-.80, 0.), (-.80, .62), (.05, .86), (.05, -.86), (.62, .60), (.62, -.60)): at, up = ((dome(np.array(u), np.array(w), off=o) + shift) * left for o in (0., .01)); stud(p, a, k, at, up - at, .0062, plate_weights, .65)

def back_flap(who, p, a, k):
    """Raw leather hangs from under the plate onto the shoulder blade; the strap is sewn to it."""
    n, m = 22, 20; t, s = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); q = who.trunk_scale; round_ = .016 * np.abs(2 * s - 1) ** 5; x = (-.182 + .122 * s + .010 * t) * q; z = 1.515 - (.150 - round_ + .010 * s) * t; P = on_back(who, x, z, .020 + .004 * np.sin(np.pi * s) - .005 * t + .010 * smooth(1.45, 1.51, z)); P = P + np.array([0, -1, 0]) * (.0018 * noise((n, m), 6, 5))[..., None]
    w = lambda v: {b: (.45 * suit_weights(v).get(b, 0) + {'Bip01 Spine2': .35, 'Bip01 L Clavicle': .20}.get(b, 0)) for b in suit_weights(v)}; p.sheet(P, a, k['flap'], w, flip=facing(P, np.array([-.1, 0, 1.42])), rolled=('top', 'bottom', 'left', 'right'), thick=.0045); at = P[12, 13]; stud(p, a, k, at, (0, -1, .05), .0085, suit_weights, .45); return P, w

def straps(who, p, a, k):
    q = who.trunk_scale; z = np.linspace(1.382, 1.052, 40); x = (-.114 + .062 * smooth(1.40, 1.05, z)) * q; path = on_back(who, x, z, .0165 - .004 * smooth(1.2, 1.1, z) - .0190 * smooth(1.346, 1.368, z)); out = np.tile([0, -1., 0], (40, 1)) + np.stack([x * 1.5, 0 * x, 0 * x], -1); strap(p, path, out, .046, .0048, a, k['strap'], suit_weights)
    # The buckle, and the tongue that has gone through it and hangs over the strap below.
    i = 20; down = path[i + 2] - path[i - 2]; down /= np.linalg.norm(down); o = np.array([0, -1., 0]) - down * -down[1]; o /= np.linalg.norm(o); across = np.cross(o, down); buckle(p, a, k, path[i] + o * .008, across, -down, o, .062, .058, suit_weights)
    n = 14; t, s = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, 9), indexing='ij'); cut = 1 - .30 * np.abs(s) ** 2.5; P = path[i] - down * .022 + down * (t * .088 * cut)[..., None] + across * (s * .021)[..., None] + o * (.0095 + .0035 * np.sin(np.pi * np.clip(t * 1.3, 0, 1)))[..., None]; p.sheet(P, a, k['strap'], as_one(suit_weights, path[i]), flip=facing(P, path[i] - o), rolled=('bottom', 'left', 'right'), thick=.0042, v=(0, .24))
    for f in (.62, .80): stud(p, a, k, path[i] + down * (.088 * f - .022) + o * .0125, o, .0032, suit_weights, .2)
    # The other one goes over the right shoulder and across the breast.
    points = [(-.075, 1.462, -1), (-.030, 1.482, -1), (.030, 1.512, -1), (.078, 1.540, -1), (.100, 1.553, 0), (.106, 1.525, 1), (.092, 1.455, 1), (.030, 1.350, 1), (-.060, 1.225, 1), (-.125, 1.120, 1), (-.140, 1.060, 1)]; c = np.array([on_back(who, px * q, pz, .0145) if f < 0 else who.trunk.at(np.array(px * q), np.array(pz), f, .0125) for px, pz, f in points]); c[:, 2] += np.where((np.abs(c[:, 0]) > .06) & (c[:, 2] > 1.50), .010, 0); c[:, 1] -= [(.008 if f < 0 and pz > 1.50 else 0) for _, pz, f in points]; path, _ = spline(c, 84); up = smooth(1.47, 1.54, path[:, 2])[:, None]; out = np.stack([path[:, 0] * .6, path[:, 1] - .01, 0 * path[:, 0]], -1) * (1 - .75 * up) + np.array([0, 0, .12]) * up; strap(p, path, out, .036, .0044, a, k['strap'], suit_weights)

def pouch(p, a, k, at, out, wide, high, deep, weights, lid=.62):
    """A stuffed box of leather with a lid over it and a stud on the lid."""
    out = np.array(out, float); out[2] = 0; out /= np.linalg.norm(out); side = np.cross([0, 0, 1.], out); up = np.array([0, 0, 1.]) + out * .06; w = as_one(weights, at); e = lambda v, n: np.sign(v) * np.abs(v) ** n
    T, S = np.meshgrid(np.linspace(0, 1, 15), np.linspace(0, 1, 33), indexing='ij'); phi, el = 2 * np.pi * S, np.pi * (T - .5); full = 1 + .07 * T; P = at + side * (e(np.cos(el), .30) * e(np.cos(phi), .34) * wide / 2 * full)[..., None] + out * (e(np.cos(el), .30) * e(np.sin(phi), .34) * deep / 2 * full)[..., None] - up * (e(np.sin(el), .30) * high / 2)[..., None]; p.sheet(P, a, k['pouch'], w, flip=facing(P, at))
    way = spline([(-deep * .50, 0, high * .50), (0, 0, high * .545), (deep * .46, 0, high * .52), (deep * .60, 0, high * .36), (deep * .62, 0, high * (.5 - lid * .7)), (deep * .60, 0, high * (.5 - lid))], 16)[0]; T, S = np.meshgrid(np.linspace(0, 1, 16), np.linspace(-1, 1, 15), indexing='ij'); short = 1 - .22 * np.abs(S) ** 4; far, tall = (np.interp(T * short, np.linspace(0, 1, 16), way[:, i]) for i in (0, 2)); P = at + side * (S * wide * .545)[..., None] + out * (far + .0030 - .0050 * np.abs(S) ** 5)[..., None] + up * tall[..., None]; p.sheet(P, a, k['pouch_flap'], w, flip=facing(P, at - up * high * .3), rolled=('bottom', 'left', 'right'), thick=.0040); at_ = P[12, 7]; stud(p, a, k, at_, out, .0060, lambda v: {b: np.full(len(v), x) for b, x in w(v).items()}, .6)

def belt(who, p, a, k):
    hips = Trunk(who.legs.hips); q = np.linspace(np.pi / 2, np.pi / 2 - 2 * np.pi, 97); z = 1.043 - .004 * np.sin(q); w = lambda v: hip_weights(np.stack([v[:, 0], v[:, 1], np.maximum(v[:, 2], 1.02)], -1)); lift = .0075; path = hips.ring(q, z, lift); strap(p, path, (hips.ring(q, z, .06) - hips.ring(q, z, 0)) / .06 + [0, 0, .28], .056, .0052, a, k['belt'], w)
    wide = hips.ring(np.array(0.), np.array(1.04), 0)[0]
    def on(x, front, depth): f = np.arccos(np.clip(np.abs(x) / wide, 0, 1) ** (hips.n / 2)); f = np.pi - f if x < 0 else f; f = f if front > 0 else -f; at = hips.ring(np.array(f), np.array(1.036), lift + .006 + depth / 2); return at, hips.ring(np.array(f), np.array(1.036), .1) - hips.ring(np.array(f), np.array(1.036), .09)
    for x, front, wd, hg, dp in ((-.108, -1, .054, .078, .032), (-.050, -1, .054, .074, .030), (.044, -1, .050, .072, .028), (.103, -1, .060, .086, .036), (.105, 1, .058, .082, .032), (-.100, 1, .058, .080, .032)): at, out = on(x, front, dp); pouch(p, a, k, at - [0, 0, .010], out, wd, hg, dp, w)
    for i, x in enumerate((-.166, -.158, -.143)): at, out = on(x * wide / .168, -1, .014); at[2] = 1.034; ww = as_one(w, at); out = out / np.linalg.norm(out); p.turned(at - [0, 0, .034], at + [0, 0, .036], [(0, .0105), (.04, .0118), (.10, .0118), (.13, .0106), (.95, .0106), (1, .0085)], a, k['shell'], ww, 14); p.turned(at + [0, 0, .036], at + [0, 0, .037], [(0, .0085), (1, 0)], a, k['shell'], ww, 14); p.turned(at - [0, 0, .015], at + [0, 0, .013], [(0, .0135), (1, .0135)], a, k['belt'], ww, 14)
    # A keeper of steel at the back, a buckle in front.
    at, out = on(-.003, -1, 0.); buckle(p, a, k, at + [0, -.002, .007], (1, 0, 0), (0, 0, 1), out / np.linalg.norm(out), .030, .066, w, .0034); at, out = on(.0, 1, 0.); buckle(p, a, k, at + [0, .003, .007], (1, 0, 0), (0, 0, 1), out / np.linalg.norm(out), .066, .068, w, .0046)

def bandage(who, p, a, k):
    rows, cols = 96, 44; t, s = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); along = 1.30 + .62 * t; lap = t * 10 + s; q = lap - np.floor(lap); P = round_arm(who.forearm, along, np.pi * 2 * s, .0022 * smooth(0, .05, t) + .0016 * q ** 1.4 + .0008 * np.sin(s * 19 + t * 31)); P[:, -1] = P[:, 0]; p.sheet(P, a, k['bandage'], suit_weights, flip=facing(P, P.mean(1, keepdims=True)), rolled=('top', 'bottom'), thick=.003)
    # The end of the strip has come loose.
    top = round_arm(who.forearm, np.array(1.36), np.array(2.3), .006); way = spline([top, top + [.004, -.014, -.020], top + [-.004, -.020, -.055], top + [.006, -.016, -.088]], 12)[0]; n = np.linspace(-1, 1, 5); P = way[:, None] + np.array([.010, .004, 0]) * n[None, :, None]; p.sheet(P, a, k['bandage'], as_one(suit_weights, top), u=(.2, .28), v=(.4, .7), rolled=())

def boots(who, p, a, k):
    t, s = np.meshgrid(np.linspace(0, 1, 54), np.linspace(0, 1, 60), indexing='ij'); B = boot(t, s, who.name); flip = facing(B, B.mean((0, 1)))
    for side in (1, -1): p.sheet(B * [side, 1, 1], a, k['boot'], boot_weights, flip=flip ^ (side < 0), rolled=('top',), thick=.004); sole = np.stack([B[-1] * [side, 1, 1], np.repeat((B[-1].mean(0) * [side, 1, 1])[None], 60, 0)]); p.sheet(sole, a, k['boot'], boot_weights, flip=facing(sole, np.array([.1 * side, 0, .1])), v=(.97, .99))

def things(who, a, k):
    who.trunk_scale = 1. if who is Man else .86; plate = k['plate']
    if not hasattr(plate, 'kept_height'): c = Chart(.30, .30, .003, 1000); hammered(c); plate.kept_height = blur(c.height, 1.)
    out = []
    for name, make in (('pad', (shoulder, back_flap)), ('straps', (straps,)), ('belt', (belt,)), ('bandage', (bandage,))):
        p = Piece(f'{who.name}_{name}', 'gear'); [f(who, p, a, k) for f in make]; out.append(p)
    p = Piece(f'{who.name}_boots', 'gear'); boots(who, p, a, k); return out + [p]
