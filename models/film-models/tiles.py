"""Surfaces that repeat without a seam, drawn from numbers: rock, dressed stone, trodden earth and old wood."""
from kit import *


def spots(n, across, seed, wide=1., high=1.):
    """Smooth noise of spread 1 that repeats; across is how many spots lie side by side."""
    a = np.random.default_rng(seed).standard_normal((n, n)); fy, fx = np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n
    k = np.exp(-((fx * wide) ** 2 + (fy * high) ** 2) / (2 * (across * .55) ** 2)); b = np.fft.irfft2(np.fft.rfft2(a) * k, s=(n, n)); b -= b.mean(); return b / b.std()


def layers(n, across, seed, octaves=6, gain=.55, **k): return sum(spots(n, across * 2 ** i, seed + i, **k) * gain ** i for i in range(octaves) if across * 2 ** i < n * .7) / sum(gain ** (2 * i) for i in range(octaves)) ** .5


def soften(a, px):
    n = a.shape[0]; f = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.rfftfreq(n)[None] ** 2; return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * np.pi ** 2 * px ** 2 * f), s=a.shape)


def shards(n, count, seed, x=None, y=None):
    """Scattered points that repeat: nearest and second nearest distance, a number per piece, and the way to its middle."""
    r = np.random.default_rng(seed); jx, jy, num = r.random((count, count)), r.random((count, count)), r.random((count, count))
    if x is None: y, x = np.mgrid[:n, :n] / n
    x, y = x * count, y * count; i, j = np.floor(x).astype(int), np.floor(y).astype(int); a = np.full((n, n), 9.); b = a.copy(); who, dx, dy = a * 0, a * 0, a * 0
    for v in (-1, 0, 1):
        for u in (-1, 0, 1):
            p, q = (i + u) % count, (j + v) % count; ex, ey = i + u + jx[q, p] - x, j + v + jy[q, p] - y; d = np.hypot(ex, ey); near = d < a
            b = np.where(near, a, np.minimum(b, d)); who, dx, dy = np.where(near, num[q, p], who), np.where(near, ex, dx), np.where(near, ey, dy); a = np.minimum(a, d)
    return a, b, who, dx, dy


def mix(a, b, t): return a + (b - a) * np.clip(t, 0, 1)[..., None]


def picture(name, a, data):
    n = a.shape[0]; pic = bpy.data.images.new(name, n, n, alpha=a.shape[2] == 4, is_data=data); a = np.clip(a, 0, 1)
    if not data: a = np.concatenate([np.where(a[..., :3] < .0031308, a[..., :3] * 12.92, 1.055 * np.maximum(a[..., :3], 1e-9) ** (1 / 2.4) - .055), a[..., 3:]], 2)
    full = np.ones((n, n, 4), np.float32); full[..., :a.shape[2]] = a; pic.pixels.foreach_set(full[::-1].ravel()); pic.filepath_raw = os.path.join(WORK, name + '.png'); pic.file_format = 'PNG'; pic.save(); pic.pack(); return pic


BRIGHT = 1.35          # the pictures are this much too light; the colour of each corner brings them back, so that lime can be paler than the rock


def tile(name, size, metres, height, colour, rough, metal=None, small=None, soft=None):
    """The three pictures of a repeating surface from its height in metres."""
    px = metres / size; gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px); gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * px)
    nrm = np.dstack([-gx, gy, np.ones_like(gx)]); q = size // (soft or size); nrm = nrm.reshape(size // q, q, size // q, q, 3).mean((1, 3)); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    open_ = np.ones_like(height)
    for s, k in ((.004, 45), (.012, 18), (.04, 7)): open_ *= 1 - np.clip((soften(height, s / px) - height) * k, 0, .45)
    orm = np.dstack([open_, np.clip(rough, .05, 1), np.zeros_like(height) if metal is None else metal]); k = size // (small or size // 2); orm = orm.reshape(size // k, k, size // k, k, 3).mean((1, 3))
    return pictured(name, dict(colour=picture(name + '_colour', np.minimum(colour * BRIGHT, .95) * (.55 + .45 * open_[..., None]), False), normal=picture(name + '_normal', nrm * .5 + .5, True), orm=picture(name + '_orm', orm, True)))


