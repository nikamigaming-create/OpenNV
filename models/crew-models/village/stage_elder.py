"""The Elder in her chair as the film shows her, to try out how she holds herself. Pictures go to out/.

    blender -b -t 4 -P stage_elder.py -- wide,face
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elder_hood import *

# In degrees, as the film has them: X below zero bends forward, Y turns to her left, Z leans to her left.
SUNK = {
    'Bip01 Spine': (-3, 0, 2),
    'Bip01 Spine1': (-7, 0, 2),
    'Bip01 Spine2': (-9, 3, 2),
    'Bip01 L Clavicle': (0, 0, 4),
    'Bip01 R Clavicle': (0, 0, 5),
    'Bip01 Neck': (-8, 3, 0),
    'Bip01 Head': (13, 2, -5),
    'Bip01 L UpperArm': (26, 13, -68),
    'Bip01 L Forearm': (35, -2, 33),
    'Bip01 L Hand': (4, 11, -31),
    'Bip01 R UpperArm': (8, -35, 56),
    'Bip01 R Forearm': (38, 9, -39),
    'Bip01 R Hand': (21, -23, 31),
}
TO_BLENDER = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)


def euler(way):
    """The game's order: first about Z, then X, then Y."""
    x, y, z = np.radians(way)
    X = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    Y = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Z = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return TO_BLENDER @ Y @ X @ Z @ TO_BLENDER.T


def bearing(who, world, turns):
    """The pose with every joint turned about the axes of the whole body, and all that hangs on it taken along."""
    moved, after = {}, {}
    for name, parent, _ in who.bones:
        own = np.eye(4)
        if name in turns:
            own[:3, :3] = euler(turns[name])
            joint = world[name][:3, 3]
            own[:3, 3] = joint - own[:3, :3] @ joint
        moved[name] = moved.get(parent, np.eye(4)) @ own
        after[name] = moved[name] @ world[name]
    return after


def lamp(at, aim, power, colour, size=.05, wide=40):
    made = bpy.data.lights.new('lamp', 'SPOT')
    made.energy, made.color, made.shadow_soft_size, made.spot_size = power, colour, size, math.radians(wide)
    thing = bpy.data.objects.new('lamp', made)
    bpy.context.collection.objects.link(thing)
    thing.location = at
    thing.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()


def seated(turns):
    who = Person('elder')
    pieces, atlas = hood()
    world = bearing(who, who.world('sit'), turns)
    who.world = lambda pose, _turns=None: world
    who.show('sit')
    # The importer has to run before our own materials are made.
    others = dress()
    bpy.ops.import_scene.gltf(filepath=ROOT + '/runtime/assets/classic/props/film_bone_chair.glb')
    for thing in bpy.context.selected_objects:
        if thing.parent is None:
            thing.rotation_mode = 'XYZ'
            thing.rotation_euler[2] += math.pi
    wool = {'wool': surface('elder_hood', atlas)}
    for piece in pieces: wear(piece, who, world, wool)
    for piece in others: wear(piece, who, world, piece.materials)
    for bone in ('Bip01 Head', 'Bip01 L Hand', 'Bip01 R Hand', 'Bip01 L Forearm', 'Bip01 R Forearm'): print(bone, (world[bone][:3, 3] * .0142875).round(3))
    return world


if __name__ == '__main__':
    clear()
    studio((960, 540), samples=48)
    for thing in list(bpy.data.objects):
        if thing.type == 'LIGHT' or thing.name == 'floor': bpy.data.objects.remove(thing)
    bright = float(os.environ.get('BRIGHT', '.02'))
    bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value = bright
    world = seated(SUNK)
    face = Vector(world['Bip01 Head'][:3, 3] * .0142875) + Vector((0, .06, .06))
    # The camera looks at her along -Y, so its left is her right hand, at +X.
    lamp(face + Vector((.85, 1.55, 1.25)), face - Vector((0, 0, .06)), 150, (1, .74, .48))
    lamp(face + Vector((-1.0, 1.9, .9)), face, 90, (.62, .74, 1))
    shots = {'wide': (Vector((0, 2.9, 1.25)), Vector((0, 0, .95)), 45), 'face': (face + Vector((-.16, 1.02, -.04)), face + Vector((-.12, 0, .01)), 52), 'side': (Vector((2.2, .6, 1.2)), Vector((0, 0, .9)), 40)}
    for name in sys.argv[sys.argv.index('--') + 1].split(','):
        at, aim, lens = shots[name]
        shoot(f'{HERE}/out/seat_{name}.png', aim, at, lens, (960, 540))
