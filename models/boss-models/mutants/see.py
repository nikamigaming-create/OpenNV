"""see.py marcus|harry [rest|idle|act|talk ...]: the built model standing as the owned skeleton stands (local only)."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; from make import *; import trunk as B
A = sys.argv[sys.argv.index('--') + 1:]; who = A[0]; bpy.ops.wm.open_mainfile(filepath=newest(who)); objs = [o for o in bpy.data.objects if o.type == 'MESH']; light()
for o in objs: o.hide_render = True
def shown(clip, forms, *views):
    p = posed(objs, B.J, 'mutant', clip, forms)
    for v, k in views: look(who + v[0], *v[1:], **k)
    [bpy.data.objects.remove(o) for o in p]
if 'idle' in A: shown('mtidle@0', None, (('_idle', (0, .1, 1.1), 5.4, (0, 50, 180, -50)), dict(size=(560, 760), spp=20, lens=60)), (('_bust', (0, .45, 1.95), 2.1, (0, 35, -35)), dict(size=(760, 700), spp=32, lens=60)))
if 'act' in A:
    for c in ('mtforward@0.25', '2hraim@1', '2hmattackright_a@0.4'): shown(c, None, (('_' + c.split('@')[0], (0, .1, 1.1), 5.4, (0, 60, 180)), dict(size=(480, 640), spp=16, lens=60)))
if 'talk' in A:
    for n, f in (('shut', {'BMP': 1}), ('rest', {}), ('open', {'Aah': 1}), ('round', {'Oh': 1}), ('wide', {'Ee': 1, 'BlinkLeft': 1, 'BlinkRight': 1}), ('anger', {'Anger': 1})): shown('mtidle@0', f, (('_say_' + n, (0, .62, 1.95), 1.3, (0,)), dict(size=(560, 600), spp=20, lens=70)))
