# The old weapons with no match in the later games, traced from their own pictures. Coordinates are those of the picture magnified as noted per weapon.
import bpy, bmesh, math, sys, os, json, struct, zlib
from mathutils import Matrix, Vector
OUT, PICS, ART, *FILES = sys.argv[sys.argv.index('--') + 1:]
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'palette.json')))
LIGHTS = ('gun_glow', 'gun_lamp', 'gun_amber', 'gun_bluelight', 'gun_whitelight')
lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
def material(n):
    m = bpy.data.materials.get(n)
    if m: return m
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*[lin(c / 255) for c in P[n]], 1); b.inputs['Roughness'].default_value = .5; b.inputs['Metallic'].default_value = 0
    if n in LIGHTS: b.inputs['Emission Color'].default_value = b.inputs['Base Color'].default_value; b.inputs['Emission Strength'].default_value = .35
    return m
def curve(pts, steps=5, closed=True, sharp=()):
    """Rounds an outline off: a smooth line through all the points. Points whose index is in sharp stay corners."""
    n = len(pts); out = []
    for i in range(n if closed else n - 1):
        b, c = pts[i], pts[(i + 1) % n]; a = b if i in sharp or (not closed and i == 0) else pts[i - 1]; d = c if (i + 1) % n in sharp or (not closed and i == n - 2) else pts[(i + 2) % n]
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in (0, 1)))
    if not closed: out.append(pts[-1])
    return out
# Seen from in front, the near end of a straight barrel looks fatter in the old picture. Here is how thick each looks along the page and how thick it is:
# the line of the barrel (height at a place, slope), then (place, looks, is).
STRAIGHT = {n: ((200, 211, 0), [(200, 56.5, 60), (600, 100, 63)]) for n in ('minigun', 'avenger_minigun', 'gatling_laser')}
STRAIGHT |= {'vindicator_minigun': ((150, 228, 0), [(150, 79, 82), (560, 112, 86)]), 'combat_shotgun': ((196, 141, .1536), [(196, 28, 29.5), (500, 34, 30)]),
    'rocket_launcher': ((60, 231, -.058), [(100, 27, 27), (176, 37, 43), (222, 42, 50), (300, 53, 52), (400, 64, 53), (480, 79, 54), (524, 86, 58), (560, 98, 70), (614, 107, 84)])}
def curved(x, y):
    """The short sword bends back towards its spine."""
    ux, uy = .791, .612; t, h = (x - 50) * ux + (y - 34) * uy, (x - 50) * uy - (y - 34) * ux; h += 19 * max(0, (t - 180) / 340) ** 2; return 50 + ux * t + uy * h, 34 + uy * t - ux * h
def drawn_out(x, y):
    """The crowbar is seen end on in the old picture. A real one is mostly shaft, with a small tight hook."""
    ax, ay = .7603, -.6496; s, p = (x - 445) * ax + (y - 61) * ay, (x - 445) * -ay + (y - 61) * ax; k = min(1, max(0, (p - 15) / 150)); k = k * k * (3 - 2 * k); s = 68 - (68 - s) * (1.42 + (.6 - 1.42) * k); p = p if p < 30 else 30 + (p - 30) * .66; return 445 + ax * s - ay * p, 61 + ay * s + ax * p
