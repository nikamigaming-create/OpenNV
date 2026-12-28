"""mouth.py marcus|harry: the game's light head at its final step, opened and closed, plain, to see that no lip is webbed."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; import heads, talk; from make import keys
who = sys.argv[sys.argv.index('--') + 1]; fresh(); light(); H = heads.BY[who](); lids = {np.sign(e['at'][0]): (e['at'], e['r'], 19, 15) for e in H.eyes}
face = talk.Face(H.line, H.wide - .4, H.arch[0] + 1.6, (-1.5, -2.5), 13., H.gap * 1.05, [lids.get(k, (None, 0, 0, 0)) for k in (-1, 1)], 6.5, 2.4); face.under = 13.
def plain(n, c): m = Mat(n); m.done(c, .5); return m.m
s = H.sculpt(.13); hi = put('hi', s.p, s.q, plain('p', (.2, .26, .12)), s.m); x, y, z = s.p.T; keep = np.exp(-(np.abs(z - H.line(x)) / 3.) ** 2) * (y > 5) * (np.abs(x) < H.wide + 1) + .35 * (y > 3) * (z > -20) + .5 * s.m['wart']
for e in H.eyes: keep = keep + np.exp(-(nrm(s.p - V3(*e['at']) - V3(0, e['r'], 0)) / 3.2) ** 2)
lo = thin(hi, 14500, 'lo', np.clip(keep, 0, 1)); bpy.data.objects.remove(hi); keys(lo, face.shapes(points(lo))); parts = [lo]
for low in (0, 1):
    for f, c in ((H.teeth, (.5, .4, .2)), (H.gums, (.2, .04, .03))): k = f(low); o = put('t', k.p, k.q, plain('t', c)); keys(o, face.shapes(points(o), fixed=low)); parts.append(o)
for p, q, m in H.eyeballs(): put('e', p, q, plain('e', (.5, .4, .3)))
for form in ('Basis', 'BMP', 'Aah', 'Oh', 'Ee', 'BlinkRight'):
    for o in parts:
        for k in o.data.shape_keys.key_blocks: k.value = float(k.name == form)
    look(f'{who}_mouth_{form}', (0, .08, -.06), .85, (0,), size=(420, 460), spp=14)
