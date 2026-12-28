"""Harry's gear, on the big mutants: two great riveted domes with a lame under each, the chain between them, and a brush of hair."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear import *
from mutant import Mutant
PX_BIG = .00105
IRON = dict(tone=srgb('43352b'), dark=srgb('1d1713'), bright=srgb('9a8a7a'))
C0 = np.array([.450, -.055, 2.045]); UPW = np.array([.40, .05, .91]); UPW /= np.linalg.norm(UPW); OUTW = np.cross(np.cross(UPW, [1., 0, 0]), UPW); OUTW /= np.linalg.norm(OUTW); FOR = np.cross(UPW, OUTW); FOR *= np.sign(FOR[1])
def dome(t, s):
    # From the boss on top to the rim; towards the neck the rim stops short.
    phi = 2 * np.pi * s; out = np.cos(phi); far = np.radians(92 - 34 * smooth(-.1, -.95, out)); a = np.radians(7) + (far - np.radians(7)) * t; r = np.sin(a) * (1 + .03 * np.cos(4 * phi)); return C0 + OUTW * (.285 * r * out)[..., None] + FOR * (.262 * r * np.sin(phi))[..., None] + UPW * (.222 * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .9)[..., None]
def draw_dome(c, P):
    t = c.y / c.high; s = c.x / c.wide; [groove(c, (t - q) * c.high, .0022, .0030) for q in (.30, .70)]
    for i in range(6): d = np.abs((s * 6 - i - .5 + 3) % 6 - 3) / 6 * c.wide * np.maximum(t, .1); raised(c, np.maximum(d - .016, np.maximum(.30 - t, t - .86) * c.high), .0032, .002)
    raised(c, (.86 - t) * c.high, .0050, .003); rim(c, .012, .0045, left=False, right=False, top=False); dents = fbm(c.shape, .09 / c.px, 41, 4); c.height += -.0045 * smooth(.9, 2.2, dents); steel(c, c.seed, IRON, wear=1.5, dirt=1.4)
ARM0, ARMD = np.array([.390, -.050, 2.040]), np.array([.250, -.080, -.200]); ARMD /= np.linalg.norm(ARMD); ARMU = np.array([0, 0, 1.]) - ARMD * ARMD[2]; ARMU /= np.linalg.norm(ARMU); ARMF = np.cross(ARMD, ARMU); ARMF *= np.sign(ARMF[1])
def lame(k, r0):
    def shape(t, s): phi = np.radians(118) * (1 - 2 * s); r = r0 * (1 + .05 * t); long = .115 * (1 - .22 * np.abs(1 - 2 * s) ** 3); return ARM0 + ARMD * (k + long * t)[..., None] + ARMU * (r * np.cos(phi) * 1.02)[..., None] + ARMF * (r * np.sin(phi))[..., None]
    return shape
def draw_lame(c, P):
    rim(c, .010, .0035, top=False); [rivet(c, x, .030, .0085, .0050) for x in np.linspace(.05, c.wide - .05, 7)]; c.height += -.0035 * smooth(.9, 2.2, fbm(c.shape, .07 / c.px, 43, 4)); steel(c, c.seed, IRON, wear=1.6, dirt=1.4)
CLAV, ARM = (lambda p: {'Bip01 R Clavicle': np.ones(len(p))}), (lambda p: {'Bip01 R UpperArm': np.ones(len(p))})
DOME = Plate('dome', dome, .40, 1.10, draw_dome, 26, 57, CLAV, C0, ('bottom',), .012, .9)
LAMES = [Plate('lame1', lame(.165, .168), .115, .70, draw_lame, 9, 31, ARM, ARM0 + ARMD * .20, ALL, .008, .8), Plate('lame2', lame(.245, .156), .115, .70, draw_lame, 9, 31, ARM, ARM0 + ARMD * .28, ALL, .008, .8)]
def charts():
    k = {p.name: p.chart(PX_BIG, 810 + 7 * i) for i, p in enumerate((DOME, *LAMES))}
    for name, high, wide, draw in (('hair', .20, .06, hair_chart), ('stud', .09, .09, lambda c: steel(c, c.seed, dict(tone=srgb('5c4c3e'), dark=srgb('2a211b'), bright=srgb('b3a592')), wear=1.6, dirt=.8)), ('chain', .12, .05, lambda c: steel(c, c.seed, RUST, wear=1.4, dirt=1.))): c = Chart(high, wide, PX_BIG * .6, 850 + 13 * len(k)); draw(c); k[name] = c
    return packed(1024 if False else 2048, k), k

def harry():
    a, k = kept('gear_harry', charts, open(HERE + '/steel.py').read(), open(__file__).read()[:open(__file__).read().index('def harry')], hair_chart); plates, tuft = Piece('harry_plates', 'iron'), Piece('harry_tuft', 'iron')
    def side(p):
        DOME.cut(p, a, k['dome']); [l.cut(p, a, k[l.name]) for l in LAMES]
        def stud(t, s, r): at = dome(np.array(t), np.array(s)); e = .004; n = np.cross(dome(np.array(t + e), np.array(s)) - at, dome(np.array(t), np.array(s + e)) - at); n /= np.linalg.norm(n); n *= np.sign(n.dot(at - C0)); p.turned(at - n * .004, at + n * r * .95, [(0, r * 1.18), (.22, r * 1.15), (.24, r), (.62, r * .82), (.88, r * .45), (1, 0)], a, k['stud'], CLAV, 14)
        for i in range(18): stud(.93, (i + .5) / 18, .0135)
        for i in range(6): stud(.52, (i + .5) / 6, .0165)
        top = dome(np.array(0.), np.array(0.)) * .5 + dome(np.array(0.), np.array(.5)) * .5; p.turned(top - UPW * .012, top + UPW * .026, [(0, .046), (.25, .046), (.35, .040), (.65, .030), (.9, .014), (1, 0)], a, k['stud'], CLAV, 22)
    both(plates, side)
    # Links as thick as a thumb, every second one on edge.
    at = dome(np.array(.93), np.array(.345)); at = at if at[1] > 0 else dome(np.array(.93), np.array(.655)); ends = [at + [0, .010, -.005], [at[0] * .62, .245, at[2] - .085], [0, .262, at[2] - .150]]; path = spline(ends + [np.array(p) * [-1, 1, 1] for p in ends[1::-1]], 400)[0]; length = np.linalg.norm(np.diff(path, axis=0), axis=1).sum(); n = int(length / .036); q = np.linspace(0, 2 * np.pi, 17)
    def hangs(p): x = np.abs(p[:, 0]); r = smooth(.02, at[0], x); return {'Bip01 R Clavicle': r * (p[:, 0] > 0), 'Bip01 L Clavicle': r * (p[:, 0] <= 0), 'Bip01 Spine2': 1 - r}
    for i in range(n + 1):
        j = min(int(i / n * 399), 398); d = path[j + 1] - path[j]; d /= np.linalg.norm(d); u = np.cross(d, [0, 1., 0]); u /= np.linalg.norm(u); v = np.cross(d, u); turn = np.radians(40 if i % 2 else -50); w = u * np.cos(turn) + v * np.sin(turn); mid = path[j]; b = hangs(mid[None]); plates.tube(mid + d * (.0275 * np.sign(np.cos(q)) * np.abs(np.cos(q)) ** .8)[:, None] + w * (.0165 * np.sin(q))[:, None], .0056, a, k['chain'], lambda p, b=b: {m: np.full(len(p), float(x[0])) for m, x in b.items()}, 7, caps=False)
    line = spline([(0, .305, 2.396), (0, .255, 2.409), (0, .195, 2.414), (0, .135, 2.392), (0, .085, 2.342)], 30)[0]; T = np.gradient(line, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); U = np.cross([1., 0, 0], T); U *= np.sign(U[:, 2:]); q = rng(12); roots, ways = [], []
    for t in np.linspace(0, 1, 30):
        for s in np.linspace(-1, 1, 8): j = min(int(t * 29), 29); half = .036 * np.sin(np.pi * np.clip(t * .8 + .14, 0, 1)) ** .6; roots.append(line[j] + [half * s + q.normal(0, .0014), q.normal(0, .002), 0] + U[j] * (.003 - .010 * s * s)); ways.append(U[j] * 1. + T[j] * .25 + np.array([s * .35, 0, 0]) + q.normal(0, .10, 3))
    spikes(tuft, a, k['hair'], roots, ways, .034, .0060, HEAD, 5); return [plates, tuft], a

if __name__ == '__main__':
    from stage import *
    pieces, a = harry(); m = {'iron': surface('mutant_iron', a)}; print({p.name: sum(len(f) - 2 for f in p.f) for p in pieces})
    if 'save' in sys.argv: clear(); m = {'iron': surface('mutant_iron', a)}; save(pieces, m, f'{ROOT}/runtime/assets/classic/people/mutant.glb', f'{ROOT}/art/classic/people/mutant.blend'); sys.exit()
    clear(); m = {'iron': surface('mutant_iron', a)}; studio(); who = Mutant('harry1', 'harry2'); hide = ('PouldronL02:0', 'PouldronR01:0', 'NEW_SM_HeadGear01:0', 'ArmBraceL00:0')
    for i, pose in enumerate((None, 'smidle', 'smwalk')):
        _, w = who.show(pose, (i * 2.8, 0, 0), hide=hide); [wear(p, who, w, m, (i * 2.8, 0, 0)) for p in pieces]
    out = HERE + '/out/h_'
    for n, e in (('front', (2.8, 3.4, 2.1)), ('three', (4.9, 2.6, 2.4)), ('side', (6.0, .0, 2.2)), ('back', (2.2, -3.4, 2.4))): shoot(out + n + '.jpg', (2.8, 0, 1.75), e, 60, (900, 900))
    sheet(out, ['front', 'three', 'side', 'back']); shoot(out + 'row.jpg', (2.8, 0, 1.25), (2.8, 9, 1.8), 40, (2000, 900)); shoot(out + 'near.jpg', (2.8, .1, 2.0), (2.3, 1.7, 2.2), 60, (1100, 900))
