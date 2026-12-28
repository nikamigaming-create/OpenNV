"""The shining skin, with the same sums as the game's shader, by day and at night."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
from tailor import sheet
G = [((c / 255 + .055) / 1.055) ** 2.4 for c in (0xa6, 0xdc, 0x4c)]
def shine(m):
    t = m.node_tree; b = t.nodes['Principled BSDF']; src = b.inputs['Base Color'].links[0].from_socket; n, l = t.nodes.new, t.links.new
    def math(op, *v):
        q = n('ShaderNodeMath'); q.operation = op
        for i, x in enumerate(v):
            if isinstance(x, (int, float)): q.inputs[i].default_value = x
            else: l(x, q.inputs[i])
        return q.outputs[0]
    sep = n('ShaderNodeSeparateColor'); l(src, sep.inputs[0]); grey = math('MULTIPLY', math('ADD', math('ADD', sep.outputs[0], sep.outputs[1]), sep.outputs[2]), .3333)
    r = n('ShaderNodeMapRange'); r.interpolation_type = 'SMOOTHSTEP'; l(grey, r.inputs['Value']); r.inputs['From Min'].default_value, r.inputs['From Max'].default_value, r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = .01, .09, 1, 0
    w = n('ShaderNodeLayerWeight'); w.inputs[0].default_value = .5; edge = math('POWER', w.outputs['Facing'], 3.)
    b.inputs['Emission Color'].default_value = (*G, 1); l(math('ADD', math('ADD', math('MULTIPLY', math('MULTIPLY', r.outputs[0], r.outputs[0]), .20), math('MULTIPLY', edge, .07)), .012), b.inputs['Emission Strength'])
    x = n('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs['Factor'].default_value = 1; l(src, x.inputs['A']); x.inputs['B'].default_value = (*[1 + (g * 1.6 - 1) * .45 for g in G], 1); l(x.outputs['Result'], b.inputs['Base Color'])
clear(); studio(); p = Person('hank', bare=False); p.show('stand', (.9, 0, 0)); plain = {m.name for m in bpy.data.materials}
made, _ = p.show('stand', (0, 0, 0)); done = {}
print([(s['role'], s['name'], s['tex'][:1]) for s in p.shapes])
for o in made:
    row = next(s for s in p.shapes if o.name.split('.')[0].endswith(s['name'].split('.')[0]))
    if row['role'] not in ('hair', 'head-addon') and row['role'] in ('head', 'body', 'hand-left', 'hand-right', 'ears'):
        m = o.data.materials[0].copy(); o.data.materials[0] = m; shine(m)
o = HERE + '/out/l_'; shoot(o + 'front.jpg', (.45, 0, 1.0), (.45, 4.6, 1.3), 60, (900, 900)); shoot(o + 'three.jpg', (0, 0, 1.6), (.5, 1.4, 1.7), 60, (900, 900))
for l in [l for l in bpy.data.objects if l.type == 'LIGHT']: l.data.energy *= .02
for b in bpy.context.scene.world.node_tree.nodes:
    if b.type == 'BACKGROUND': b.inputs['Strength'].default_value *= .04
shoot(o + 'side.jpg', (.45, 0, 1.0), (.45, 4.6, 1.3), 60, (900, 900)); shoot(o + 'back.jpg', (0, 0, 1.6), (.5, 1.4, 1.7), 60, (900, 900)); sheet(o, ['front', 'three', 'side', 'back'])
