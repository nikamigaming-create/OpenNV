"""Take the map of the pitch film out of Blender as plain triangles, one group per paint.

blender -b --factory-startup -t 4 -P export.py -- <pieces.npz>
"""
import sys
from pathlib import Path
import bpy
import numpy as np

TABLE = Path(__file__).resolve().parents[1] / 'pitch/table.py'
exec(compile(TABLE.read_text(encoding='utf-8').split('# ------------------------------------------------------------ light and flight')[0], str(TABLE), 'exec'))

LEFT_OUT = {'Bench'}
# The signs of the room stand upright, each around its own middle.
for text, size in (('OpenNV', 100), ('BY FILTHY CASUALS', 30), ('GARAGE', 15), ('KENNEL', 15), ('CREW', 15), ('WORKSHOP', 15), ('THE LONG HAUL', 13)):
    o = words(text, -96, 38, size, paint('Sign ' + text, (1., .55, .16), glow=5)); o.location, o.rotation_euler = (0, 0, 0), (math.pi / 2, 0, 0); o.data.extrude, o.data.bevel_depth = size * .03, 0
for o in scene.objects:
    if o.type == 'FONT': o.data.resolution_u, o.data.bevel_resolution, o.data.bevel_depth = 3, 0, 0
    if o.type == 'CURVE': o.data.bevel_resolution = 0
eyes = bpy.context.evaluated_depsgraph_get()
groups = {}
for o in scene.objects:
    if o.type not in ('MESH', 'CURVE', 'FONT') or o.name.split('.')[0] in LEFT_OUT: continue
    if o.type == 'FONT' and o.data.materials[0].name.startswith('Run'): continue      # the film's captions, not part of the map
    seen = o.evaluated_get(eyes); me = seen.to_mesh()
    if not me.loop_triangles: me.calc_loop_triangles()
    count = len(me.loop_triangles)
    if not count: continue
    corners = np.empty(count * 3, 'i4'); me.loop_triangles.foreach_get('loops', corners)
    owner = np.empty(len(me.loops), 'i4'); me.loops.foreach_get('vertex_index', owner)
    place = np.empty(len(me.vertices) * 3, 'f4'); me.vertices.foreach_get('co', place); place = place.reshape(-1, 3)
    normal = np.empty(len(me.loops) * 3, 'f4'); me.corner_normals.foreach_get('vector', normal); normal = normal.reshape(-1, 3)
    turn = np.array(o.matrix_world); spin = np.linalg.inv(turn[:3, :3]).T
    m = me.materials[0]; paint_ = m.node_tree.nodes['Principled BSDF'].inputs
    colour = np.tile(np.array(paint_['Base Color'].default_value[:3], 'f4'), (count * 3, 1))
    if 'Soil' in me.color_attributes:
        soil_ = np.empty(len(me.vertices) * 4, 'f4'); me.color_attributes['Soil'].data.foreach_get('color', soil_)
        colour = soil_.reshape(-1, 4)[owner[corners], :3]
    v = place[owner[corners]] @ turn[:3, :3].T + turn[:3, 3]; n = normal[corners] @ spin.T
    rows = groups.setdefault(m.name, [float(paint_['Emission Strength'].default_value), [], [], []])
    rows[1].append(v); rows[2].append(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)); rows[3].append(colour)
    seen.to_mesh_clear()

out = {}
for name, (glow, v, n, c) in groups.items():
    v, n, c = (np.concatenate(k).astype('f4') for k in (v, n, c))
    rows, back = np.unique(np.round(np.c_[v, n, c], 4), axis=0, return_inverse=True)
    t = back.reshape(-1, 3); t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    out[name + '|v'], out[name + '|t'], out[name + '|glow'] = rows.astype('f4'), t.astype('i4'), np.array(glow)
    print(f'{name}: {len(rows)} points, {len(t)} triangles, glow {glow}')

# The ways themselves, for what drives on them.
def way(places, lift=.16, dense=26):
    points = np.stack(lay(*np.array(places).T), 1); rows = []
    for i in range(len(points) - 1):
        p = [points[max(0, i - 1)], points[i], points[i + 1], points[min(len(points) - 1, i + 2)]]
        for t in np.linspace(0, 1, dense, endpoint=i == len(points) - 2):
            rows.append(.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3))
    rows = np.array(rows); return np.c_[rows, ground(rows[:, 0], rows[:, 1]) + lift]
for name, _, ways in RUNS: out['way|' + name] = way(ways[0][:-1] + ways[1])
out['way|West'] = way([(-122.3, 37.7), (-119.8, 36.6), (-118.2, 34.6), (-115.6, 35.8), (-114.05, 35.19)])
for name, lon, lat in (('Vault 13', -118.4, 36.0), ('Arroyo', -121.3, 43.2), ('Mojave', -115.1, 36.2), ('Capital', -77.0, 38.9), ('Tactics', -88.6, 41.2)): out['place|' + name] = np.array(high_at(lon, lat))
np.savez_compressed(sys.argv[sys.argv.index('--') + 1], **out)
