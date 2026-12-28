import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
from cloth import *
clear(); studio(); p = Person('sulik'); n = 1024; y, x = np.mgrid[:n, :n] / n; a = np.stack([x, 1 - y, .3 * ((x * 20 % 1 < .06) | (y * 20 % 1 < .06))], -1) * np.where((x * 20 % 1 < .06) | (y * 20 % 1 < .06), .2, 1.)[..., None]
i = bpy.data.images.new('t', n, n); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(np.dstack([a[::-1], np.ones((n, n))]).astype(np.float32).ravel()); m = bpy.data.materials.new('t'); m.use_nodes = True; t = m.node_tree; q = t.nodes.new('ShaderNodeTexImage'); q.image = i; t.links.new(q.outputs[0], t.nodes['Principled BSDF'].inputs['Emission Color']); t.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 1; t.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 0, 1)
r = next(s for s in p.shapes if s['role'] == 'head'); mesh('h', p.points(r, p.rest), r['f'], r['uv'] * [1, -1] + [0, 1], m); bpy.context.scene.view_settings.view_transform = 'Raw'
shoot(HERE + '/out/uv.png', (0, 0, 1.70), (0, 5, 1.80), ortho=.32, size=(900, 900)); shoot(HERE + '/out/uvs.png', (0, 0, 1.70), (4, 3, 1.80), ortho=.32, size=(900, 900))
for z in (1.80, 1.78, 1.76, 1.74, 1.70, 1.66, 1.63):
    v = p.points(r, p.rest); f = v[:, 1] > .03; print(z, [ (x0, r['uv'][f][np.argmin(np.hypot(v[f][:, 0] - x0, v[f][:, 2] - z))].round(2).tolist()) for x0 in (0, .02, .04, .06)])
