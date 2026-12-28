"""Pictures of a painted animal by daylight: blender -b -P look.py -- <folder> <width> <view> [view]...

A view: name:x,y,z:toward x,y,z:length of the lens[:pose from pose.py]. The folder holds mesh.npz, the pictures, and extras.npz with the parts made apart.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

# The word 'night' before the views takes the daylight away.
folder, width, *views = sys.argv[sys.argv.index('--') + 1:]
folder, width, night = Path(folder).resolve(), int(width), views[0] == 'night'
views, SHINES = views[night:], 2.2 if night else .8
for thing in list(bpy.data.objects): bpy.data.objects.remove(thing)


def painted(name, colour, relief=None, gloss=None, holes=False, light=None):
    stuff = bpy.data.materials.new(name)
    stuff.use_nodes = True
    nodes, links = stuff.node_tree.nodes, stuff.node_tree.links
    skin = nodes['Principled BSDF']

    def picture(file, plain):
        n = nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(str(folder / file))
        if plain: n.image.colorspace_settings.name = 'Non-Color'
        return n.outputs[0]

    links.new(picture(colour, False), skin.inputs['Base Color'])
    if holes: links.new(next(n for n in nodes if n.type == 'TEX_IMAGE').outputs[1], skin.inputs['Alpha'])
    if relief:
        # The game's pictures have their second axis the other way up.
        parts, turn, whole, bump = (nodes.new(k) for k in ('ShaderNodeSeparateColor', 'ShaderNodeMath', 'ShaderNodeCombineColor', 'ShaderNodeNormalMap'))
        turn.operation, turn.inputs[0].default_value = 'SUBTRACT', 1
        links.new(picture(relief, True), parts.inputs[0])
        links.new(parts.outputs[1], turn.inputs[1])
        for a, b in ((parts.outputs[0], 0), (turn.outputs[0], 1), (parts.outputs[2], 2)): links.new(a, whole.inputs[b])
        links.new(whole.outputs[0], bump.inputs['Color'])
        links.new(bump.outputs[0], skin.inputs['Normal'])
    if gloss:
        rough = nodes.new('ShaderNodeMapRange')
        rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = .85, .22
        links.new(picture(gloss, True), rough.inputs['Value'])
        links.new(rough.outputs[0], skin.inputs['Roughness'])
    if light and (folder / light).exists():
        links.new(picture(light, False), skin.inputs['Emission Color'])
        skin.inputs['Emission Strength'].default_value = SHINES
    return stuff


def model(name, data, stuff):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(data['points'].tolist(), [], data['faces'].tolist())
    flat = mesh.uv_layers.new().data
    uv = data['uv'][data['faces'].ravel()] * (1, -1) + (0, 1)
    flat.foreach_set('uv', uv.astype('f4').ravel())
    mesh.shade_smooth()
    mesh.materials.append(stuff)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(thing)
    return thing


things = {}
things['mesh'] = model('skin', np.load(folder / 'mesh.npz'), painted('skin', 'colour.png', 'relief.png', 'gloss.png', light='glow.png'))
if (folder / 'extras.npz').exists(): things['extras'] = model('extras', np.load(folder / 'extras.npz'), painted('extras', 'extras.png', None, 'extras_gloss.png', light='extras_glow.png'))
if (folder / 'quills.npz').exists(): things['quills'] = model('quills', np.load(folder / 'quills.npz'), painted('quills', 'quills.png', 'quills_relief.png', holes=True))

bpy.ops.mesh.primitive_plane_add(size=60)
ground = bpy.data.materials.new('ground')
ground.use_nodes = True
ground.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.17, .16, .15, 1)
ground.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .9
bpy.context.object.data.materials.append(ground)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.data.angle, sun.rotation_euler = 3.6, .03, (math.radians(48), math.radians(8), math.radians(130))
bpy.context.collection.objects.link(sun)
scene = bpy.context.scene
scene.world = bpy.data.worlds.new('sky')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.55, .66, .80, 1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = .7
if night: sun.data.energy, sun.data.color = .10, (.6, .7, 1)
if night: scene.world.node_tree.nodes['Background'].inputs[1].default_value = .025
scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = 'CYCLES', 40, True
scene.view_settings.view_transform = 'AgX'
try:
    cards = bpy.context.preferences.addons['cycles'].preferences
    cards.compute_device_type = 'OPTIX'
    cards.get_devices()
    for card in cards.devices: card.use = card.type == 'OPTIX'
    scene.cycles.device = 'GPU'
except Exception as trouble: print('no graphics card:', trouble)
scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 90
eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
bpy.context.collection.objects.link(eye)
scene.camera = eye
for view in views:
    name, at, to, lens, *pose = view.split(':')
    bent = np.load(folder / f'pose-{pose[0]}.npz') if pose else None
    for part, thing in things.items():
        points = bent[part] if pose else np.load(folder / f'{part}.npz')['points']
        thing.data.vertices.foreach_set('co', points.astype('f4').ravel())
        thing.data.update()
    at, to = (Vector(map(float, v.split(','))) for v in (at, to))
    eye.location, eye.data.lens, eye.data.clip_start = at, float(lens), .01
    eye.rotation_euler = (to - at).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = width, round(width * .62)
    scene.render.filepath = str(folder / f'{name}.jpg')
    bpy.ops.render.render(write_still=True)
