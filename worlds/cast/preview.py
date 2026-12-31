"""A look at a person before the game: blender -b -P worlds/cast/preview.py -- <looks.npz> <picture_%s.png> <size> <view> ...

A view is the angle in degrees, and after a comma the name of a face movement: ``35`` or ``0,Aah``.
Each piece of the file has points, faces, uv and normals, and the names of its pictures. A piece without pictures is clay.
"""
import math
import os
import sys

import bpy
import mathutils
import numpy as np

SPAN, MIDDLE = (float(v) for v in os.environ.get("CAST_VIEW", ".36 1.685").split())     # metres that the picture shows, and how high its middle is


def material(name, colour, normal):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    skin = nodes['Principled BSDF']
    skin.inputs['Roughness'].default_value = .6
    if not colour:
        skin.inputs['Base Color'].default_value = .5, .5, .5, 1
        return m
    picture = nodes.new('ShaderNodeTexImage')
    picture.image = bpy.data.images.load(colour)
    links.new(picture.outputs['Color'], skin.inputs['Base Color'])
    links.new(picture.outputs['Alpha'], skin.inputs['Alpha'])
    bump = nodes.new('ShaderNodeTexImage')
    bump.image = bpy.data.images.load(normal)
    bump.image.colorspace_settings.name = 'Non-Color'
    turn = nodes.new('ShaderNodeNormalMap')
    links.new(bump.outputs['Color'], turn.inputs['Color'])
    links.new(turn.outputs['Normal'], skin.inputs['Normal'])
    return m


def thing(store, name, move):
    said = lambda what: store[f'{name}/{what}']
    points = said('points').copy()
    if f'{name}/move {move}' in store.files:
        points += said(f'move {move}')
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], said('faces').tolist())
    layer = mesh.uv_layers.new()
    layer.data.foreach_set('uv', said('uv')[said('faces').ravel()].astype('f').ravel())
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices(said('normals').tolist())
    mesh.materials.append(material(name, *(str(p) for p in said('pictures'))))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))


def aim(thing, at, target):
    thing.location = at
    thing.rotation_euler = (target - at).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(thing)


def lamp(at, middle, watts, size, colour):
    light = bpy.data.lights.new('lamp', 'AREA')
    light.energy, light.size, light.color = watts, size, colour
    aim(bpy.data.objects.new('lamp', light), middle + mathutils.Vector(at), middle)


def main(source, target, size, *views):
    store = np.load(source)
    names = sorted({n.split('/')[0] for n in store.files})
    for view in views:
        yaw, _, move = view.partition(',')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.samples, scene.cycles.transparent_max_bounces = 48, 32
        scene.render.threads_mode, scene.render.threads = 'FIXED', 8
        scene.render.resolution_x = scene.render.resolution_y = int(size)
        scene.world = bpy.data.worlds.new('world')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs[0].default_value = .1, .11, .13, 1
        for name in names:
            thing(store, name, move)
        middle = mathutils.Vector((0, .02, MIDDLE))
        lamp((-.5, .6, .5), middle, 6, .3, (1, .95, .87))
        lamp((.7, .5, .1), middle, 1.6, .4, (.8, .9, 1))
        lamp((.2, -.7, .5), middle, 4, .3, (1, 1, 1))
        camera = bpy.data.cameras.new('camera')
        camera.type, camera.ortho_scale, camera.clip_start = 'ORTHO', SPAN, .01
        way = mathutils.Vector((math.sin(math.radians(float(yaw))), math.cos(math.radians(float(yaw))), 0))
        eye = bpy.data.objects.new('camera', camera)
        aim(eye, middle + way, middle)
        scene.camera = eye
        scene.render.filepath = target % view.replace(',', '-')
        bpy.ops.render.render(write_still=True)


main(*sys.argv[sys.argv.index('--') + 1:])
