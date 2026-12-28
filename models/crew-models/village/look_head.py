import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
bpy.ops.wm.read_factory_settings(use_empty=True)
studio((900, 900), samples=48)
for o in list(bpy.data.objects):
    if o.type == 'LIGHT' or o.name == 'floor': bpy.data.objects.remove(o)
bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value = .04
def lamp(at, aim, power, colour, size):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.color = colour; l.size = size; o = bpy.data.objects.new('l', l); bpy.context.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
HIGH = float(os.environ.get("HIGH", "1.68"))
names = sys.argv[sys.argv.index('--') + 1:]
for i, name in enumerate(names):
    who = Person(name); who.show(offset=(i * .4, 0, 0))
    lamp((i * .4 + .75, .75, 1.35), (i * .4, 0, 1.64), 9, (1, .72, .45), .15); lamp((i * .4 - .5, -.6, 2.0), (i * .4, 0, 1.7), 5, (.6, .75, 1), .3)
    for r in who.shapes:
        p = who.points(r, who.rest); print('PART', name, r['role'], r['name'], p.min(0).round(3), p.max(0).round(3))
for i, name in enumerate(names):
    shoot(f'D:/code/OpenNV/local/crew-models/village/out/head_{i}.png', (i * .4, 0, HIGH), (i * .4, 1.6, HIGH), 135, (500, 640))
