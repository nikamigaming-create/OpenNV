"""Moves some nodes of a finished blend into one of their own, so that neither grows too large. The model for the game stays whole.

    blender -b --python split.py -- film_ruined_room _city house city city_ground
"""
import os
import sys

import bpy

title, ending, *names = sys.argv[sys.argv.index('--') + 1:]
path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'art', 'classic', 'films', title)
rest = path + '.rest.blend'
bpy.context.preferences.filepaths.save_version = 0
for target, inside in ((path + ending + '.blend', True), (rest, False)):
    bpy.ops.wm.open_mainfile(filepath=path + '.blend')
    missing = set(names) - {thing.name for thing in bpy.data.objects}
    if missing:
        sys.exit(f'{title} was split already or never had {sorted(missing)}; nothing written')
    for thing in list(bpy.data.objects):
        if (thing.name in names) != inside:
            bpy.data.objects.remove(thing)
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=target, compress=True, copy=True)
    print('BLEND', os.path.basename(target), sorted(o.name for o in bpy.data.objects), f'{os.path.getsize(target) / 1e6:.1f} MB')
os.replace(rest, path + '.blend')
