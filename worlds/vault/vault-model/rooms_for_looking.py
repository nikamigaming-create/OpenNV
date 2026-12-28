"""A plain room to look at one thing in: floor, wall and a few lamps of more than one colour."""
import bpy, math, numpy as np, scene, map_
from boss_kit import rgb
VIEWS = {'drive': ((0, 0, 0), (.12, 1, -.17), 92), 'across': ((0, -.05, .02), (1.0, .75, -.42), 92), 'down': ((0, 0, 0), (.05, .55, -.62), 78), 'left': ((0, 0, 0), (-1, .45, -.25), 80), 'back': ((.3, .35, .05), (.7, -.6, -.45), 88), 'rail': ((0, -3.05, 1.65), (0, .75, .15), 100), 'plates': ((.7, -2.9, 1.0), (0, 0, 1.13), 58), 'stand': ((0, -4.35, 2.10), (0, .6, .30), 82), 'side': ((-5.6, -4.6, 1.75), (0, 0, .35), 72), 'near': ((2.0, -4.0, 1.9), (3.1, -2.4, .62), 62), 'rim': ((-1.0, -3.6, 1.35), (-1.9, -1.9, .42), 60), 'north': ((-3.9, 4.6, 1.7), (.4, 0, .3), 72), 'land': ((-1.0, -2.9, 1.9), (-.9, .2, .35), 62), 'body': ((5.6, 2.2, .9), (3.8, .2, .35), 60),
         'front': ((0, -5.2, 1.2), (0, 0, 1.0), 50), 'under': ((-2.2, -2.8, -.6), (.2, 0, .95), 62), 'road': ((-7.5, -13.5, 1.7), (.4, 0, 5.4), 58), 'foot': ((1.6, -3.4, 1.7), (0, 0, 1.4), 70), 'head': ((-2.4, -6.6, 5.2), (.5, 0, 7.6), 60)}
def plain(name, tone, rough=.8):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = rgb(tone); b.inputs['Roughness'].default_value = rough; return m
def plane(v, mat): me = bpy.data.meshes.new('p'); me.from_pydata(v, [], [(0, 1, 2, 3)]); me.materials.append(mat); o = bpy.data.objects.new('p', me); bpy.context.collection.objects.link(o)
def stage(what):
    L = scene.lamp
    if what == 'map':
        map_.show(); plane([(-9, -8, 0), (9, -8, 0), (9, 8, 0), (-9, 8, 0)], plain('floor', '5c5a52', .6)); plane([(-9, 8, 0), (9, 8, 0), (9, 8, 4), (-9, 8, 4)], plain('wall', '6a6a60')); plane([(-9, -8, 0), (-9, 8, 0), (-9, 8, 4), (-9, -8, 4)], bpy.data.materials['wall'])
        for x, y in ((-2, 1), (2, 1), (-2, -1), (2, -1)): L('AREA', (x, y, 4.2), 'fff0d8', 85, 1.2, (x, y, 0))
        L('AREA', (-7, 5, 3.4), 'b4ccdf', 190, 2, (0, 0, .5)); L('AREA', (7, 4, 3.4), 'ffc68c', 150, 2, (0, 0, .5)); L('AREA', (0, -7, 3.6), 'd8e0e4', 130, 3, (0, -2, .5))
        for s in (-1, 1): L('AREA', (0, s * 2.22, .50), 'ffb45c', 10, 6.4, (0, 0, .40), high=.03); L('AREA', (s * 3.42, 0, .50), 'ffb45c', 7, 4.0, (0, 0, .40), high=.03)
    elif what == 'sign': plane([(-6, .5, -3), (6, .5, -3), (6, .5, 4), (-6, .5, 4)], plain('wall', '6a6a60')); L('AREA', (-3, -4, 4), 'cfe0ec', 90, 2, (0, 0, .8)); L('AREA', (4, -4, 0), 'ffd0a0', 40, 2, (0, 0, .8)); [L('POINT', (x, -.32, 1.05), 'ffb868', 4, .1) for x in np.linspace(-1.7, 1.7, 6)]; L('AREA', (0, -.22, .22), 'ff3a18', 9, 3.2, (0, .1, .22), high=.1)
    elif what == 'plates': plane([(-6, 0, -3), (6, 0, -3), (6, 0, 4), (-6, 0, 4)], plain('wall', '6a6a60')); L('AREA', (-2, -3, 4), 'ffe6c8', 110, 1, (0, 0, 1)); L('AREA', (3, -3, 1), 'c4d8e4', 50, 2, (0, 0, 1))
    elif what == 'cab':
        import cab; from mathutils import Matrix; o = bpy.data.objects.get('wheel')
        if o: o.matrix_world = Matrix.Translation(cab.HUB) @ Matrix.Rotation(math.radians(cab.LEAN), 4, 'X')
        cab.stage(L, plane, plain)
    else:
        import signs; signs.stage(L, plane, plain)
