# blender -b -P parts.py -- <out.png> <glb> [<glb> ...]: each gun closed, worked, with its feed half out, and without it from below; one row a gun
import bpy, sys, json, math
from mathutils import Matrix, Vector
out, *glbs = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
def load(glb, h, where, work=0, feed=0, turn=None, hide=()):
    done = 'origin' not in h; m = 1 if done else h['origin'][2]; before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=glb); new = [o for o in bpy.data.objects if o not in before]; top = [o for o in new if o.parent is None][0]
    flip = -1 if json.load(open(glb[:-3] + 'json'))['left'] and not h.get('true') else 1
    way = lambda q: Vector((q[0] * m * flip, -(q[2] if len(q) > 2 else 0) * .001, -q[1] * m)); f = h['feed']; w = h.get('work')
    if done: way = lambda q: Vector((q[0], -q[2], q[1]))
    for o in new:
        n = o.name.split('.')[0]
        if o is top: continue
        if w and n == w['piece']:
            if w.get('degrees'):
                p = w['pivot']; g = h.get('origin', (0, 0)); at = way(p) if done else way((p[0] - g[0], p[1] - g[1], *p[2:])); ax = w['axis']; o.matrix_basis = Matrix.Translation(at) @ Matrix.Rotation(math.radians(w['degrees'] * work), 4, Vector((ax[0], -ax[2], ax[1]))) @ Matrix.Translation(-at) @ o.matrix_basis
            else:
                if w.get('lift'): at = way(w['pivot']); o.matrix_basis = Matrix.Translation(at) @ Matrix.Rotation(math.radians(w['lift'] * min(1, work / .2)), 4, 'X') @ Matrix.Translation(-at) @ o.matrix_basis
                o.location += way(w['way']) * max(0, (work - .2) / .8 if w.get('lift') else work)
        if n in (f['piece'], 'round'): o.location += way(f['way']) * feed
        if n in hide: o.hide_render = True
    top.matrix_world = Matrix.Translation(where) @ (turn or Matrix()) @ top.matrix_world; print('PIECES', glb.split('/')[-1], sorted(o.name for o in new))
reals = [json.load(open(q[:-3] + 'json'))['real'] for q in glbs]; WIDE = max(.32, max(reals) * 1.12); TALL = max(.3, WIDE * .5); ROW = TALL * (2 if WIDE > .5 else 1); COLS = 2 if WIDE > .5 else 4
for r, glb in enumerate(glbs):
    i = json.load(open(glb[:-3] + 'json')); h = i.get('worked') or i['handling']; z = -r * ROW; p = h['feed']['piece']; opens = 1 if h['feed'].get('open') else 0
    load(glb, h, Vector((0, 0, z))); load(glb, h, Vector((WIDE, 0, z)), 1); load(glb, h, Vector((0 if WIDE > .5 else 2 * WIDE, 0, z - (TALL if WIDE > .5 else 0))), opens, .75); load(glb, h, Vector((WIDE if WIDE > .5 else 3 * WIDE, 0, z - (TALL if WIDE > .5 else 0))), 1, 0, Matrix.Rotation(-math.pi / 2 + .5, 4, 'X'), (p, 'round'))
sc = bpy.context.scene; cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; n = len(glbs); high = ROW * n; full = WIDE * COLS + .06; cam.data.ortho_scale = max(full, high); cam.location = (WIDE * (COLS - 1) / 2 + max(reals) * .3, -3, TALL * .5 - high / 2 - .02); cam.rotation_euler = (math.pi / 2, 0, 0); sc.camera = cam
sc.render.engine = 'BLENDER_WORKBENCH'; y = sc.display.shading; y.light = 'STUDIO'; y.color_type = 'MATERIAL'; y.show_cavity = True; y.cavity_type = 'BOTH'; y.show_shadows = True
P = json.load(open('D:/code/OpenNV/local/weapon-models/palette.json'))
for mat in bpy.data.materials:
    c = P.get(mat.name.split('.')[0])
    if c: mat.diffuse_color = (*[min(1, (x / 255) ** 1.5 * 1.3 + .02) for x in c[:3]], 1)
sc.world = bpy.data.worlds.new('w'); sc.world.color = (.35, .36, .34); sc.render.resolution_x, sc.render.resolution_y = 1800, int(1800 * high / full) + 20; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
