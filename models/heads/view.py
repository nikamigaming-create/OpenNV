"""view.py <person> [rest] [talk] [close]: the finished model from its .blend."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import studio
A = sys.argv[sys.argv.index('--') + 1:]; name = A[0]
bpy.ops.wm.open_mainfile(filepath=str(OUT / f'{name}.blend')); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
AT = (0, .037, 1.698)
def say(**v):
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks: k.value = v.get(k.name, 0.)
if 'rest' in A: say(); studio.sheet(name + '_model', AT, [('key', 0), ('key', 40), ('day', -90), ('day', -28)], (480, 600), 20, 1.12)
if 'close' in A: say(); studio.sheet(name + '_close', (0, .06, 1.69), [('key', 12), ('day', -20)], (900, 760), 28, .72)
if 'talk' in A:
    parts = []
    for n, v in (('aah', dict(Aah=1)), ('oh', dict(Oh=1)), ('ee', dict(Ee=1, BlinkLeft=1, BlinkRight=1)), ('anger', dict(Anger=1)), ('happy', dict(Happy=1))):
        say(**v); studio.sheet(f'{name}_t_{n}', (0, .045, 1.665), [('key', 15)], (360, 420), 14, .95)
        im = bpy.data.images.load(str(OUT / f'{name}_t_{n}.png')); a = np.empty(360 * 420 * 4, F); im.pixels.foreach_get(a); parts.append(a.reshape(420, 360, 4)); bpy.data.images.remove(im); (OUT / f'{name}_t_{n}.png').unlink()
    a = np.concatenate(parts, 1); im = bpy.data.images.new('t', a.shape[1], a.shape[0]); im.pixels.foreach_set(a.ravel()); im.filepath_raw = str(OUT / f'{name}_talk.png'); im.file_format = 'PNG'; im.save()
if 'pair' in A: say(); studio.sheet(name + '_pair', (0, .045, 1.690), [('key', 0)], (840, 720), 40, 1.22, height=-.16)
