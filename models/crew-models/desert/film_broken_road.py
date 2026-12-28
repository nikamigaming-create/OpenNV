"""What lies before the Cathedral when it goes up: the broken end of a raised road on its last pier, and a bank of rubble with bent bars.

    blender -b -P film_broken_road.py [-- look]

Two things in one file, each at its own origin on the ground.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'people-models'))
import ruinkit
from ruinkit import *
ruinkit.PICTURES, ruinkit.SOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pictures'), os.path.join(ruinkit.ROOT, 'art', 'classic', 'films')
NAME = 'film_broken_road'


def road(w):
    """A deck that slopes down into the ground at its right end and is torn off at its left, eight metres up at most."""
    lean = math.radians(17); along, across = np.array([math.cos(lean), 0, -math.sin(lean)]), np.array([0, 1., 0]); foot = np.array([-5.5, 2., 4.6]); seed = np.array([3., 8, 1])

    def left(p):
        q = p - foot; u = q @ along; return u - .4 + 1.5 * noise3(p + seed, 2.4) + .5 * noise3(p + seed, .8)
    plate(w, foot, along, across, np.linspace(0, 17, 23), np.linspace(0, 8, 11), .42, 'stone', left, (1, 1, 1, 1), .5, .9, sag=.35)
    # Beams beneath the deck, a kerb on both sides with what is left of the rail.
    down = np.cross(along, across) * -1
    for v in (1.2, 4., 6.8):
        a, b = foot + across * v + down * .75 + along * (1.1 + w.chance.uniform(-.4, .6)), foot + across * v + down * .75 + along * 16.8; block(w, (a + b) / 2, (np.linalg.norm(b - a) / 2, .24, .36), 'stone', turned(y=math.degrees(lean)), .85, .03); rebar(w, a, -along, 1.1, 4, 1.3)
    for v, first in ((.16, .5), (7.84, 1.6)):
        for k in range(6):
            a = foot + across * v + along * (first + 2.6 * k + 1.2) - down * .16; block(w, a, (1.24, .16, .17), 'stone', turned(y=math.degrees(lean)), 1.05, .06)
            if w.chance.random() < .75:
                top = a - down * (.95 + w.chance.uniform(-.1, .1)) + across * w.chance.uniform(-.25, .25); bar(w, [a, (a + top) / 2 + along * w.chance.uniform(-.1, .1), top], .035, 'rust_dark', 5)
                if k < 5: bar(w, [top, top + along * 1.3 + down * w.chance.uniform(0, .3), a + along * 2.6 - down * .92], .028, 'rust_dark', 5)
    # The pier: a shaft with a head across, cracked and showing its bars.
    for x, y, half in ((-1.8, 6., (.55, 1.0, 1.9)), ):
        block(w, (x, y, 1.0), half, 'stone', turned(z=4), .8, .05); block(w, (x, y - .1, 2.75), (.65, 3.3, .32), 'stone', turned(y=8), .85, .05); [rebar(w, np.array([x - .5, y + k, 2.3]), (-1, 0, 0), .8, 1) for k in (-.6, 0, .6)]
    heap(w, np.array([-3.6, 4.4]), (3.4, 3.2), 1.5); heap(w, np.array([5.5, 1.6]), (4.2, 1.7), .9); debris(w, [((-4., 4.), 4., 0), ((3., 0.), 5., 0)], 30, largest=.9)


def rubble(w):
    """A low bank that hides the foot of whoever stands behind it, bars and a bent girder standing out of it."""
    heap(w, np.array([0, 2.]), (5.4, 2.4), 1.25); heap(w, np.array([-3.4, 1.4]), (2.8, 1.9), 1.7); fallen_floor(w, (-2.6, 1.9, .7), 4.6, 2.6, 34, 24); fallen_floor(w, (2.6, 2.2, .3), 3.4, 2.2, 21, -31); bent_beam(w, [(-4.4, 2., .8), (-3.6, 2.2, 2.0), (-3.1, 2.1, 3.0), (-2.2, 1.8, 3.6), (-1.0, 1.7, 3.5)], .26, .36, 'rust', 60)
    for k in range(17):
        x = w.chance.uniform(-5.2, 5.); a = np.array([x, 1.9 + w.chance.uniform(-.9, .7), .5]); s = w.chance.uniform(-.5, .5); high = w.chance.uniform(.8, 2.1); bar(w, [a, a + (s * .3, .05, high * .6), a + (s * 1.0, .15, high), a + (s * 1.9 + .2, .2, high * w.chance.uniform(.75, 1.05))], .017, 'rust_dark', 4)
    debris(w, [((0, 1.7), 6.5, 0), ((-3, 1.2), 3.5, 0)], 60, largest=.8)


bpy.ops.wm.read_factory_settings(use_empty=True); made = []
for name, build, seed in (('broken_road', road, 71), ('rubble_bank', rubble, 29)):
    w = Works(seed); build(w); assemble(w, name, ()); made.append(bpy.data.objects[name])
# Both are made of the same few materials.
for o in made:
    for i, m in enumerate(o.data.materials): o.data.materials[i] = bpy.data.materials[m.name.split('.')[0]]
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in made]; bpy.context.view_layer.objects.active = made[0]; bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ruinkit.SOURCES, NAME + '.blend'), compress=True); bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, NAME + '.glb'), use_selection=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)
made[1].location = (-16, 0, 0); pictures('broken_road', {'front': ((-5, 3, 2), (-5, -24, 1.7), 24, (1700, 800), -34)})
