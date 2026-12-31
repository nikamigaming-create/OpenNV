"""Add local tire wake and region-specific atmospheric depth to the revision."""

from random import Random

import bpy
from mathutils import Vector

from crossing_rig import new_mesh, linear
from crossing_world import Batch, road_height


def atmosphere(name, position, size, density, color):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.remove(nodes['Principled BSDF'])
    volume = nodes.new('ShaderNodeVolumePrincipled')
    volume.inputs['Color'].default_value = (*color, 1.)
    volume.inputs['Anisotropy'].default_value = .31
    coordinates = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.4
    noise.inputs['Detail'].default_value = 2.4
    links.new(coordinates.outputs['Generated'], noise.inputs['Vector'])
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(coordinates.outputs['Generated'], split.inputs[0])
    taper = nodes.new('ShaderNodeValToRGB')
    taper.color_ramp.elements[0].position = .01
    taper.color_ramp.elements[0].color = (0, 0, 0, 1)
    taper.color_ramp.elements.new(.19).color = (1, 1, 1, 1)
    taper.color_ramp.elements[2].position = .74
    taper.color_ramp.elements[2].color = (0, 0, 0, 1)
    links.new(split.outputs['Z'], taper.inputs[0])
    multiply = nodes.new('ShaderNodeMath')
    multiply.operation = 'MULTIPLY'
    links.new(taper.outputs['Color'], multiply.inputs[0])
    links.new(noise.outputs['Fac'], multiply.inputs[1])
    power = nodes.new('ShaderNodeMath')
    power.operation = 'MULTIPLY'
    power.inputs[1].default_value = density
    links.new(multiply.outputs[0], power.inputs[0])
    links.new(power.outputs[0], volume.inputs['Density'])
    links.new(volume.outputs['Volume'], nodes['Material Output'].inputs['Volume'])
    box = Batch(name, material)
    box.box(position, size)
    obj = box.object()
    obj.display_type = 'WIRE'
    return obj


def dust_card(name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.surface_render_method = 'DITHERED'
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.remove(nodes['Principled BSDF'])
    uv = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 4.6
    noise.inputs['Detail'].default_value = 3.5
    links.new(uv.outputs['UV'], noise.inputs['Vector'])
    radius = nodes.new('ShaderNodeVectorMath')
    radius.operation = 'DISTANCE'
    radius.inputs[1].default_value = (.5, .5, 0.)
    links.new(uv.outputs['UV'], radius.inputs[0])
    taper = nodes.new('ShaderNodeValToRGB')
    taper.color_ramp.interpolation = 'EASE'
    taper.color_ramp.elements[0].position = .08
    taper.color_ramp.elements[0].color = (1, 1, 1, 1)
    taper.color_ramp.elements[1].position = .50
    taper.color_ramp.elements[1].color = (0, 0, 0, 1)
    links.new(radius.outputs['Value'], taper.inputs[0])
    shape = nodes.new('ShaderNodeMath')
    shape.operation = 'MULTIPLY'
    links.new(taper.outputs['Color'], shape.inputs[0])
    links.new(noise.outputs['Fac'], shape.inputs[1])
    alpha = nodes.new('ShaderNodeMath')
    alpha.operation = 'MULTIPLY'
    links.new(shape.outputs[0], alpha.inputs[0])
    transparent = nodes.new('ShaderNodeBsdfTransparent')
    scatter = nodes.new('ShaderNodeBsdfDiffuse')
    scatter.inputs['Color'].default_value = (.34, .195, .089, 1)
    mix = nodes.new('ShaderNodeMixShader')
    links.new(alpha.outputs[0], mix.inputs[0])
    links.new(transparent.outputs[0], mix.inputs[1])
    links.new(scatter.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes['Material Output'].inputs['Surface'])
    obj = new_mesh(name, [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], material)
    uv_layer = obj.data.uv_layers.new()
    for loop, uv_pos in zip(uv_layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = uv_pos
    return obj, alpha.inputs[1]


def tire_wake(scene, wheels, shots):
    rng = Random(8051)
    sources = [w for w in wheels.values() if not w['front']]
    spawned = []
    for first, last in shots[:2]:
        for birth in range(first + 3, last - 18, 8):
            scene.frame_set(birth)
            source = sources[0 if birth % 3 else 1]
            tread = source['tread_mesh']
            matrix = tread.matrix_world.copy()
            contact = min((matrix @ v.co for v in tread.data.vertices), key=lambda p: p.z)
            contact.z = road_height(contact.x, contact.y) + .053
            plume, opacity = dust_card(f'Roadster tread dust {birth:04d}')
            wake = scene.camera.matrix_world.copy()
            wind = Vector((rng.uniform(-.21, .39), rng.uniform(-1.31, -.68), .19))
            peak = rng.uniform(.34, .64)
            for age, fade, spread in ((0, 0, .09), (4, peak, .24), (11, peak * .75, .50), (20, 0, .81)):
                at = birth + age
                scene.frame_set(at)
                plume.location = contact + wind * (age / 20)
                camera = scene.camera.matrix_world if scene.camera else wake
                plume.rotation_euler = (camera.translation - plume.location).to_track_quat('Z', 'Y').to_euler()
                plume.scale = (spread * 1.65, spread * .72, 1)
                for prop in ('location', 'rotation_euler', 'scale'):
                    plume.keyframe_insert(prop, frame=at)
                opacity.default_value = fade
                opacity.keyframe_insert('default_value', frame=at)
            linear(plume)
            spawned.append(plume)
    return spawned


def regional_effects(scene, wheels, shots):
    pine = atmosphere('Pine valley / broken sunlit air', (19, 340, 30), (137, 204, 57), .0041, (.67, .77, .73))
    capital = atmosphere('Capital / distant dust between ridges', (4, 1286, 42), (407, 265, 89), .0034, (.70, .59, .47))
    return [pine, capital, *tire_wake(scene, wheels, shots)]