WARP = {'wakizashi': curved, 'crowbar': drawn_out}
def np_array(at, n): v = [0] * n; at.data.foreach_get('value', v); return v
class Gun:
    """Draws in picture coordinates: x along the page, y down it, z towards the viewer in metres. The grip lands on the origin, the barrel along +X and up along +Z of Blender."""
    def __init__(s, name, pid, real, grip, left=False, tilt=0, blade=False):
        s.name, s.pid, s.left, s.blade, s.parts = name, pid, left, blade, []; w, h = struct.unpack('>II', open(f'{PICS}/o{pid}.png', 'rb').read()[16:24]); s.k = min(620 / w, 380 / h); s.w, s.h = w, h; s.off = ((640 - w * s.k) / 2, (400 - h * s.k) / 2); s.m = real / (w * s.k); s.grip = grip; s.tilt = math.radians(tilt)
    # Pieces that move: everything drawn inside "with g.piece('slide'):" becomes a mesh of its own in the finished file, lying where it rests.
    now = None
    def piece(s, name):
        import contextlib
        @contextlib.contextmanager
        def drawing():
            before, s.now = s.now, name
            try: yield
            finally: s.now = before
        return drawing()
    def at(s, x, y, z=0):
        dx, dy = x - s.grip[0], -(y - s.grip[1]); c, q = math.cos(s.tilt), math.sin(s.tilt); u, v = (dx * c - dy * q) * s.m, (dx * q + dy * c) * s.m
        return Vector((-u, z, v)) if s.left else Vector((u, -z, v))
    def add(s, bm, mat, bevel=0, seg=2, smooth=True):
        me = bpy.data.meshes.new('part'); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.materials.append(material(mat)); o = bpy.data.objects.new('part', me); bpy.context.collection.objects.link(o)
        if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = .5; b.harden_normals = True
        for p in me.polygons: p.use_smooth = smooth
        o['piece'] = s.now or ''; s.parts.append(o); return o
    def slab(s, pts, z0, z1, mat, bevel=.0012, holes=()):
        """A flat outline given a thickness, from z0 to z1."""
        bm = bmesh.new(); rings = []
        for ring in (pts, *holes):
            v = [bm.verts.new(s.at(x, y, z0)) for x, y in ring]; rings.append(v); [bm.edges.new((v[i], v[(i + 1) % len(v)])) for i in range(len(v))]
        if holes: bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=bm.edges[:])
        else: bm.faces.new(rings[0])
        r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:]); bmesh.ops.translate(bm, verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)], vec=s.at(0, 0, z1) - s.at(0, 0, z0))
        if holes: bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts[:], edges=bm.edges[:])
        return s.add(bm, mat, bevel)
    def round(s, a, b, rings, mat, z=0, n=40, flat=1, bevel=0):
        """Turned on a lathe from a to b; rings are (how far along, radius in picture units)."""
        A, B = s.at(*a, z), s.at(*b, z); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); last = None; L = B - A; loops = []
        for t, r in rings: loops.append([bm.verts.new(A + L * t + (up * math.cos(i * math.tau / n) + side * math.sin(i * math.tau / n) * flat) * max(r, .02) * s.m) for i in range(n)])
        for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
        bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = s.add(bm, mat, bevel); 
        for e in o.data.edges: pass
        m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7; return o
    def tube(s, pts, r, mat, z=0, n=14):
        for a, b in zip(pts, pts[1:]): s.round(a, b, [(0, r), (1, r)], mat, z, n)
        for p in pts[1:-1]: s.ball(p, r, mat, z)
    def ball(s, p, r, mat, z=0, flat=1):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=r * s.m); bmesh.ops.scale(bm, vec=(1, flat, 1), verts=bm.verts); bmesh.ops.translate(bm, vec=s.at(*p, z), verts=bm.verts); return s.add(bm, mat)
    def on(s, pts, z, high, mat, bevel=.0003):
        """A raised piece on both sides of something z thick."""
        for f in (1, -1): s.slab(pts, f * (z - .001), f * (z + high), mat, bevel)
    def disc(s, x, y, r, z, high, mat, n=28): s.on([(x + r * math.cos(i * math.tau / n), y + r * math.sin(i * math.tau / n)) for i in range(n)], z, high, mat, .0004)
    def screw(s, x, y, z, r=5):
        s.disc(x, y, r, z, .0009, 'gun_steel', 20); s.on([(x - r * .7, y - r * .15), (x + r * .7, y - r * .3), (x + r * .7, y + r * .1), (x - r * .7, y + r * .25)], z, .0011, 'gun_dark', 0)
    def line(s, a, b, z, mat='gun_dark', wide=2.5, high=.0004):
        d = math.hypot(b[0] - a[0], b[1] - a[1]); u, v = -(b[1] - a[1]) / d * wide / 2, (b[0] - a[0]) / d * wide / 2; s.on([(a[0] + u, a[1] + v), (b[0] + u, b[1] + v), (b[0] - u, b[1] - v), (a[0] - u, a[1] - v)], z, high, mat, 0)
    def band(s, a, b, rings, mat, angle, wide, lift=1.045, flat=1):
        """A strap from end to end of something turned on the lathe."""
        A, B = s.at(*a), s.at(*b); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); rows = []
        for t, r in rings:
            c = A + (B - A) * t; r = max(r, 1) * s.m; w = min(1.2, wide * s.m / r); row = []
            for q, k in ((angle - w, .97), (angle - w, lift), (angle, lift + .01), (angle + w, lift), (angle + w, .97)): row.append(bm.verts.new(c + (up * math.cos(q) + side * math.sin(q) * flat) * r * k))
            rows.append(row)
        for p, q in zip(rows, rows[1:]): [bm.faces.new((p[i], p[i + 1], q[i + 1], q[i])) for i in range(4)]
        bm.faces.new(rows[0]); bm.faces.new(rows[-1]); o = s.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7
    def text(s, words, p, size, z, mat='gun_dark', high=.0004, angle=0):
        """Raised or painted lettering on the side the picture shows; p is the left end of the base line, size the height of a capital in picture units, angle in degrees anticlockwise. Reads rightly from both sides."""
        for f in (1, -1):
            c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size * 1.4; c.extrude = 0; c.resolution_u = 3; o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
            if not me.vertices: return
            wide = max(v.co.x for v in me.vertices); q = math.radians(angle); front = f == 1; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            for v in bm.verts: x, y = (v.co.x if front else wide - v.co.x), v.co.y; v.co = s.at(p[0] + x * math.cos(q) - y * math.sin(q), p[1] - x * math.sin(q) - y * math.cos(q), f * z)
            r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:]); bmesh.ops.translate(bm, verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)], vec=s.at(0, 0, f * high) - s.at(0, 0, 0)); o = s.add(bm, mat, 0, smooth=False); q_ = o.data.attributes.new('letter', 'BOOLEAN', 'FACE'); q_.data.foreach_set('value', [True] * len(o.data.polygons))
    def finish(s):
        # Hundreds of parts are baked and joined in one go; converting them one by one takes minutes.
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); baked = [bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg) for o in s.parts]
        for o, me in zip(s.parts, baked): o.modifiers.clear(); o.data = me
        s.names = [''] + sorted({o['piece'] for o in s.parts} - {''})
        if len(s.names) > 1:
            for o in s.parts: o.data.attributes.new('moves', 'INT', 'FACE').data.foreach_set('value', [s.names.index(o['piece'])] * len(o.data.polygons))
        bpy.ops.object.select_all(action='DESELECT')
        for o in s.parts: o.select_set(True)
        bpy.context.view_layer.objects.active = s.parts[0]; bpy.ops.object.convert(target='MESH'); bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = s.name; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=1); bpy.ops.object.mode_set(mode='OBJECT'); s.shade(o); s.object = o; s.score(o); s.straighten(o)
        if s.blade: o.data.transform(Matrix.Rotation(-math.pi / 2, 4, 'Y')) # a blade points up out of the fist
        s.apart(o); bpy.ops.export_scene.gltf(filepath=f'{OUT}/{s.name}.glb', export_format='GLB', use_selection=True, export_apply=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
        if s.blade: o.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y'))
        return o
    def apart(s, o):
        """Leaves the finished gun selected, its moving pieces as children named after what they are."""
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
        if len(s.names) < 2: return
        kind = np_array(o.data.attributes['moves'], len(o.data.polygons)); whole = o.data.copy()
        for k, name in enumerate(s.names):
            me = whole.copy() if k else o.data; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); keep = [v.normal.copy() for v in ()]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if kind[f.index] != k], context='FACES'); lay = bm.faces.layers.int.get('moves')
            if lay: bm.faces.layers.int.remove(lay)
            bm.to_mesh(me); bm.free()
            if k: q = bpy.data.objects.new(name, me); me.name = name; bpy.context.collection.objects.link(q); q.parent = o; q.select_set(True)
    warped = staticmethod(lambda v: v)
    def worked(s):
        """How the gun is loaded and worked, from page coordinates (x, y, z in millimetres towards the viewer) into the finished model's own metres: X muzzle, Y up, Z right."""
        h = getattr(s, 'handling', None)
        if not h or 'origin' in h: return None
        def there(q): v = s.warped(s.at(q[0], q[1], (q[2] if len(q) > 2 else 0) * .001)); return Vector((-v.z, v.y, v.x)) if s.blade else v
        game = lambda v: [round(c, 5) for c in (v.x, v.z, -v.y)]; at = lambda q: game(there(q))
        def way(q, frm): return game(there([a + b for a, b in zip([*frm, 0][:3], [*q, 0][:3])]) - there(frm))
        out = json.loads(json.dumps(h)); f = out['feed']; f['way'] = way(h['feed']['way'], h['feed']['grab']); f['grab'] = at(h['feed']['grab'])
        if w := h.get('work'):
            out['work']['way'] = way(w['way'], w['grab']); out['work']['grab'] = at(w['grab'])
            if 'pivot' in w: out['work']['pivot'] = at(w['pivot'])
        if t := h.get('trigger'): out['trigger']['pivot'] = at(t['pivot'])
        if h.get('port'): out['port'] = at(h['port'])
        return out
    def straighten(s, o):
        if s.name in WARP:
            c, q = math.cos(-s.tilt), math.sin(-s.tilt); f = -1 if s.left else 1
            def bent(v): u, w = v.x * f / s.m, v.z / s.m; p = s.at(*WARP[s.name](u * c - w * q + s.grip[0], -(u * q + w * c) + s.grip[1])); p.y = v.y; return p
            zero = bent(Vector((0, 0, 0))); s.warped = lambda v: bent(v) - zero
            for v in o.data.vertices: v.co = bent(v.co) - zero
            o.data.update(); return
        if s.name not in STRAIGHT: return
        (x0, y0, slope), rows = STRAIGHT[s.name]; c, q = math.cos(-s.tilt), math.sin(-s.tilt); f = -1 if s.left else 1
        def how(x):
            if x <= rows[0][0]: return rows[0][2] / rows[0][1]
            for (a, r, t), (b, u, w) in zip(rows, rows[1:]):
                if x <= b: k = (x - a) / (b - a); return (t + (w - t) * k) / (r + (u - r) * k)
            return rows[-1][2] / rows[-1][1]
        def move(v):
            u, w = v.x * f / s.m, v.z / s.m; x, y = u * c - w * q + s.grip[0], -(u * q + w * c) + s.grip[1]; line = y0 + (x - x0) * slope; k = how(x); p = s.at(x, line + (y - line) * k); p.y = v.y * k; return p
        zero = move(Vector((0, 0, 0))); s.warped = lambda v: move(v) - zero
        for v in o.data.vertices: v.co = move(v.co) - zero
        o.data.update()
    def shade(s, o):
        """Darkens the corners where parts meet, kept in the corner colours like our other models."""
        # The mesh is read and written in one go: asking it for one corner at a time takes minutes.
        from mathutils.bvhtree import BVHTree
        me = o.data; me.calc_loop_triangles(); co = [v.co.copy() for v in me.vertices]; vs = [p.vertices[:] for p in me.polygons]; ek = [p.edge_keys for p in me.polygons]; mid = [p.center.copy() for p in me.polygons]; nor = [p.normal.copy() for p in me.polygons]; area = [p.area for p in me.polygons]; loops = [list(p.loop_indices) for p in me.polygons]; flat = [0.0] * (3 * len(me.loops)); me.corner_normals.foreach_get('vector', flat); lv = [0] * len(me.loops); me.loops.foreach_get('vertex_index', lv)
        tree = BVHTree.FromPolygons(co, vs); rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(20) for z in [1 - (i + .5) / 20]]; known = {}; around = {}; up = list(range(len(vs)))
        for i, k in enumerate(ek): [around.setdefault(e, []).append(i) for e in k]
        def root(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for f in around.values(): [up.__setitem__(root(f[0]), root(q)) for q in f[1:]]
        colors = [1.0] * (4 * len(lv))
        # Lettering is marked half worn, which the surface reads as: leave it whole.
        mark = me.attributes.get('letter'); letter = [False] * len(vs)
        if mark: mark.data.foreach_get('value', letter)
        for i, v in enumerate(vs):
            thin = min(area[i] / max((co[v[j]] - co[v[j - 1]]).length, 1e-6) for j in range(len(v))); turn = max([nor[i].angle(nor[q], 0) for e in ek[i] for q in around[e] if q != i and (mid[q] - mid[i]).dot(nor[i]) < 0], default=0); edge = .5 if letter[i] else 1 if thin < .0026 and turn > .25 else 0; piece = (root(i) * .61803) % 1
            for l in loops[i]:
                n = Vector(flat[3 * l:3 * l + 3]); key = (lv[l], round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in known: q = n.to_track_quat('Z', 'Y'); c = co[lv[l]] + n * .0006; known[key] = 1 - .75 * sum(tree.ray_cast(c, q @ r, .05)[0] is not None for r in rays) / len(rays)
                colors[4 * l:4 * l + 3] = known[key], edge, piece
        me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', colors)
    def score(s, o):
        """How much of the old outline and of ours is shared, at the picture's own size."""
        d = open(f'{PICS}/o{s.pid}.png', 'rb').read(); n, i = b'', 8
        while i < len(d):
            L = struct.unpack('>I', d[i:i + 4])[0]
            if d[i + 4:i + 8] == b'IDAT': n += d[i + 8:i + 8 + L]
            i += 12 + L
        raw = zlib.decompress(n); old = {(x, y) for y in range(s.h) for x in range(s.w) if raw[y * (s.w * 4 + 1) + 1 + x * 4 + 3]}; ours = set(); me = o.data; c, q = math.cos(-s.tilt), math.sin(-s.tilt); f = -1 if s.left else 1; pts = []
        for v in me.vertices: u, w = v.co.x * f / s.m, v.co.z / s.m; pts.append(((u * c - w * q + s.grip[0] - s.off[0]) / s.k, (-(u * q + w * c) + s.grip[1] - s.off[1]) / s.k))
        # Where each corner lies in the old picture, so that the game can lay that picture over the model.
        uv = me.uv_layers[0].data
        for l in me.loops: x, y = pts[l.vertex_index]; uv[l.index].uv = (x / s.w, 1 - y / s.h)
        if s.name == 'wrench':
            for p in me.polygons:
                if me.materials[p.material_index].name == 'gun_grey' and p.center.y < 0:
                    for l in p.loop_indices: u = uv[l].uv; mid = ((438 - s.off[0]) / s.k / s.w, 1 - (117 - s.off[1]) / s.k / s.h); uv[l].uv = (2 * mid[0] - u.x, 2 * mid[1] - u.y)
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            a, b, e = [pts[i] for i in t.vertices]; area = (b[0] - a[0]) * (e[1] - a[1]) - (b[1] - a[1]) * (e[0] - a[0])
            if abs(area) < 1e-9: continue
            for y in range(int(min(a[1], b[1], e[1]) - .5), int(max(a[1], b[1], e[1])) + 1):
                for x in range(int(min(a[0], b[0], e[0]) - .5), int(max(a[0], b[0], e[0])) + 1):
                    px, py = x + .5, y + .5; w0 = ((b[0] - px) * (e[1] - py) - (b[1] - py) * (e[0] - px)) / area; w1 = ((e[0] - px) * (a[1] - py) - (e[1] - py) * (a[0] - px)) / area
                    if w0 >= 0 and w1 >= 0 and w0 + w1 <= 1: ours.add((x, y))
        s.match = len(old & ours) / len(old | ours); print(f'MATCH {s.name} {s.match:.3f} triangles {len(me.loop_triangles)}', flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True); made = []; os.makedirs(OUT, exist_ok=True)
for file in FILES: exec(compile(open(file).read(), file, 'exec'))
ONLY = [n for n in os.environ.get('ONLY', '').split(',') if n]; made = [g for g in made if not ONLY or g.name in ONLY]
for g in made: g.finish(); json.dump(dict(pid=g.pid, match=round(g.match, 3), left=g.left, tilt=math.degrees(g.tilt), blade=g.blade, real=g.m * g.w * g.k, high=g.m * g.h * g.k, **({'handling': g.handling} if getattr(g, 'handling', None) else {}), **({'worked': g.worked()} if g.worked() else {})), open(f'{OUT}/{g.name}.json', 'w'))
for i, g in enumerate(made): g.object.location = ((i % 6) * 1.2, 0, -(i // 6) * .6)
if ART != '-': bpy.ops.wm.save_as_mainfile(filepath=ART, compress=True)
