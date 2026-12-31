"""Pictures of things that are built, by day or by night: python export here, Blender there.

python look.py export <module>:<function> <file.npz>
blender -b -P look.py -- <file.npz> <folder of the materials> <picture folder> <width> [night] <view>...    A view is as in animals/look.py
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SHINES = {'lamplight': (1., .52, .20, 1), 'neon': (1., .10, .42, 1), 'flame': (1., .50, .16, 1), 'egg': (.55, .85, .08, 1)}


def export(which, out):
    import importlib
    sys.path[:0] = [str(HERE.parent), str(HERE)]
    module, name = which.split(':')
    made = getattr(importlib.import_module(module), name)()
    b, loose = made if isinstance(made, tuple) else (made, {})
    for at, part in loose.values(): b.add(part, at)
    tables = {}
    for m in b.meshes():
        name = Path(m.skin.diffuse.replace('\\', '/')).stem
        for key, value in (('v', m.v / 70), ('n', m.n), ('uv', m.uv), ('t', m.t), ('c', m.c[:, 0])): tables[f'{name}/{key}'] = value
    np.savez(out, **tables)
    print(f'{which}: {b.count()} triangles, {len(b.pieces)} materials')


def main():
    import bpy
    from mathutils import Vector
    file, materials, out, width, *views = sys.argv[sys.argv.index('--') + 1:]
    night, width = views[0] == 'night', int(width)
    for thing in list(bpy.data.objects): bpy.data.objects.remove(thing)
    tables = np.load(file)
    for name in sorted({k.split('/')[0] for k in tables.files}):
        v, uv, t, c = (tables[f'{name}/{k}'] for k in ('v', 'uv', 't', 'c'))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(v.tolist(), [], t.tolist())
        mesh.uv_layers.new().data.foreach_set('uv', (uv[t.ravel()] * (1, -1)).astype('f4').ravel())
        shade = mesh.color_attributes.new('shade', 'FLOAT_COLOR', 'POINT')
        shade.data.foreach_set('color', np.repeat(np.c_[c], 4, 1).astype('f4').ravel())
        mesh.shade_smooth()
        mesh.normals_split_custom_set_from_vertices(tables[f'{name}/n'].tolist())
        stuff = bpy.data.materials.new(name)
        stuff.use_nodes = True
        nodes, links = stuff.node_tree.nodes, stuff.node_tree.links
        skin = nodes['Principled BSDF']
        images = {}
        leaves = not (Path(materials) / f'{name}_n.dds').exists()
        for ending in ('', '' if leaves else '_n'):
            n = nodes.new('ShaderNodeTexImage')
            n.image = bpy.data.images.load(str(Path(materials).resolve() / f'{name}{ending}.dds'))
            if ending: n.image.colorspace_settings.name = 'Non-Color'
            images[ending] = n
        dark, many = nodes.new('ShaderNodeVertexColor'), nodes.new('ShaderNodeMixRGB')
        dark.layer_name, many.blend_type, many.inputs[0].default_value = 'shade', 'MULTIPLY', 1
        links.new(images[''].outputs[0], many.inputs[1]), links.new(dark.outputs[0], many.inputs[2]), links.new(many.outputs[0], skin.inputs['Base Color'])
        if leaves:                                                         # a card with holes and no relief
            links.new(images[''].outputs[1], skin.inputs['Alpha'])
            skin.inputs['Roughness'].default_value = .8
            mesh.materials.append(stuff)
            bpy.context.collection.objects.link(bpy.data.objects.new(name, mesh))
            continue
        parts, turned, whole, bump, gloss = (nodes.new(k) for k in ('ShaderNodeSeparateColor', 'ShaderNodeMath', 'ShaderNodeCombineColor', 'ShaderNodeNormalMap', 'ShaderNodeMapRange'))
        turned.operation, turned.inputs[0].default_value = 'SUBTRACT', 1
        links.new(images['_n'].outputs[0], parts.inputs[0]), links.new(parts.outputs[1], turned.inputs[1])
        for a, k in ((parts.outputs[0], 0), (turned.outputs[0], 1), (parts.outputs[2], 2)): links.new(a, whole.inputs[k])
        links.new(whole.outputs[0], bump.inputs['Color']), links.new(bump.outputs[0], skin.inputs['Normal'])
        gloss.inputs['To Min'].default_value, gloss.inputs['To Max'].default_value = .9, .18
        links.new(images['_n'].outputs[1], gloss.inputs['Value']), links.new(gloss.outputs[0], skin.inputs['Roughness'])
        if name in ('hull', 'steel', 'turquoise', 'red', 'rust'): skin.inputs['Metallic'].default_value = .35
        if name in SHINES:
            for wire in list(skin.inputs['Base Color'].links): links.remove(wire)
            skin.inputs['Emission Color'].default_value, skin.inputs['Emission Strength'].default_value = SHINES[name], 70. if night else 6.
        mesh.materials.append(stuff)
        bpy.context.collection.objects.link(bpy.data.objects.new(name, mesh))
    bpy.ops.mesh.primitive_plane_add(size=400)
    water = bpy.data.materials.new('water')
    water.use_nodes = True
    w = water.node_tree.nodes['Principled BSDF']
    w.inputs['Base Color'].default_value, w.inputs['Roughness'].default_value = (.012, .022, .024, 1), .08
    ripple, relief = water.node_tree.nodes.new('ShaderNodeTexNoise'), water.node_tree.nodes.new('ShaderNodeBump')
    ripple.inputs['Scale'].default_value, relief.inputs['Strength'].default_value = 260, .12
    if night: ripple.inputs['Scale'].default_value, relief.inputs['Strength'].default_value, relief.inputs['Distance'].default_value = 1.6, .5, .12
    water.node_tree.links.new(ripple.outputs[0], relief.inputs['Height']), water.node_tree.links.new(relief.outputs[0], w.inputs['Normal'])
    bpy.context.object.data.materials.append(water)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy, sun.data.angle, sun.rotation_euler = (.20 if night else 3.4), .03, (math.radians(50), math.radians(8), math.radians(140))
    bpy.context.collection.objects.link(sun)
    if night:                                                              # thin mist, so that light can be seen in the air
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 40, 24.9))
        air = bpy.context.object
        air.scale = 260, 260, 50
        mist = bpy.data.materials.new('mist')
        mist.use_nodes = True
        nodes = mist.node_tree.nodes
        nodes.remove(nodes['Principled BSDF'])
        scatter = nodes.new('ShaderNodeVolumeScatter')
        scatter.inputs['Density'].default_value, scatter.inputs['Anisotropy'].default_value = .006, .35
        mist.node_tree.links.new(scatter.outputs[0], nodes['Material Output'].inputs['Volume'])
        air.data.materials.append(mist)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background'].inputs
    sky[0].default_value, sky[1].default_value = (.55, .66, .80, 1), .02 if night else .7
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = 'CYCLES', 160 if night else 40, True
    try:
        cards = bpy.context.preferences.addons['cycles'].preferences
        cards.compute_device_type = 'OPTIX'
        cards.get_devices()
        for card in cards.devices: card.use = card.type == 'OPTIX'
        scene.cycles.device = 'GPU'
    except Exception as trouble: print('no graphics card:', trouble)
    scene.cycles.transparent_max_bounces, scene.cycles.max_bounces = 96, 8  # one looks through many leaves
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 90
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    bpy.context.collection.objects.link(eye)
    scene.camera = eye
    for view in views[night:]:
        name, at, to, lens = view.split(':')
        at, to = (Vector(map(float, v.split(','))) for v in (at, to))
        eye.location, eye.data.lens, eye.data.clip_start = at, float(lens), .02
        eye.rotation_euler = (to - at).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = width, round(width * .62)
        scene.render.filepath = str(Path(out).resolve() / f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__': export(*sys.argv[2:]) if sys.argv[1] == 'export' else main()
