"""glance.py marcus|harry [step] [angles...]: a head alone in its own skin and gear, before the long bake."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; import heads, skins; from looks import bone, flesh
A = sys.argv[sys.argv.index('--') + 1:]; who = A[0]; step = float(A[1]) if len(A) > 1 else .2; fresh(); light(); H = heads.BY[who]()
s = H.sculpt(step); put('head', s.p, s.q, skins.hide(who).m, s.m); t, g, e = bone('t', (.40, .30, .145), (.12, .070, .028)), flesh('g'), skins.eye(who).m
for low in (0, 1): k = H.teeth(low, step); put('t%d' % low, k.p, k.q, t, k.m); k = H.gums(low); put('g%d' % low, k.p, k.q, g, k.m)
for p, q, m in H.eyeballs(): put('eye', p, q, e, m)
if 'bare' not in A:
    import rigs; from gear import objects; objects(rigs.HEADGEAR[who](H), skins.gear(), 'gear')
look('glance_' + who, (0, .02, -.02), 1.15, (0, 38, -38, -90), size=(520, 620), spp=28)