def rock_tile(name='cliff', n=2048, metres=3.):
    """Bedded rock that has broken along flat faces: ledges, chipped facets, a few long cracks, grit."""
    y, x = np.mgrid[:n, :n] / n; w1, w2 = layers(n, 2, 1, 3), layers(n, 2, 21, 3); wx, wy = (x + .012 * w1) % 1, (y + .014 * w2) % 1; h, tone = np.zeros((n, n)), np.zeros((n, n))
    for rows, deep, seed, bend in ((7, .020, 4, .20), (23, .0055, 5, .30)):
        bed = wy * rows + bend * layers(n, 3, 41 + seed, 4, wide=.5); k = np.floor(bed).astype(int) % rows; f = bed - np.floor(bed); per = np.random.default_rng(seed).random(rows); ledge = np.clip(f / .86, 0, 1) - step(.86, 1., f); h += deep * ledge * (.3 + per[k]); tone += (per[k] - .5) * .45
    for count, deep, seed, tall in ((8, .024, 5, 1.), (21, .0100, 6, 1.), (52, .0040, 7, 1.), (120, .0016, 8, 1.)):          # planes leaning every way; only their steps show
        a, b, who, dx, dy = shards(n, count, seed, wx, wy); g = who * 2 * np.pi * 7; plane = (who - .5) * .9 + (dx * np.cos(g) + dy * np.sin(g)) * 1.5; here = .25 + .75 * step(-.7, .7, spots(n, 4, seed + 60)); h += deep * plane * here; tone += (who - .5) * (.42 if count < 30 else .16) * here
    h = soften(h, 1.1); fine, grit = layers(n, 36, 81, 5, .62), layers(n, 260, 91, 3); h += .0022 * fine + .0006 * grit; crack = step(.022, .0, np.abs(layers(n, 3, 101, 4, .42))) * step(.35, 1.3, spots(n, 4, 111)); h -= .011 * crack
    hollow = soften(h, 22) - h; hollow /= hollow.std() * 2; near = soften(h, 5) - h; near /= near.std() * 2; big = layers(n, 3, 121, 5); c = np.ones((n, n, 3)) * srgb('8a7c69'); c = mix(c, np.array(srgb('5a4f43')), .42 + .62 * tone + .12 * fine); c = mix(c, np.array(srgb('97714a')), step(.3, 1.6, big + .3 * fine) * .45); c = mix(c, np.array(srgb('b8ab93')), step(.35, 1.5, -hollow) * .42 + step(.6, 1.8, -near) * .25); c = mix(c, np.array(srgb('2a231c')), step(.5, 1.9, hollow) * .42 + step(.8, 2., near) * .25 + crack * .55)
    stain = step(.4, 1.5, layers(n, 9, 141, 4, high=6.)); c = mix(c, np.array(srgb('4a3f33')), stain * .35); c = mix(c, np.array(srgb('7f7f60')), step(.9, 1.7, layers(n, 7, 131, 6, .7)) * .5); c *= (1 + .11 * grit + .08 * fine)[..., None]
    return tile(name, n, metres, h, c, .86 + .05 * grit - .07 * step(.2, 1.3, -hollow), small=1024)


def hewn_tile(name='hewn', n=1024, metres=1.3):
    a, b, who, dx, dy = shards(n, 34, 3); dent = -(.0030 * step(.85, .1, a) * (.3 + who)) + .0012 * (dx * np.cos(who * 40) + dy * np.sin(who * 40)); fine, grit = layers(n, 22, 5, 5), layers(n, 150, 8, 3); big = layers(n, 3, 9, 5); pit = shards(n, 90, 6)[0]; pits = step(.30, .12, pit) * step(.2, 1., spots(n, 9, 14))
    crack = step(.04, 0, np.abs(layers(n, 4, 31, 6, .6))) * step(.3, 1.1, spots(n, 4, 33)); h = dent + .0014 * fine + .0004 * grit - .0011 * pits - .005 * crack + .002 * big; hollow = soften(h, 10) - h; hollow /= hollow.std() * 2
    c = np.ones((n, n, 3)) * srgb('958871'); c = mix(c, np.array(srgb('5c5143')), .4 + .25 * big + .12 * fine); c = mix(c, np.array(srgb('b0a48b')), step(.2, 1.3, -hollow) * .5); c = mix(c, np.array(srgb('231c15')), step(.2, 1.5, hollow) * .6 + crack * .7 + pits * .22); c = mix(c, np.array(srgb('8a6a45')), step(.5, 1.6, layers(n, 4, 61, 5)) * .4); c *= (1 + .09 * grit)[..., None]
    return tile(name, n, metres, h, c, .86 + .05 * grit - .07 * step(.2, 1.3, -hollow))


def soil_tile(name='earth', n=1024, metres=1.6, few=(.72, .62), strewn=0.):
    fine, grit, big = layers(n, 18, 5, 6, .6), layers(n, 200, 8, 3), layers(n, 3, 9, 5); h = .006 * layers(n, 7, 12, 5) + .0016 * fine + .0006 * grit; tone = np.zeros((n, n)); stone = np.zeros((n, n))
    for count, deep, seed, few in ((22, .012, 3, few[0]), (55, .006, 4, few[1])): a, b, who, _, _ = shards(n, count, seed); s = step(.36, .20, a) * (who > few); h += deep * np.sqrt(np.clip(1 - (a / .36) ** 2, 0, 1)) * (who > few); stone = np.maximum(stone, s); tone += s * (who - few) * 2
    straw = step(.985, 1., 1 - np.abs(layers(n, 26, 55, 2, wide=.18) * .06)) * step(.7, 1.3, spots(n, 14, 58)); h += .0012 * straw
    for k in range(int(strewn)): lie_ = (dict(wide=.10), dict(high=.10))[k % 2]; more = step(.05, .0, np.abs(spots(n, 34, 155 + k, **lie_))) * step(.5, 1.2, spots(n, 9, 158 + k)); h += .0011 * more; straw = np.maximum(straw, more)
    c = np.ones((n, n, 3)) * srgb('5a4630'); c = mix(c, np.array(srgb('3a2c1d')), .4 + .3 * big + .15 * fine); c = mix(c, np.array(srgb('77624a')), .15 * grit + .1); c = mix(c, np.array(srgb('8f8370')) * (.6 + .5 * tone[..., None]), stone * .85); c = mix(c, np.array(srgb('a58c58')), straw * .6); return tile(name, n, metres, h, c, .93 + .03 * grit - stone * .08)


