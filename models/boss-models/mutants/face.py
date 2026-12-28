"""face.py marcus|harry [step] [gear] [day]: the head alone, close, under one hard lamp from the upper left of the picture with green light behind; the rest black. day: once more in plain daylight."""
import sys; sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 1)[0])
from kit import *; import heads, skins; from looks import bone, flesh
def hard_light(z=0.):
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    for w in bpy.data.worlds: w.node_tree.nodes['Background'].inputs[1].default_value = .012
    for n, at, power, size, c in (('key', (1.75, 1.65, 1.6 + 1.15), 400, .22, (1., .80, .52)), ('rim', (-1.9, -1.25, 1.6 + .55), 120, 1.1, (.35, 1., .30))): l = bpy.data.lights.new(n, 'AREA'); l.energy = power; l.size = size; l.color = c; o = bpy.data.objects.new(n, l); bpy.context.scene.collection.objects.link(o); o.location = at; o['lamp'] = 1
if __name__ == '__main__':
    A = sys.argv[sys.argv.index('--') + 1:]; who = A[0]; step = float(A[1]) if len(A) > 1 else .24; fresh(); light(); H = heads.BY[who]()
    s = H.sculpt(step); put('head', s.p, s.q, skins.hide(who).m, s.m); t, g, e = bone('t', (.27, .185, .078), (.12, .070, .028)), flesh('g'), skins.eye(who).m
    for low in (0, 1): k = H.teeth(low, step); put('t%d' % low, k.p, k.q, t, k.m); k = H.gums(low); put('g%d' % low, k.p, k.q, g, k.m)
    for p, q, m in H.eyeballs(): put('eye', p, q, e, m)
    if 'gear' in A: import rigs; from gear import objects; objects(rigs.HEADGEAR[who](H), skins.gear(), 'gear')
    if 'day' in A: look(who + '_day', (0, .02, -.03), 1.3, (0, 38, -38), size=(520, 620), spp=20)
    hard_light(); look(who + '_hard', (0, .02, -.03), 1.3, (-14, 18, -42), size=(560, 640), spp=28, height=-.16)
