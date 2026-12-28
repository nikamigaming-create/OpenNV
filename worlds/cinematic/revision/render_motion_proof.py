"""Render short, native-frame-rate review ranges from the saved revision scene."""

from pathlib import Path
import sys

import bpy


output = Path(sys.argv[sys.argv.index('--') + 1])
output.mkdir(exist_ok=True)
scene = bpy.context.scene
scene.render.resolution_percentage = 55
scene.eevee.taa_render_samples = 14
effects = [obj for obj in scene.objects if obj.name.startswith((
    'Roadster tread dust ', 'Pine valley / ', 'Capital / distant dust ',
))]
ranges = [('goodsprings', 35, 62), ('crew', 126, 164), ('springvale', 576, 607), ('capital', 691, 715)]

for name, first, last in ranges:
    for effect in effects:
        effect.hide_render = name != 'crew'
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        scene.render.filepath = str(output / f'{name}_{frame:04d}.jpg')
        bpy.ops.render.render(write_still=True)