def timber_tile(name='timber', n=1024, metres=.8):
    """The grain runs up the picture."""
    long = dict(high=14.); a, b = layers(n, 9, 3, 5, .6, **long), layers(n, 60, 7, 4, .6, **long); big = layers(n, 3, 9, 4); split = step(.05, 0, np.abs(layers(n, 9, 21, 4, .5, high=22.))) * step(.1, .9, spots(n, 5, 25)); band = .5 + .5 * np.sin(a * 5 + b)
    cut = shards(n, 15, 12); facet = .0035 * ((cut[2] - .5) + cut[3] * .8); h = .0016 * band + .0007 * b - .0055 * split + facet; hollow = soften(h, 7) - h; hollow /= hollow.std() * 2
    c = np.ones((n, n, 3)) * srgb('87694a'); c = mix(c, np.array(srgb('4b3522')), .35 + .35 * band * .8 + .12 * b); c = mix(c, np.array(srgb('98876f')), step(.0, 1.4, big) * .4); c = mix(c, np.array(srgb('1a110a')), split * .9 + step(.3, 1.6, hollow) * .5); c = mix(c, np.array(srgb('b99a70')), step(.3, 1.5, -hollow) * .35); return tile(name, n, metres, h, c, .80 + .06 * b + split * .1)


def signs_picture(n=1024, tones=('7c351c', '54200f')):
    """What the tribe has painted on the rock in red earth and soot: hands, spirals, hunters, a herd, and a great toothed wheel."""
    y, x = np.mgrid[:n, :n] / n; y = 1 - y; p = np.stack([x.ravel() * 4, y.ravel() * 4, np.zeros(n * n)], 1).astype(np.float32); d = np.full(n * n, 9., np.float32); r = np.random.default_rng(6)
    def seg(a, b, w, v=None): return limb(p, (*a, 0), (*b, 0), w, v or w)
    def add(q):
        nonlocal d; d = np.minimum(d, q)
    # The four quarters: 0,0 wheel; 2,0 hands; 0,2 herd and hunters; 2,2 spirals and sun.
    q = p[:, :2] - vec(1, 1); rad, ang = length(q), np.arctan2(q[:, 1], q[:, 0]); add(np.abs(rad - .62) - .05); add(np.abs(rad - .36) - .022); teeth = np.abs(((ang / (2 * np.pi) * 12) % 1) - .5) / 12 * 2 * np.pi * rad; add(np.maximum(teeth - .075, np.abs(rad - .73) - .085))
    for i in range(9): a = i * 2 * np.pi / 9 + .3; add(np.abs(length(q - .485 * vec(math.cos(a), math.sin(a))) - .030) - .010)
    def figure(cx, cy, s, lean=0.):
        P = lambda a, b: (cx + s * (a + lean * b), cy + s * b); add(length(p[:, :2] - vec(*P(0, 1.02))) - .10 * s); add(seg(P(0, .9), P(0, .45), .055 * s, .04 * s)); add(seg(P(0, .45), P(-.16, 0), .035 * s)); add(seg(P(0, .45), P(.18, .02), .035 * s)); add(seg(P(0, .82), P(-.24, .62), .026 * s)); add(seg(P(0, .82), P(.28, .84), .026 * s)); add(seg(P(.30, .35), P(.26, 1.35), .013 * s))
    figure(.80, .82, .30); figure(1.20, .82, .30, .05); figure(1.0, .80, .36)
    for cx, cy, s, turn in ((2.45, .5, .30, .1), (3.05, .62, .27, -.2), (3.6, .45, .30, .05), (2.7, 1.35, .28, -.1), (3.35, 1.4, .31, .22)):
        P = lambda a, b: (cx + s * (a * math.cos(turn) - b * math.sin(turn)), cy + s * (a * math.sin(turn) + b * math.cos(turn))); add(seg(P(-.10, .1), P(.10, .1), .26 * s)); add(seg(P(0, -.15), P(0, .2), .25 * s, .3 * s))
        for a, b, c, e in ((-.24, .35, -.38, .98), (-.08, .42, -.12, 1.18), (.09, .42, .12, 1.14), (.24, .35, .36, .95), (.30, .02, .72, .42)): add(seg(P(a, b), P(c, e), .078 * s, .062 * s))
    def beast(cx, cy, s, way):
        P = lambda a, b: (cx + s * a * way, cy + s * b); add(seg(P(-.5, .52), P(.35, .58), .15 * s, .20 * s)); add(seg(P(.42, .66), P(.68, .92), .10 * s, .07 * s)); add(seg(P(.68, .92), P(.86, .82), .07 * s, .04 * s))
        for a, b in ((-.52, -.62), (-.40, -.34), (.30, .22), (.42, .50)): add(seg(P(a, .45), P(b, 0), .055 * s, .025 * s))
        for a, b, c, e in ((.68, .98, .50, 1.32), (.50, 1.32, .58, 1.62), (.72, .98, .84, 1.36), (.84, 1.36, .74, 1.66), (.60, 1.14, .38, 1.20)): add(seg(P(a, b), P(c, e), .024 * s))
    beast(.55, 2.85, .62, 1); beast(1.42, 3.05, .55, 1); beast(1.0, 2.15, .50, 1); figure(.28, 2.15, .42, .1); figure(1.70, 2.15, .40, -.1); figure(.25, 3.35, .32)
    for cx, cy, gap, turns, way in ((2.6, 2.65, .105, 4.2, 1), (3.5, 3.45, .09, 3.6, -1)): q = p[:, :2] - vec(cx, cy); rad, a = length(q), np.arctan2(q[:, 1] * way, q[:, 0]) / (2 * np.pi); k = np.round(rad / gap - a); add(np.where(rad < gap * turns, np.abs(rad - (k + a) * gap), 9) - .024)
    q = p[:, :2] - vec(3.45, 2.5); rad, ang = length(q), np.arctan2(q[:, 1], q[:, 0]); add(np.abs(rad - .20) - .03); add(np.where((rad > .29) & (rad < .46), np.abs(((ang / (2 * np.pi) * 14) % 1) - .5) / 14 * 2 * np.pi * rad - .020, 9))
    for i in range(7): add(seg((2.25 + i * .13, 3.3 + .02 * (i % 2)), (2.27 + i * .13, 3.62), .02))
    d = d.reshape(n, n); worn, rag, smear = layers(n, 14, 3, 6, .7), layers(n, 60, 5, 4), layers(n, 5, 7, 5); a = step(.012, -.012, d + .012 * rag) * step(1.7, .55, worn * .8 + .35 * rag) * (.72 + .18 * smear); a = np.clip(a + step(.10, 0, d) * step(.6, 1.6, smear) * .22, 0, .94)
    c = mix(np.ones((n, n, 3)) * srgb(tones[0]), np.array(srgb(tones[1])), .4 + .35 * smear); c = mix(c, np.array(srgb('15100d')), step(.45, .55, (x > .5) * (y > .5) * 1. + 0 * x) * .85); c = mix(c, np.array(srgb('c0935a')), step(1.4, 2., rag) * .3)
    pic = picture('signs', np.dstack([c, a]), False); m = bpy.data.materials.new('signs'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .92; t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = pic; m.node_tree.links.new(t.outputs[0], b.inputs['Base Color']); m.node_tree.links.new(t.outputs[1], b.inputs['Alpha']); m.surface_render_method = 'BLENDED'; m.use_backface_culling = True
    return m


SKIN = 1.9          # metres one skin's quarter of the picture covers


def skin_edge(kind, g):
    """How far a flayed skin reaches each way from its middle; the neck lies along +90 degrees. Three brahmin, one great gecko."""
    r = np.random.default_rng(70 + kind); c, s = np.cos(g), np.sin(g); wide, high = ((.60, .56), (.56, .60), (.63, .54), (.40, .66))[kind]; out = 1 / ((np.abs(c) / wide) ** 3 + (np.abs(s) / high) ** 3) ** (1 / 3)
    for at, long, w in ((48, .17, .17), (132, .19, .16), (-50, .20, .16), (-131, .17, .18), (91, .16, .24), (-90, .07, .10)) if kind < 3 else ((32, .30, .17), (149, .28, .17), (-37, .30, .16), (-144, .31, .17), (90, .12, .26), (-90, .20, .15)):
        d = (g - np.radians(at + r.uniform(-6, 6)) + np.pi) % (2 * np.pi) - np.pi; out = out + long * r.uniform(.8, 1.15) * np.exp(-(np.abs(d) / w) ** 2.6)
    return out + sum(r.uniform(.004, .017) / k ** .5 * np.sin(g * m + r.uniform(0, 6.3)) for k, m in enumerate((3, 5, 7, 11, 16, 23), 1))


def skins_picture(name='tent_skins', n=2048):
    """Four whole skins, scraped smooth: dark down the back, thin and pale at the belly, drawn into puckers where they are laced."""
    m = n // 2; h, c, rough = np.zeros((n, n)), np.zeros((n, n, 3)), np.zeros((n, n))
    for k in range(4):
        y, x = np.mgrid[:m, :m] / m; a, b = (x - .5) * SKIN, (.5 - y) * SKIN; g = np.arctan2(b, a); rr = np.hypot(a, b); e = (skin_edge(k, g) - rr) * .88; q = 100 * k; fine, grit, big, mid = layers(m, 40, 3 + q, 5), layers(m, 260, 4 + q, 3), layers(m, 2, 5 + q, 5), layers(m, 7, 6 + q, 4); w = a + .035 * layers(m, 2, 9 + q, 3)
        back = np.exp(-(w / .075) ** 2) * step(.0, .14, e); flank = np.exp(-(w / .25) ** 2); belly = step(.25, .52, np.abs(w)); ribs = np.exp(-((np.abs(w) - .22) / .13) ** 2) * np.cos(b * 2 * np.pi / .105 + np.abs(w) * 9) * step(.42, .25, np.abs(b)); fold = layers(m, 6, 35 + q, 5, .5, wide=2.8) * step(-.3, 1.3, spots(m, 3, 36 + q)); pull = np.cos(g * 64 + 2.5 * layers(m, 5, 41 + q, 3)) * np.exp(-np.clip(e, 0, 9) / .040); vein = step(.05, 0, np.abs(layers(m, 4, 8 + q, 4, .45))) * step(.4, 1.5, spots(m, 4, 10 + q)); scar = step(.028, 0, np.abs(layers(m, 5, 31 + q, 3, .4, high=2.5))) * step(1.0, 1.8, spots(m, 6, 33 + q)); hole = np.exp(-((e - .030) / .0050) ** 2) * step(.80, .97, np.cos(g * 40))
        H = .0006 * fine + .00016 * grit + .0010 * fold + .0014 * pull + .0009 * ribs + .0004 * vein - .0009 * scar - .0024 * hole + .0012 * np.exp(-(w / .012) ** 2) * step(.05, .2, e) + .0022 * np.exp(-((e - .006) / .006) ** 2)
        if k == 3: a1, b1, who, _, _ = shards(m, 74, 5); H += .0012 * step(0, .30, b1 - a1) * (.35 + .65 * flank) + .0010 * (who - .5) * flank
        C = np.ones((m, m, 3)) * srgb(('ab8558', '9d7448', 'b08f66', 'a08250')[k]); C = mix(C, np.array(srgb('7a5231')), .20 + .20 * big + .30 * flank + .08 * fine); C = mix(C, np.array(srgb('3c2514')), back * (.74 + .10 * mid) + scar * .4 + vein * .15); C = mix(C, np.array(srgb('d0ab74')), belly * step(-1.2, 1.4, big + .4 * mid) * .52); C = mix(C, np.array(srgb('5d3c22')), step(.9, 2.3, mid) * .28 * (1 - belly)); C = mix(C, np.array(srgb('6b4728')), np.exp(-np.clip(e, 0, 9) / .022) * .55 + step(.2, 1., -pull) * .22); C = mix(C, np.array(srgb('1e120a')), hole * .8); C = mix(C, np.array(srgb('c9a876')), np.exp(-((e - .001) / .0035) ** 2) * .6)
        if k == 3: C = mix(C, np.array(srgb('3f3a20')), step(.55, .75, who) * flank * .38)
        C *= (1 + .045 * grit + .06 * fine)[..., None]; swatch = (np.abs(a) > .82) & (np.abs(b) > .82); C[swatch] = np.array(srgb('cfae78')) * (1 + .10 * fine[swatch] + .05 * grit[swatch])[:, None]; H[swatch] = .0003 * fine[swatch]
        at = (slice((k // 2) * m, (k // 2 + 1) * m), slice((k % 2) * m, (k % 2 + 1) * m)); h[at], c[at], rough[at] = H, C, .70 + .05 * fine - .08 * back + .10 * belly
    o = tile(name, n, 2 * SKIN, h, c, rough, small=1024); o.use_backface_culling = False; return o


def hide_tile(name='tent_hide', n=1024, metres=1.3):
    """The lining behind the skins: one smooth old hide without seams."""
    fine, grit, big, mid = layers(n, 40, 3, 5), layers(n, 220, 4, 3), layers(n, 2, 5, 5), layers(n, 6, 6, 4); fold = layers(n, 5, 35, 5, .5, wide=2.6); h = .0006 * fine + .0002 * grit + .0012 * fold; c = np.ones((n, n, 3)) * srgb('8d6942'); c = mix(c, np.array(srgb('5b3c23')), .35 + .25 * big + .10 * fine); c = mix(c, np.array(srgb('b18d5f')), step(.3, 1.8, mid) * .35); c *= (1 + .05 * grit)[..., None]
    o = tile(name, n, metres, h, c, .78 + .05 * fine); o.use_backface_culling = False; return o


def rug_picture(name='rugs', n=2048):
    """Two woven rugs side by side, each half the picture wide: a runner of stepped diamonds, and a square one of nested steps."""
    y, x = np.mgrid[:n, :n] / n; left = x < .5; u, v = np.where(left, x * 2, x * 2 - 1), y; wob = .0016 * layers(n, 6, 3, 4); u, v = u + wob, v + .0016 * layers(n, 6, 9, 4)
    names = ['c7b38b', '84371f', 'a9733a', '2b1f18', '34505c']; pal = np.array([srgb(k) for k in names]); k = np.zeros((n, n), int); q = lambda a, s: np.floor(a / s) * s + s / 2
    # Runner: 1.25 by 2.5 m.
    U, V = np.abs(u - .5) * 2, v * 2; U_, V_ = q(U, 1 / 26), q(V, 1 / 40); d = np.abs((V_ * 3.0) % 1 - .5) * 2 + U_ * 1.25; run = np.select([d < .22, d < .42, d < .62, d < .80, d < .92], [3, 0, 1, 4, 2], 1); run = np.where((d > 1.35), np.select([d < 1.55, d < 1.75], [0, 3], 2), run); teeth = (np.abs((V_ * 10) % 1 - .5) * 2 > (U_ - .78) / .10); run = np.where(U_ > .78, np.where(teeth, 0, 3), run); run = np.where(U_ > .885, 1, run); run = np.where(U_ > .955, 2, run)
    e = np.minimum(v, 1 - v); run = np.where(e < .085, np.select([e < .02, e < .035, e < .045, e < .065], [1, 0, 3, 2], 4), run)
    # Square one.
    U2, V2 = q(np.abs(u - .5) * 2, 1 / 30), q(np.abs(v - .5) * 2, 1 / 30); d = np.maximum(U2, V2) * .55 + (U2 + V2) * .45; sq = np.select([d < .14, d < .24, d < .34, d < .48, d < .56, d < .72, d < .80], [0, 3, 1, 0, 4, 1, 2], 1); zz = np.abs((q(u, 1 / 60) * 6) % 1 - .5) * 2 > (V2 - .80) / .10; sq = np.where(V2 > .80, np.where(zz, 0, 3), sq); sq = np.where(V2 > .90, np.select([V2 < .94], [2], 1), sq)
    k = np.where(left, run, sq); c = pal[k]; warp, weft = np.sin(u * 2 * np.pi * 170), np.sin(v * 2 * np.pi * 420); thread = warp * np.sign(np.sin(v * np.pi * 420)); big, mid, grit = layers(n, 3, 41, 5), layers(n, 20, 43, 5), layers(n, 260, 45, 3); streak = layers(n, 4, 47, 6, .7, wide=.06)
    worn = step(.7, 1.9, big + .5 * mid); c = c * (1 + .10 * streak + .10 * grit + .10 * weft)[..., None]; c = mix(c, np.array(srgb('8d7a5c')), .16 + .5 * worn + .12 * step(.3, 1.5, mid)); c = mix(c, np.array(srgb('3a2c1e')), step(.9, 2., -big + .5 * mid) * .45); h = .0009 * weft + .0006 * thread + .0008 * mid + .0004 * grit - .0011 * worn
    m = tile(name, n, 1.8, h, c, .93 + 0 * u, small=1024, soft=1024); m.use_backface_culling = False; return m


MUD = 1.2          # metres one picture of the dried mud covers


def mud_tile(name='dry_mud', n=2048, metres=MUD):
    """The skin of dried mud: silt gone smooth, pocked by the last rain, hair cracks, grit and chaff in it."""
    fine, grit, big, mid = layers(n, 40, 3, 6), layers(n, 280, 4, 3), layers(n, 3, 5, 5), layers(n, 12, 6, 5); a, b, who, dx, dy = shards(n, 46, 7); drop = step(.34, .20, a) * (who > .72); rim = np.exp(-((a - .33) / .06) ** 2) * (who > .72); hair = step(.022, .0, np.abs(layers(n, 9, 8, 5, .5))) * step(.2, 1.1, spots(n, 5, 9)); a2, b2, w2, _, _ = shards(n, 70, 17); grain = step(.24, .16, a2) * (w2 > .82)
    chaff = step(.10, .0, np.abs(spots(n, 120, 31, wide=.18))) * step(1.2, 1.9, spots(n, 22, 32)); h = .0010 * mid + .0005 * fine + .00022 * grit - .0014 * drop + .0006 * rim - .0016 * hair + .0016 * grain + .0004 * chaff
    c = np.ones((n, n, 3)) * srgb('8f7b60'); c = mix(c, np.array(srgb('6c5a44')), .35 + .32 * big + .16 * mid); c = mix(c, np.array(srgb('b09c7d')), step(.3, 1.6, mid + .4 * fine) * .55); c = mix(c, np.array(srgb('3f3226')), hair * .7 + drop * .25); c = mix(c, np.array(srgb('9b8f7d')) * (.6 + .5 * w2[..., None]), grain * .8); c = mix(c, np.array(srgb('b29a66')), chaff * .55); c *= (1 + .08 * grit + .06 * fine)[..., None]
    return tile(name, n, metres, h, c, .92 + .03 * grit, small=1024)


def cracked_tile(name='cracked_soil', n=2048, metres=1.6):
    """The same soil further off, with its cracks in the picture."""
    y, x = np.mgrid[:n, :n] / n; w1, w2 = layers(n, 6, 1, 4), layers(n, 6, 21, 4); wx, wy = (x + .008 * w1) % 1, (y + .008 * w2) % 1; a, b, who, dx, dy = shards(n, 11, 5, wx, wy); gap = (b - a) / 11 * metres; a2, b2, w2_, _, _ = shards(n, 29, 6, wx, wy); gap2 = (b2 - a2) / 29 * metres; fine, grit, big, mid = layers(n, 40, 3, 6), layers(n, 280, 4, 3), layers(n, 3, 5, 5), layers(n, 12, 6, 5)
    edge = step(.004, .020, gap); second = step(.0005, .006, gap2 + .006 * (w2_ > .5)); curl = np.exp(-gap / .022) * edge; h = -.020 * (1 - edge) + .010 * curl + .004 * (who - .5) * edge - .005 * (1 - second) * edge + .0010 * mid + .0006 * fine + .0003 * grit; h = soften(h, 1.)
    c = np.ones((n, n, 3)) * srgb('8c785d'); c = mix(c, np.array(srgb('69573f')), .35 + .30 * big + .3 * (who - .5)); c = mix(c, np.array(srgb('ab9778')), step(.3, 1.6, mid) * .4 + curl * .5); c = mix(c, np.array(srgb('2b2118')), (1 - edge) * .85 + (1 - second) * edge * .45); c *= (1 + .08 * grit + .06 * fine)[..., None]
    return tile(name, n, metres, h, c, .92 + .03 * grit, small=1024)


# ------------------------------------------------------------------------------------------------ what a vault is made of
def run_down(a, px, fade):
    """Smears what lies on a wall downwards."""
    out, k = a.copy(), 1
    while k < px: out = np.maximum(out, np.roll(out, k, 0) * fade ** (k / px)); k *= 2
    return out


def paint_tile(name='vault_paint', n=2048, metres=2.):
    """Yellow-grey enamel on steel, sixty coats of nothing since: chips with rust in them, runs, scuffs."""
    fine, grit, big, mid = layers(n, 60, 3, 4), layers(n, 300, 4, 3), layers(n, 2, 5, 5), layers(n, 9, 6, 5); where = layers(n, 16, 11, 6, .72) + .75 * spots(n, 3, 12); chip = step(1.62, 1.72, where); core = step(1.86, 2.05, where + .2 * fine); halo = step(1.15, 1.7, where); rust = np.clip(run_down(chip * step(.4, 1.3, spots(n, 30, 15)), 260, .30), 0, 1) * (.6 + .4 * np.clip(layers(n, 60, 17, 3, high=12.), -1, 1)); wet = step(.3, 1.6, layers(n, 12, 141, 4, high=9.)); scuff = step(.02, 0, np.abs(layers(n, 5, 151, 3, .4, wide=4.))) * step(.9, 1.7, spots(n, 9, 152, wide=.4))
    h = .00016 * fine + .00005 * grit + .0006 * mid - .00055 * chip + .0003 * core * fine - .0001 * scuff; c = np.ones((n, n, 3)) * srgb('9b9178'); c = mix(c, np.array(srgb('7f7762')), .30 + .28 * big + .10 * mid); c = mix(c, np.array(srgb('b3a988')), step(.5, 1.8, mid) * .25 + scuff * .35); c = mix(c, np.array(srgb('4d4536')), wet * .34); c = mix(c, np.array(srgb('74492a')), np.clip(rust * .75 + halo * .30, 0, .9)); c = mix(c, np.array(srgb('5a3018')), chip * .95); c = mix(c, np.array(srgb('3d3a37')), core * .8); c *= (1 + .035 * grit + .03 * fine)[..., None]
    return tile(name, n, metres, h, c, .50 + .06 * mid + .30 * chip - .14 * core + .22 * np.clip(rust, 0, 1) - .10 * wet, metal=core * .85, small=1024, soft=1024)


def steel_tile(name='old_steel', n=1024, metres=1.1):
    """Bare steel that sweats: grey bloom, brown spots, a few bright scratches."""
    fine, grit, big, mid = layers(n, 50, 3, 4), layers(n, 220, 4, 3), layers(n, 2, 5, 5), layers(n, 8, 6, 5); rust = step(.35, 1.6, layers(n, 10, 11, 6, .7) + .5 * spots(n, 3, 12)); cutmark = step(.012, 0, np.abs(layers(n, 6, 151, 3, .4, wide=6.))) * step(.6, 1.5, spots(n, 8, 152)); h = .00010 * fine + .00005 * grit + .0002 * mid + .0004 * rust * (1 + .6 * fine) - .0002 * cutmark
    c = np.ones((n, n, 3)) * srgb('77736b'); c = mix(c, np.array(srgb('4e4b46')), .35 + .3 * big + .15 * mid); c = mix(c, np.array(srgb('6a4025')), rust * .80); c = mix(c, np.array(srgb('8d5a30')), step(.8, 2., layers(n, 40, 21, 4)) * rust * .5); c = mix(c, np.array(srgb('b5b1a8')), cutmark * .7); c *= (1 + .05 * grit + .05 * fine)[..., None]
    return tile(name, n, metres, h, c, .42 + .08 * mid + .38 * rust - .1 * cutmark, metal=np.clip(.92 - 1.0 * rust, 0, 1), small=512)


def concrete_tile(name='old_concrete', n=2048, metres=2.4):
    """Poured between boards: their edges, bubbles, hair cracks, runs of lime."""
    y, x = np.mgrid[:n, :n] / n; fine, grit, big, mid = layers(n, 40, 3, 6), layers(n, 280, 4, 3), layers(n, 2, 5, 5), layers(n, 8, 6, 5); board = (y * 8 + .02 * mid) % 1; k = np.floor(y * 8 + .02 * mid).astype(int) % 8; per = np.random.default_rng(4).random(8); seam = np.exp(-(np.minimum(board, 1 - board) / .018) ** 2); a, b, who, _, _ = shards(n, 90, 7); pit = step(.26, .12, a) * (who > .80); crack = step(.012, .0, np.abs(layers(n, 3, 101, 5, .5))) * step(.5, 1.5, spots(n, 3, 111)); grain = layers(n, 30, 61, 4, .5, wide=.12)
    h = .0010 * mid + .0004 * fine + .00015 * grit + .0014 * (per[k] - .5) + .0011 * seam - .0022 * pit - .0030 * crack + .00025 * grain; lime = step(.6, 1.7, layers(n, 10, 141, 4, high=8.)); c = np.ones((n, n, 3)) * srgb('8b867a'); c = mix(c, np.array(srgb('655f54')), .32 + .28 * big + .10 * mid + .25 * (per[k] - .5)); c = mix(c, np.array(srgb('aaa595')), lime * .35 + step(.6, 1.9, fine) * .12); c = mix(c, np.array(srgb('2e2a24')), crack * .75 + pit * .65 + seam * .12); c *= (1 + .05 * grit + .05 * fine)[..., None]
    return tile(name, n, metres, h, c, .84 + .05 * fine - .08 * lime, small=1024, soft=1024)


def tread_tile(name='tread_plate', n=1024, metres=.48):
    """Steel plate with raised lozenges, bright where boots go."""
    y, x = np.mgrid[:n, :n] / n; fine, grit, mid = layers(n, 40, 3, 4), layers(n, 220, 4, 3), layers(n, 3, 6, 5); m = np.zeros((n, n))
    for i in range(8):
        for j in range(8):
            way = 1 if (i + j) % 2 else -1; dx, dy = (x - (i + .5) / 8 + .5) % 1 - .5, (y - (j + .5) / 8 + .5) % 1 - .5; a, b = (dx + way * dy) / 2 ** .5, (dx - way * dy) / 2 ** .5; m = np.maximum(m, step(1.05, .80, np.sqrt((a / .055) ** 2 + (b / .0145) ** 2)))
    rust = step(.4, 1.7, layers(n, 7, 11, 6, .7)) * (1 - .6 * m); h = .0016 * m + .0001 * fine + .0002 * mid; c = np.ones((n, n, 3)) * srgb('5f5c56'); c = mix(c, np.array(srgb('35322d')), (1 - m) * (.45 + .2 * mid)); c = mix(c, np.array(srgb('63391f')), rust * .6); c = mix(c, np.array(srgb('a7a39a')), m * step(-.6, 1.2, mid) * .55); c *= (1 + .05 * grit + .05 * fine)[..., None]
    return tile(name, n, metres, h, c, .52 + .06 * fine + .25 * rust - .20 * m, metal=np.clip(.85 - .8 * rust, 0, 1), small=512)


def dials_picture(name='dial', n=1536):
    """Nine gauge faces, each stained in its own way: black strokes round three quarters of the edge, a band of green, ochre and red, no figures."""
    y, x = np.mgrid[:n, :n] / n * 3; u, v = x % 1 * 2 - 1, 1 - y % 1 * 2; rad, a = np.hypot(u, v), np.degrees(np.arctan2(u, v)); inside = step(136.6, 135.6, np.abs(a)); old, spot, fine = layers(n, 5, 41, 6), layers(n, 40, 42, 4), layers(n, 200, 43, 3); px = 6 / n
    def strokes(count, width, r0, r1): d = np.abs(((a + 135) / 270 * count + .5) % 1 - .5) * 270 / count * rad * math.pi / 180; return step(width + px, width - px, d) * step(r0 - px, r0 + px, rad) * step(r1 + px, r1 - px, rad) * inside
    ink = np.maximum.reduce([strokes(10, .017, .62, .85), strokes(20, .011, .69, .85), strokes(100, .0055, .76, .85), step(.011 + px, .011 - px, np.abs(rad - .85)) * inside, step(.008 + px, .008 - px, np.abs(rad - .27)) * .7]); band = step(.885 - px, .885 + px, rad) * step(.945 + px, .945 - px, rad) * inside
    c = mix(np.ones((n, n, 3)) * srgb('d8d0b6'), np.array(srgb('ab9a70')), step(-.2, 1.6, old + rad * .7)); c = mix(c, np.where((a > 45)[..., None], srgb('8f2415'), np.where((a > -45)[..., None], srgb('b58a2c'), srgb('4f6b3a'))), band * .9); c = mix(c, np.array(srgb('15130f')), ink * step(2.6, 1.4, spot) * .94); c = mix(c, np.array(srgb('6b4a28')), step(1.2, 2.6, spot + old * .5) * .5); c = mix(c, np.array(srgb('3a2a1a')), step(.93, 1.02, rad) * .75); c *= (1 + .025 * fine)[..., None]
    flat = np.ones((16, 16, 3)); return pictured(name, dict(colour=picture(name + '_colour', c, False), normal=picture(name + '_normal', flat * (.5, .5, 1), True), orm=picture(name + '_orm', flat * (1, .32, 0), True)))


def drips_picture(name='drips', n=1024):
    """Four sets of rusty runs side by side; the top of the picture is where the water comes out."""
    y, x = np.mgrid[:n, :n] / n; a, tone = np.zeros((n, n)), layers(n, 12, 3, 5); r = np.random.default_rng(5); wob = .003 * layers(n, 5, 7, 3)
    for q in range(4):
        for _ in range((9, 5, 14, 3)[q]): c = q / 4 + .125 + r.normal(0, .030); top = r.uniform(0, .16); w = r.uniform(.0014, .0065); l = r.uniform(.3, .95); d = np.abs(x + wob - c) / (w * (1 + .8 * (1 - y / l).clip(0, 1))); a = np.maximum(a, step(1., .1, d) * step(l, l * .3, y) * step(top, top + .05, y) * r.uniform(.45, .95))
        d = np.hypot((x - q / 4 - .125) / .055, (y - .02) / .05); a = np.maximum(a, step(1.3, .1, d + .35 * tone) * .45)
    a *= step(.0, .015, y) * step(1., .97, y); a = np.clip(a * (.8 + .2 * layers(n, 40, 9, 3)), 0, .95); c = mix(np.ones((n, n, 3)) * srgb('6b3c1c'), np.array(srgb('33200f')), .5 + .3 * tone); pic = picture(name, np.dstack([c, a]), False); m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .55; t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = pic; m.node_tree.links.new(t.outputs[0], b.inputs['Base Color']); m.node_tree.links.new(t.outputs[1], b.inputs['Alpha']); m.surface_render_method = 'BLENDED'; m.use_backface_culling = True; return m
