"""bust.py marcus|harry [step]: the unbaked sculpture, body and all, from the front and three quarters."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; import heads, skins, rigs, trunk as B; from looks import bone, flesh; from gear import objects
A = sys.argv[sys.argv.index('--') + 1:]; who = A[0]; step = float(A[1]) if len(A) > 1 else .2; fresh(); light(); H = heads.BY[who](); B.MORE = rigs.MORE[who]; place = lambda P: P * rigs.HX + rigs.HO; mats = skins.gear(); skin = skins.hide(who).m
s = H.sculpt(step); put('head', place(s.p), s.q, skin, s.m); t, g, e = bone('t', (.27, .185, .078), (.12, .070, .028)), flesh('g'), skins.eye(who).m
for low in (0, 1): k = H.teeth(low, step); put('t%d' % low, place(k.p), k.q, t, k.m); k = H.gums(low); put('g%d' % low, place(k.p), k.q, g, k.m)
for p, q, m in H.eyeballs(): put('eye', place(p), q, e, m)
G = rigs.HEADGEAR[who](H); G.rows = [(place(p), *r) for p, *r in G.rows]; objects(G, mats, 'headgear'); log('head gear')
s = B.flesh_skin(step * 3.4); put('body', s.p, s.q, skin, s.m); G = rigs.BODYGEAR[who](H); log('body gear', len(G.rows)); objects(G, mats, 'gear')
if 'whole' in A:
    s = B.cloth_skin(step * 3.6); put('trousers', s.p, s.q, mats[rigs.WEARS[who]], s.m)
    for k in (1, -1): s = B.boot_skin(step * 3, k); put('boot', s.p, s.q, mats['boot'], s.m)
    look(who + '_whole', (0, 0, 1.22), 5.6, (0, 50, 180, -50), size=(620, 760), spp=20, lens=62)
if 'portrait' in A:
    # chin up and a little aside, seen from below
    from face import hard_light; from mathutils import Matrix as M; hard_light(); c = M.Translation((0, .06, 2.02)); tip = c @ M.Rotation(np.radians(9 if who == 'marcus' else 2), 4, 'Z') @ M.Rotation(np.radians(4 if who == 'marcus' else -9), 4, 'X') @ c.inverted()
    for o in bpy.data.objects:
        if o.type == 'MESH' and (o.name.startswith(('head', 'eye')) or o.name[:2] in ('t0', 't1', 'g0', 'g1')): o.matrix_world = tip @ o.matrix_world
    bpy.context.scene['clear'] = 1; look(who + '_portrait', (0, .16, 2.23 if who == 'marcus' else 2.15), 1.42 if who == 'marcus' else 1.6, (-7,), size=(1164, 600), spp=48, lens=50, height=-.32 if who == 'marcus' else -.12); sys.exit()
look(who + '_bust', (0, .06, 2.10), 2.5, (0, 32, -32), size=(760, 640), spp=28, lens=62)
