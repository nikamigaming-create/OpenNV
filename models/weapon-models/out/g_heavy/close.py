# close.py -- <tmpdir> <glb> <views json>: view = [work, feed, trigger, spin, hide, (dx,dy,dz) from which side in game space, (x,y,z) centre in game space, span]
import bpy, sys, json, math
from mathutils import Matrix, Vector
tmp, glb, views = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); h = json.load(open(glb[:-3] + 'json')); raw = h['handling']; h = h['worked']
way = lambda q: Vector((q[0], -q[2], q[1])); obs = [o for o in bpy.data.objects if o.parent]; home = {o.name: o.matrix_basis.copy() for o in obs}
about = lambda p, d, ax: Matrix.Translation(way(p)) @ Matrix.Rotation(math.radians(d), 4, way(ax)) @ Matrix.Translation(-way(p))
sc = bpy.context.scene; cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.clip_start = .001
sc.render.engine = 'BLENDER_WORKBENCH'; y = sc.display.shading; y.light = 'STUDIO'; y.color_type = 'MATERIAL'; y.show_cavity = True; y.cavity_type = 'BOTH'; y.show_backface_culling = False
P = json.load(open('D:/code/OpenNV/local/weapon-models/palette.json'))
for mat in bpy.data.materials:
    c = P.get(mat.name.split('.')[0])
    if c: mat.diffuse_color = (*[min(1, (x / 255) ** 1.5 * 1.3 + .02) for x in c[:3]], 1)
sc.world = bpy.data.worlds.new('w'); sc.world.color = (.35, .36, .34); sc.render.resolution_x, sc.render.resolution_y = 900, 600
for i, (work, feed, trig, spin, hide, frm, at, span) in enumerate(json.loads(views)):
    for o in obs:
        n = o.name; m = Matrix(); o.hide_render = n in hide; w = h.get('work')
        if w and n == w['piece']: m = about(w['pivot'], w['degrees'] * work, w['axis']) if w.get('degrees') else Matrix.Translation(way(w['way']) * work)
        if n in (h['feed']['piece'], 'round'): m = Matrix.Translation(way(h['feed']['way']) * feed)
        if n == 'trigger': m = about(h['trigger']['pivot'], -h['trigger']['turn'] * trig, (0, 0, 1))
        if n == 'barrels': b = [v.co for v in o.data.vertices]; lo, hi = [min(v[k] for v in b) for k in range(3)], [max(v[k] for v in b) for k in range(3)]; m = Matrix.Translation((0, 0, (lo[2] + hi[2]) / 2)) @ Matrix.Rotation(math.radians(spin), 4, 'X') @ Matrix.Translation((0, 0, -(lo[2] + hi[2]) / 2))
        o.matrix_basis = m @ home[n]
    d = way(frm).normalized(); cam.location = way(at) + d * 2; cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); cam.data.ortho_scale = span; sc.render.filepath = f'{tmp}/v{i}.png'; bpy.ops.render.render(write_still=True)
if 'spin' in raw: b = [v.co for v in bpy.data.objects['barrels'].data.vertices]; print('PIECES barrels y', min(v.y for v in b), max(v.y for v in b), 'z', min(v.z for v in b), max(v.z for v in b), 'x', min(v.x for v in b))
print('PIECES', json.dumps(h))
