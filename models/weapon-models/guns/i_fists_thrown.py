# Fists and things to throw, after the pictures of the old games.
# Everything is in millimetres about the palm of the hand: x forward, y up, z towards the viewer (the back of a right hand).
from mathutils import noise
from mathutils.bvhtree import BVHTree
import random
LEFT = False; SW = list(P); want = lambda n: not os.environ.get('ONLY') or n in os.environ['ONLY'].split(',')
def V(p): return Vector((p[0], -p[2], p[1])) / 1000
def unV(v): return Vector((v.x, v.z, -v.y)) * 1000
class Own(Gun):
    def __init__(s, name, pid):
        s.name, s.pid, s.left, s.blade, s.parts = name, pid, False, False, []; s.k = 1; s.m = .001; s.grip = (0, 0); s.tilt = 0; s.w = s.h = 100; s.off = (0, 0)
    soft = ()
    def shade(s, o):
        # Edge wear belongs on edges. On lumps and leather the small faces of the skin itself would be taken for edges.
        super().shade(o); me = o.data; at = me.color_attributes['Color'].data
        for p in me.polygons:
            if me.materials[p.material_index].name in s.soft:
                for l in p.loop_indices: c = at[l].color; at[l].color = (c[0], 0, c[2], 1)
    def score(s, o):
        # Things that the old picture shows at a slant: they take their colours from their materials, not from the picture.
        c = [v.co for v in o.data.vertices]; s.w = 2200 * max(abs(v.x) for v in c); s.h = 2200 * max(abs(v.z) for v in c); s.match = 0; o.data.calc_loop_triangles(); print(f'MATCH {s.name} by eye triangles {len(o.data.loop_triangles)}', flush=True)
    def turned(s, first, m, copy=False):
        """Moves the parts from number first on, or a copy of them."""
        for o in s.parts[first:]:
            q = o
            if copy: q = o.copy(); q.data = o.data.copy(); bpy.context.collection.objects.link(q); s.parts.append(q)
            q.data.transform(m)
    def plate(s, pts, z0, z1, mat, bevel=1.2, holes=()): return s.slab([(x, -y) for x, y in pts], z0 / 1000, z1 / 1000, mat, bevel / 1000, [[(x, -y) for x, y in h] for h in holes])
    def lathe(s, a, d, rings, mat, n=40, flat=1, split=.7, cap=True):
        """Rings (distance along d, radius) about the line from a along d. flat squeezes it along z (or x when d is z)."""
        a, d = Vector(a), Vector(d).normalized(); side = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0)); side = (side - d * side.dot(d)).normalized(); up = d.cross(side); bm = bmesh.new()
        loops = [[bm.verts.new(V(a + d * t + (up * math.cos(i * math.tau / n) + side * math.sin(i * math.tau / n) * flat) * max(r, .02))) for i in range(n)] for t, r in rings]
        for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
        if cap: bm.faces.new(loops[0]); bm.faces.new(loops[-1])
        o = s.add(bm, mat)
        if split: m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = split
        return o
    def pipe(s, pts, r, mat, n=10, closed=False, flat=1):
        """One unbroken tube along points in space. r may be a list."""
        pts = [Vector(p) for p in pts]; N = len(pts); bm = bmesh.new(); loops = []; up = None
        for i, p in enumerate(pts):
            d = (pts[(i + 1) % N] - pts[i - 1]) if closed else (pts[min(i + 1, N - 1)] - pts[max(i - 1, 0)]); d.normalize()
            if up is None: up = d.orthogonal().normalized()
            up = (up - d * up.dot(d)).normalized(); side = d.cross(up); q = r[i] if isinstance(r, (list, tuple)) else r
            loops.append([bm.verts.new(V(p + (up * math.cos(k * math.tau / n) + side * math.sin(k * math.tau / n) * flat) * q)) for k in range(n)])
        for i in range(N if closed else N - 1):
            p, q = loops[i], loops[(i + 1) % N]; j = 0
            if closed and i == N - 1: j = min(range(n), key=lambda j: (p[0].co - q[j].co).length)
            [bm.faces.new((p[k], p[(k + 1) % n], q[(k + 1 + j) % n], q[(k + j) % n])) for k in range(n)]
        if not closed: bm.faces.new(loops[0]); bm.faces.new(loops[-1])
        return s.add(bm, mat)
    def orb(s, p, r, mat, scale=(1, 1, 1), u=14, v=9):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r / 1000); 
        for w in bm.verts: w.co = Vector((w.co.x * scale[0], w.co.y * scale[2], w.co.z * scale[1])) + V(p)
        return s.add(bm, mat)
    def rivet(s, p, n, r, mat='gun_steel', high=.45): n = Vector(n).normalized(); p = Vector(p); return s.lathe(p - n * r * .5, n, [(0, r), (r * .5, r), (r * (.5 + high * .5), r * .86), (r * (.5 + high * .85), r * .5), (r * (.5 + high), .05)], mat, 10, split=0)
    def bolt(s, p, n, r, mat='gun_steel'):
        """A hexagon head on a washer."""
        n = Vector(n).normalized(); p = Vector(p); s.lathe(p - n, n, [(0, r * 1.4), (1.7, r * 1.4), (2, r * 1.25)], mat, 20); return s.lathe(p, n, [(0, r), (r * .75 + 1, r), (r * .95 + 1, r * .8)], mat, 6, split=.3)
    def blob(s, balls, mat, voxel=4, smooth=6, dent=None):
        """Soft shapes run together into one skin. balls are (middle, (rx, ry, rz)) or (from, to, r, r)."""
        bm = bmesh.new()
        for b in balls:
            if len(b) == 2:
                q = bmesh.new(); bmesh.ops.create_icosphere(q, subdivisions=4, radius=1); vs = [bm.verts.new(V((b[0][0] + v.co.x * b[1][0], b[0][1] + v.co.y * b[1][1], b[0][2] + v.co.z * b[1][2]))) for v in q.verts]; [bm.faces.new([vs[v.index] for v in f.verts]) for f in q.faces]; q.free(); continue
            for k in range(13):
                t = k / 12; c = Vector(b[0]).lerp(Vector(b[1]), t); r = b[2] + (b[3] - b[2]) * t; q = bmesh.new(); bmesh.ops.create_icosphere(q, subdivisions=3, radius=r); vs = [bm.verts.new(V(c + v.co)) for v in q.verts]; [bm.faces.new([vs[v.index] for v in f.verts]) for f in q.faces]; q.free()
        o = s.add(bm, mat); m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel / 1000; m.use_smooth_shade = True; m = o.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = smooth; s.set(o)
        if dent:
            for v in o.data.vertices: v.co = V(dent(unV(v.co)))
        return o
    def set(s, o):
        bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; return o
    def tree(s, *os):
        v, f = [], []
        for o in os:
            bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); k = len(v); v += [unV(q.co) for q in me.vertices]; f += [[i + k for i in p.vertices] for p in me.polygons]; e.to_mesh_clear()
        return BVHTree.FromPolygons(v, f)
    def hit(s, tree, a, d):
        p, n, _, _ = tree.ray_cast(Vector(a), Vector(d).normalized())
        if p is None: raise ValueError(f'{s.name}: nothing at {a} {d}')
        return p, (n if n.dot(Vector(d)) > 0 else -n)
    def patch(s, tree, where, mat, lift=0, thick=2, nu=16, nv=10, bevel=.6, round_=.25):
        """A plate that follows a skin. where(u, v) for u, v in -1..1 gives the start and direction of a ray from inside."""
        bm = bmesh.new(); grid = []
        for i in range(nu + 1):
            row = []
            for j in range(nv + 1):
                u, v = i / nu * 2 - 1, j / nv * 2 - 1; k = 1 - round_ * (abs(u) ** 6) * (v * v); h = 1 - round_ * (abs(v) ** 6) * (u * u); p, n = s.hit(tree, *where(u * h, v * k)); row.append((p + n * lift, n))
            grid.append(row)
        low = [[bm.verts.new(V(p - n * 1.5)) for p, n in r] for r in grid]; top = [[bm.verts.new(V(p + n * thick)) for p, n in r] for r in grid]
        for i in range(nu):
            for j in range(nv):
                for g_ in (low, top): bm.faces.new((g_[i][j], g_[i + 1][j], g_[i + 1][j + 1], g_[i][j + 1]))
        rim = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
        for (a, b), (c, d) in zip(rim, rim[1:] + rim[:1]): bm.faces.new((low[a][b], low[c][d], top[c][d], top[a][b]))
        o = s.add(bm, mat, bevel / 1000, 2); o.modifiers[0].angle_limit = .9; return o
    def seam(s, tree, rays, mat, r=.9, lift=.2, closed=False, flat=1): return s.pipe([(lambda q: q[0] + q[1] * lift)(s.hit(tree, *a)) for a in rays], r, mat, 8, closed, flat)
    def stitches(s, tree, rays, mat, r=.55, every=2, length=.62):
        pts = [(lambda q: q[0] + q[1] * r * .5)(s.hit(tree, *a)) for a in rays]
        for i in range(0, len(pts) - 1, every): s.pipe([pts[i], pts[i].lerp(pts[i + 1], length * .5), pts[i].lerp(pts[i + 1], length)], r, mat, 4)
    def label(s, tree, words, mid, size, mat, side=1, lift=.35, angle=0, axis='z'):
        """Lettering printed on a skin, looked at along z (or down along y)."""
        c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size * 1.4; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 3; o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > size * .5], cuts=1); q = math.radians(angle)
        for v in bm.verts:
            x, y = v.co.x * math.cos(q) - v.co.y * math.sin(q), v.co.x * math.sin(q) + v.co.y * math.cos(q); a = Vector((mid[0] + x * side, mid[1] + (-y if LEFT else y), 300 * side)) if axis == 'z' else Vector((mid[0] + x, 300, mid[1] - y)); d = Vector((0, 0, -side)) if axis == 'z' else Vector((0, -1, 0)); p = tree.ray_cast(a, d)[0]
            v.co = V((p if p is not None else a + d * 300) - d * lift)
        me = bpy.data.meshes.new('part'); bm.to_mesh(me); bm.free(); me.materials.append(material(mat)); o = bpy.data.objects.new('part', me); bpy.context.collection.objects.link(o); s.parts.append(o)
        want = V((0, 0, side)) if axis == 'z' else V((0, 1, 0))
        if sum((p.normal.dot(want) for p in me.polygons)) < 0: me.flip_normals()
    def stone(s, mat, size, seed, cuts=16, rough=1, sub=5, soft=.06):
        """A lump: a ball cut by many planes, then broken up by noise."""
        rnd = random.Random(seed); planes = []
        for i in range(cuts): z = 1 - 2 * (i + .5) / cuts; a = i * 2.39996 + rnd.uniform(-.5, .5); planes.append((Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z)), rnd.uniform(.66, .92)))
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); o_ = Vector((seed * 3.1, seed * 1.7, seed))
        for v in bm.verts:
            d = v.co.normalized(); far = [h / d.dot(n) for n, h in planes if d.dot(n) > .05] + [1.02]; r = -soft * math.log(sum(math.exp(-f / soft) for f in far)); r = min(r, 1.05)
            r += rough * (.07 * noise.noise(d * 1.8 + o_) + .035 * noise.noise(d * 5 + o_) + .016 * noise.noise(d * 13 + o_) + .009 * noise.noise(d * 31 + o_) + (.005 * noise.noise(d * 70 + o_) if sub > 5 else 0)) - rough * .05 * max(0, noise.noise(d * 3.3 - o_) - .25); v.co = V((d.x * r * size[0], d.y * r * size[1], d.z * r * size[2]))
        return s.add(bm, mat)
def ring(cx, cy, r, n=28, ry=None): return [(cx + r * math.cos(i * math.tau / n), cy + (ry or r) * math.sin(i * math.tau / n)) for i in range(n)]
sm = lambda t: t * t * (3 - 2 * t)

def glove(g, fine=4.4):
    def dent(p):
        # the fold where the padded fingers roll in to the palm
        k = math.exp(-((p.x - 38) / 10) ** 2) * max(0, min(1, (-p.z - 18) / 20)) * max(0, 1 - (p.y / 52) ** 2); return p + Vector((0, 0, 11 * k))
    skin = g.blob([((52, -2, 2), (56, 58, 47)), ((60, -4, -14), (46, 53, 42)), ((8, 0, 4), (62, 50, 40)), ((-62, 0, 0), (-20, 0, 0), 38, 42), ((-6, 36, -26), (46, 50, -34), 22, 18)], 'glove_red', fine, 6 if fine < 5 else 4, dent); t = g.tree(skin)
    g.lathe((-60, 0, 0), (-1, 0, 0), [(-14, 38.5), (0, 40), (30, 43), (60, 47), (63, 47.6), (64, 46), (62, 44), (30, 40), (4, 36)], 'glove_red', 48, .88, cap=False); cuff = g.lathe((-60, 0, 0), (-1, 0, 0), [(0, 40.2), (30, 43.2), (62, 47.2)], 'glove_red', 48, .88, cap=False); ct = g.tree(cuff)
    g.lathe((-60, 0, 0), (-1, 0, 0), [(4, 36), (30, 39.6), (62, 43.6)], 'glove_white', 40, .88, cap=False); g.lathe((-66, 0, 0), (1, 0, 0), [(0, 35), (1, 34)], 'gun_dark', 40, .88)
    # binding round the mouth, wrist band and its stitching
    for x, r, m in ((-122.5, 2.6, 'glove_seam'), (-66, 1.3, 'glove_seam')): g.pipe([(x, (46.6 if x < -100 else 40.6) * math.cos(a), (46.6 if x < -100 else 40.6) * .88 * math.sin(a)) for a in [i * math.tau / 48 for i in range(48)]], r, m, 10, True)
    A = lambda x, lo, hi, n: [((x, 0, 0), (0, math.cos(lo + (hi - lo) * i / n), math.sin(lo + (hi - lo) * i / n))) for i in range(n + 1)]
    for x in (-114, -74): g.stitches(ct, A(x, 0, math.tau, 80), 'glove_white')
    # the long seams: along the thumb side and the little finger side, and the welt over the knuckles
    for y in (1, -1):
        line = [((x, 0, 6), (0, y, .45)) for x in range(-50, 72, 4)]; g.seam(t, line, 'glove_seam', 1.1, .1); g.stitches(t, [((x + 0, 0, 10), (0, y, .52)) for x in range(-50, 70, 3)], 'glove_white', .5)
    g.seam(t, [((20, 0, 0), (math.cos(a) * .35, math.sin(a), .92)) for a in [-1.25 + i * 2.5 / 30 for i in range(31)]], 'glove_seam', 1.1, .1)
    g.seam(t, [((14, 0, 0), (math.cos(a) * .22, math.sin(a), .92)) for a in [-1.2 + i * 2.4 / 30 for i in range(31)]], 'glove_white', .5, .2)
    # maker's patch on the back of the wrist
    g.patch(ct, lambda u, v: ((-94 + u * 15, 0, 0), (0, math.sin(v * .5), math.cos(v * .5))), 'glove_white', 0, 1, 10, 10, .4); pt = g.tree(g.parts[-1]); g.label(pt, '12 OZ', (-94, 6), 7, 'gun_wood_dark'); g.label(pt, 'GYM No.4', (-94, -7), 4, 'gun_wood_dark')
    # lacing on the palm side: a tongue, two rows of eyelets, crossed cord and a bow
    both = g.tree(cuff, skin); g.patch(ct, lambda u, v: ((-90 + u * 26, 0, 0), (0, math.sin(v * .3), -math.cos(v * .3))), 'glove_seam', 0, .8, 14, 8, .3); eye = []
    for i in range(5):
        for y in (1, -1): p, n = g.hit(ct, (-70 - i * 10, 0, 0), (0, y * .46, -1)); g.lathe(p - n * .5, n, [(0, 3), (1.8, 3), (2.4, 2.4), (2.2, 1.5), (1.4, 1.4)], 'gun_brass', 16); eye.append(p + n * 1.7)
    for i in range(4):
        for j in (0, 1): a, b = eye[i * 2 + j], eye[i * 2 + 3 - j]; m = (a + b) / 2 + Vector((0, 0, -3.2 - j * 1.6)); g.pipe([a + (0 * a), a.lerp(m, .5) + Vector((0, 0, -.8)), m, m.lerp(b, .5) + Vector((0, 0, -.8)), b], 1.35, 'glove_white', 8)
    k = (eye[8] + eye[9]) / 2 + Vector((0, 0, -3.4)); g.pipe([eye[8], k, eye[9]], 1.4, 'glove_white', 8); g.orb(k, 3.2, 'glove_white', (1.1, 1, .9))
    for f in (1, -1):
        g.pipe([k + Vector(q) for q in curve3([(0, 0, 0), (4, 9 * f, -3), (8, 19 * f, 1), (0, 22 * f, 2), (-3, 11 * f, -1), (0, 0, 0)])], 1.25, 'glove_white', 8); g.pipe([k + Vector(q) for q in curve3([(0, 0, 0), (-7, 6 * f, -2), (-18, 9 * f, -1), (-27, 13 * f, -3)])], 1.25, 'glove_white', 8); g.lathe(k + Vector((-26, 12.6 * f, -2.9)), (-1, .3 * f, -.1), [(0, 1.5), (7, 1.4)], 'gun_brass', 10)
    return t
def curve3(pts, steps=5):
    a = curve([(p[0], p[1]) for p in pts], steps, False); b = curve([(p[2], 0) for p in pts], steps, False); return [(x, y, z) for (x, y), (z, _) in zip(a, b)]

for n_, c_, e_ in (('spirit', (.2, .06, .006), .04), ('flare_hot', (1, .9, .74), 1.5), ('flare_yellow', (1, .5, .07), 1.3), ('flare_orange', (1, .2, .02), 1.1), ('flare_end', (.6, .02, .01), .6)):
    m_ = bpy.data.materials.new(n_); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']; b_.inputs['Base Color'].default_value = (*c_, 1); b_.inputs['Emission Color'].default_value = (*c_, 1); b_.inputs['Emission Strength'].default_value = e_; b_.inputs['Roughness'].default_value = .6
m_ = bpy.data.materials.new('glass_clear'); m_.use_nodes = True; m_.surface_render_method = 'BLENDED'; b_ = m_.node_tree.nodes['Principled BSDF']; b_.inputs['Base Color'].default_value = (.12, .14, .12, 1); b_.inputs['Alpha'].default_value = .2; b_.inputs['Roughness'].default_value = .08
TURN = lambda deg, axis='Y': Matrix.Rotation(math.radians(deg), 4, axis)

# A pair of red boxing gloves with white cuffs, one standing and one fallen over behind it.
def pair(g, first, second):
    n = len(g.parts); [g.set(o) for o in g.parts]; g.turned(0, second, True); 
    for o in g.parts[:n]: o.data.transform(first)
def white_cuff(g): g.lathe((-92, 0, 0), (-1, 0, 0), [(0, 44.6), (0, 46.4), (1.5, 47), (31, 49.4), (32.5, 48.6), (32.5, 45)], 'glove_white', 48, .88, cap=False)
def one_glove(name, left, plates):
    """A single glove as worn: about the middle of the fist, the left one mirrored but with its lettering the right way round."""
    global LEFT; LEFT = left; g = Own(name, 0); g.soft = ('glove_red', 'glove_seam', 'glove_white'); t = glove(g, 6.2); white_cuff(g)
    if plates: plated(g, t)
    [g.set(o) for o in g.parts]
    if left:
        for o in g.parts: o.data.transform(Matrix.Diagonal((1, 1, -1, 1))); o.data.flip_normals()
    LEFT = False; made.append(g)
def plated(g, t):
    C = (30, -2, 0); way = lambda a, b: (math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)); w = lambda u, v: (C, way(.42 + u * .66, v * .74)); g.patch(t, w, 'glove_red', 0, 3.4, 24, 20, 2, .15); pt = g.tree(g.parts[-1])
    rim = [w(math.copysign(min(1, abs(1.3 * math.cos(q))), math.cos(q)) * .86, math.copysign(min(1, abs(1.3 * math.sin(q))), math.sin(q)) * .86) for q in [k * math.tau / 60 for k in range(60)]]; g.stitches(pt, rim + rim[:1], 'glove_white', .6)
    for u in (-.7, 0, .7):
        for v in (-.7, .7): p, n = g.hit(pt, *w(u, v)); g.rivet(p, n, 3, 'gun_steel')
for n_, l_, p_ in (('boxing_glove', False, False), ('boxing_glove_left', True, False), ('plated_boxing_glove', False, True), ('plated_boxing_glove_left', True, True)):
    if want(n_): one_glove(n_, l_, p_)
if want('boxing_gloves'):
    g = Own('boxing_gloves', 292); g.soft = ('glove_red', 'glove_seam', 'glove_white'); glove(g, 6.2); white_cuff(g)
    pair(g, Matrix.Translation(V((-45, -20, 20))) @ TURN(-72), Matrix.Translation(V((62, 12, -52))) @ TURN(48) @ TURN(160, 'X')); made.append(g)
if want('plated_boxing_gloves'):
    # The plates are sewn in under the leather: a raised panel over the knuckles, its stitching, and the studs that hold the steel.
    g = Own('plated_boxing_gloves', 293); g.soft = ('glove_red', 'glove_seam', 'glove_white'); t = glove(g, 6.2); white_cuff(g); C = (30, -2, 0)
    way = lambda a, b: (math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)); w = lambda u, v: (C, way(.42 + u * .66, v * .74)); g.patch(t, w, 'glove_red', 0, 3.4, 24, 20, 2, .15); pt = g.tree(g.parts[-1])
    rim = [w(math.copysign(min(1, abs(1.3 * math.cos(q))), math.cos(q)) * .86, math.copysign(min(1, abs(1.3 * math.sin(q))), math.sin(q)) * .86) for q in [k * math.tau / 60 for k in range(60)]]; g.stitches(pt, rim + rim[:1], 'glove_white', .6)
    for u in (-.7, 0, .7):
        for v in (-.7, .7): p, n = g.hit(pt, *w(u, v)); g.rivet(p, n, 3, 'gun_steel')
    pair(g, Matrix.Translation(V((-38, -40, 40))) @ TURN(-118) @ TURN(35, 'X'), Matrix.Translation(V((36, 52, -42))) @ TURN(-68) @ TURN(200, 'X')); made.append(g)

# Knuckledusters.
KY, KR, KX = (42, 14, -14, -41.5), (11.4, 11.8, 11.6, 11), 14
def rest(q): return Vector((-21 + (q / 30) ** 2 * 4.5, q, 0))
def knuckles(g, mat, fat, bosses):
    n0 = len(g.parts)
    for y, r in zip(KY, KR): g.pipe([(KX + (r + fat) * math.cos(a), y + (r + fat) * math.sin(a), 0) for a in [i * math.tau / 40 for i in range(40)]], fat, mat, 14, True)
    g.pipe([(x, y, 0) for x, y in curve([(8, 57), (-5, 53), (-13, 41), (-18.5, 24), (-21, 0), (-18.5, -24), (-13, -41), (-5, -53), (8, -56)], 5, False)], fat * 1.02, mat, 14)
    for a, b in zip(KY, KY[1:]):
        for x in (KX - 14, KX + 14): g.orb((x, (a + b) / 2, 0), fat * .9, mat, (1, 1, .97), 16, 10)
    if bosses: [g.orb((KX + r + fat * 2 - 1, y, 0), 6.4, mat, (.95, 1.25, .86), 18, 12) for y, r in zip(KY, KR)]
    bm = bmesh.new()
    for o in g.parts[n0:]: bm.from_mesh(o.data); bpy.data.objects.remove(o)
    del g.parts[n0:]; o = g.add(bm, mat); m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0016; m.use_smooth_shade = True; m = o.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = 5; g.set(o)
    for v in o.data.vertices: q = unV(v.co); flat_ = fat * .84; q.z = max(-flat_, min(flat_, q.z)); v.co = V(q)
    return g.tree(o)
if want('brass_knuckles'):
    # Heavy rings run into a flat web, and a thick round bar for the palm.
    g = Own('brass_knuckles', 21); g.soft = ('brass_dark',); n0 = len(g.parts); fat = 5.4
    for y, r in zip(KY, KR): g.pipe([(KX + (r + fat) * math.cos(a), y + (r + fat) * math.sin(a), 0) for a in [i * math.tau / 40 for i in range(40)]], fat, 'brass_dark', 14, True)
    g.pipe([(-32, 50, 0), (-33.5, 25, 0), (-34, 0, 0), (-33.5, -25, 0), (-32, -50, 0)], 8.6, 'brass_dark', 20)
    for y in (50, -50): g.orb((-32, y, 0), 8.6, 'brass_dark')
    g.plate(curve([(-32, 48), (-6, 53), (4, 46), (-2, 28), (-2, 0), (-2, -28), (4, -46), (-6, -53), (-32, -48)], 4), -3.6, 3.6, 'brass_dark', 0)
    for a, b in zip(KY, KY[1:]):
        for x in (KX - 14, KX + 11): g.orb((x, (a + b) / 2, 0), fat * .9, 'brass_dark', (1, 1, .97), 16, 10)
    bm = bmesh.new()
    for o in g.parts[n0:]: g.set(o); bm.from_mesh(o.data)
    [bpy.data.objects.remove(o) for o in g.parts[n0:]]; del g.parts[n0:]
    # The finger holes stay open through the web.
    o = g.add(bm, 'brass_dark'); m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0016; m.use_smooth_shade = True
    for y, r in zip(KY, KR):
        b = bmesh.new(); bmesh.ops.create_cone(b, cap_ends=True, segments=40, radius1=(r + .4) / 1000, radius2=(r + .4) / 1000, depth=.05, matrix=Matrix.Translation(V((KX, y, 0))) @ Matrix.Rotation(math.pi / 2, 4, 'X')); me = bpy.data.meshes.new('hole'); b.to_mesh(me); b.free(); h = bpy.data.objects.new('hole', me); bpy.context.collection.objects.link(h); m = o.modifiers.new('h', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = h
    m = o.modifiers.new('r2', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0016; m.use_smooth_shade = True; m = o.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = 4; g.set(o); made.append(g)
if want('spiked_knuckles'):
    g = Own('spiked_knuckles', 234); g.soft = ('steel_rusty',)
    # rings fanned like the fingers of a fist, two struts back to a bar with a long slot in it
    fan = [(10, 40, .62), (19, 14.5, .2), (19, -13, -.2), (10, -38.5, -.62)]; n0 = len(g.parts)
    for x, y, a in fan: g.pipe([(x + 16.2 * math.cos(q), y + 16.2 * math.sin(q), 0) for q in [i * math.tau / 40 for i in range(40)]], 4.7, 'steel_rusty', 12, True)
    g.pipe([(q[0], q[1], 0) for q in curve([(-4, 50), (-20, 40), (-31, 20), (-35, 0), (-31, -20), (-20, -40), (-4, -48)], 6, False)], 4.8, 'steel_rusty', 12); g.pipe([(q[0], q[1], 0) for q in curve([(-6, 32), (-17, 20), (-21, 0), (-17, -20), (-6, -31)], 6, False)], 4.2, 'steel_rusty', 12)
    for y in (0,): g.pipe([(-35, y, 0), (4, y, 0)], 5, 'steel_rusty', 12)
    bm = bmesh.new()
    for o in g.parts[n0:]: bm.from_mesh(o.data); bpy.data.objects.remove(o)
    del g.parts[n0:]; o = g.add(bm, 'steel_rusty'); m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0016; m.use_smooth_shade = True; m = o.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = 4; g.set(o)
    for v in o.data.vertices: q = unV(v.co); q.z = max(-3.9, min(3.9, q.z)); v.co = V(q)
    for x, y, a in fan: d = Vector((math.cos(a), math.sin(a), 0)); p = Vector((x, y, 0)) + d * 18; g.lathe(p, d, [(0, 7.2), (3, 7), (4.4, 5.8), (5, 5.2), (16, 3.1), (28, 1), (30, .1)], 'gun_bright', 24, split=.9)
    made.append(g)

# A signal flare: a red stick in a ribbed holder. Lit, the ribbed end is white hot and the heat runs down the stick.
def flare(g, lit):
    cols = lambda k: ('flare_hot', 'flare_yellow', 'flare_orange', 'flare_end', 'flare_end')[k] if lit else 'flare_red'; R = 9.5; y0 = -88; N = 5
    g.lathe((0, y0 - 6, 0), (0, 1, 0), [(0, 1), (.6, 5), (2.4, 8), (6, R)], 'flare_red', 40, split=0)
    for k in range(N): a, b = y0 + 105 * k / N, y0 + 105 * (k + 1) / N; g.lathe((0, a, 0), (0, 1, 0), [(0, R), (b - a, R)], (cols(4 - k) if lit and k else 'flare_red'), 40, cap=False)
    if not lit: [g.lathe((0, y, 0), (0, 1, 0), [(0, R), (.4, R + .7), (2, R + .7), (2.4, R)], 'hilt_red', 40, cap=False) for y in (-60, -30, 0)]; g.lathe((0, 6, 0), (0, 1, 0), [(0, R), (0, R + 3), (1, R + 3.6), (5, R + 3.6), (9, R + 7)], 'flare_brown', 40, cap=False)
    hot = 'flare_hot' if lit else 'flare_brown'; g.lathe((0, 12, 0), (0, 1, 0), [(0, R), (7, R + 7), (9, R + 8), (66, R + 8), (68, R + 7), (68, R + 3), (60, R + 2), (60, .1)], hot, 48)
    for i in range(8):
        a = i * math.tau / 8 + .2; d = Vector((math.cos(a), 0, math.sin(a))); g.pipe([d * (R + 5.4) + Vector((0, 14, 0)), d * (R + 9) + Vector((0, 20, 0)), d * (R + 9) + Vector((0, 40, 0)), d * (R + 9) + Vector((0, 72, 0)), d * (R + 8) + Vector((0, 77, 0))], [2.2, 4.2, 4.4, 4.4, 3], 'flare_hot' if lit else ('flare_brown' if i % 2 else 'gun_copper'), 12)
        if not lit: g.rivet(d * (R + 13.2) + Vector((0, 24, 0)), d, 1.7)
    if not lit: g.lathe((0, 72.4, 0), (0, 1, 0), [(0, R + 1.6), (.4, R + 1.6)], 'gun_dark', 36); g.lathe((0, 68, 0), (0, 1, 0), [(0, 5), (7, 5), (8, 4)], 'flare_red', 24)
    else:
        for i in range(7): a = i * .9; g.pipe([(5 * math.cos(a) * (1 - u) + 5 * u * u * math.cos(a * 2), 70 + (22 + 9 * (i % 3)) * u, 5 * math.sin(a) * (1 - u) + 5 * u * u * math.sin(a * 2)) for u in [k / 9 for k in range(10)]], [6 * (1 - u ** 2) + .1 for u in [k / 9 for k in range(10)]], 'flare_hot' if i % 2 else 'flare_yellow', 10)
for n_, p_ in (('flare', 79), ('flare_lit', 205)):
    if want(n_): g = Own(n_, p_); g.soft = ('flare_red',); flare(g, n_ == 'flare_lit'); made.append(g)

# A gauntlet of black steel: a flared cuff with two prongs behind, plated fingers with bright worn joints, a heavy cylinder under the fist.
if want('power_fist'):
    g = Own('power_fist', 235); g.soft = ('gun_rubber',); FY = [30, 10, -10, -30]
    hand = g.blob([((4, 0, 0), (42, 42, 26)), ((-30, 0, 0), (32, 36, 27)), ((-60, 0, 0), (-30, 0, 0), 30, 30), ((30, 0, -12), (22, 40, 18))], 'gun_rubber', 6, 2); t = g.tree(hand)
    g.lathe((-46, 0, 0), (-1, 0, 0), [(-6, 32), (-6, 34.5), (0, 36), (12, 37), (14, 39), (44, 47), (74, 56), (78, 57.6), (82, 56.6), (82, 53), (44, 43), (4, 32)], 'fist_black', 56, .88, cap=False); g.lathe((-70, 0, 0), (1, 0, 0), [(0, 40), (1, 39)], 'gun_dark', 40, .88)
    for q, r in ((13, 39), (46, 48), (72, 55.6)): g.lathe((-46 - q, 0, 0), (-1, 0, 0), [(-3.4, r - 1.4), (-3, r + 1.8), (3, r + 2.4), (3.4, r - .4)], 'fist_steel', 56, .88, cap=False)
    for i in range(12): a = i * math.tau / 12 + .26; g.bolt((-92, 48.4 * math.cos(a), 48.4 * .88 * math.sin(a)), (.28, math.cos(a), math.sin(a)), 2.4)
    # prongs that run back over the cuff
    for y, z in ((54, 10), (-48, 26)):
        g.lathe((-150, y, z), (1, 0, 0), [(0, .6), (5, 4), (8, 5.2), (34, 5.6), (35, 8), (46, 8), (47, 6), (92, 5.4), (93, 3)], 'fist_steel', 24)
        for x in (-104, -72): g.lathe((x, y, z), (1, 0, 0), [(0, 6), (0, 8.4), (1, 9), (7, 9), (8, 8.4), (8, 6)], 'fist_black', 24, cap=False); c = Vector((x + 4, y * .8, z * .7)); g.pipe([c, (x + 4, y, z)], 4.6, 'fist_black', 10)
    # three lapped plates over the back of the hand, riveted
    for i in range(3):
        x = -30 + i * 23; b = lambda u, v, x=x: ((x + u * 14.5, 0, -4), (0, math.sin(v * 1.12), math.cos(v * 1.12))); g.patch(t, b, 'fist_black', 1.5 + (2 - i) * 1.5, 3.4, 10, 22, 1.2, .1)
        for v in (-.86, -.3, .3, .86): p, n = g.hit(t, *b(.55, v)); g.rivet(p + n * (4.8 + (2 - i) * 1.5), n, 2.3, 'gun_bright')
    # fingers: knuckle, three plated joints curled into the palm, a hinge pin at every bend and a rod along the top
    for i, y in enumerate(FY):
        J = [Vector((34, y, 17)), Vector((66 - abs(i - 1.4) * 2, y, 12)), Vector((68 - abs(i - 1.4) * 2, y, -16)), Vector((44, y, -28))]
        g.orb(J[0], 11.4, 'fist_steel', (1.05, .86, .9), 20, 12)
        for k, (a, b) in enumerate(zip(J, J[1:])):
            d = (b - a).normalized(); L = (b - a).length; r = 9.6 - k * .7; g.lathe(a + d * 3, d, [(0, r - 2), (1, r), (4, r + .6), (L - 10, r + .1), (L - 8, r - .6), (L - 7, r - 2.2)], 'fist_black', 14, split=.5); g.lathe(a + d * (L * .42), d, [(0, r), (0, r + 1.3), (3.6, r + 1.3), (3.6, r)], 'fist_steel', 14, cap=False)
            g.lathe(b + Vector((0, -9.2, 0)), (0, 1, 0), [(0, 5.4), (1, 6.4), (17.4, 6.4), (18.4, 5.4)], 'fist_steel', 18); [g.rivet(b + Vector((0, f * 9, 0)), (0, f, 0), 3, 'gun_bright') for f in (1, -1)]
        up = Vector((0, 0, 1)); g.pipe([J[0] + up * 9.5 - Vector((10, 0, 0)), J[0] + up * 10.6, J[1] + up * 8 - Vector((6, 0, 0))], 2, 'gun_chrome', 8); g.lathe(J[0] + up * 10.4 + Vector((6, 0, -.4)), (1, 0, -.15), [(0, 3), (.6, 3.8), (13, 3.8), (13.6, 3)], 'fist_steel', 14)
        # a ridge of worn steel on the striking face
        f0 = (J[1] + J[2]) / 2 + Vector((9, 0, 0)); g.plate([(f0.x - 3, y + 7), (f0.x + 2, y + 6), (f0.x + 6, y + 2.4), (f0.x + 6, y - 2.4), (f0.x + 2, y - 6), (f0.x - 3, y - 7)], f0.z - 9, f0.z + 9, 'gun_bright', 1.6)
    # thumb across the front of the fingers, on its own hinge
    T = [Vector((2, -38, -16)), Vector((32, -47, -34)), Vector((58, -30, -40))]
    for a, b in zip(T, T[1:]): d = (b - a).normalized(); L = (b - a).length; g.lathe(a, d, [(0, 8), (2, 11), (6, 11.6), (L - 6, 10.6), (L - 3, 8)], 'fist_black', 16, split=.5); g.lathe(a + d * L * .5, d, [(0, 11), (0, 12.4), (4, 12.4), (4, 11)], 'fist_steel', 16, cap=False); g.orb(b, 9.4, 'fist_steel')
    # the driving cylinder below the fist with its two hoses
    g.lathe((-34, -56, 6), (1, 0, 0), [(0, 6), (1, 12), (4, 14.6), (10, 15), (11, 13.8), (14, 13.8), (15, 15), (52, 15), (53, 13.8), (56, 13.8), (57, 15), (66, 15), (69, 13), (69, 8), (60, 7)], 'fist_steel', 36)
    for x in (-24, 22): g.plate([(x - 6, -36), (x + 6, -36), (x + 6, -52), (x - 6, -52)], -4, 16, 'fist_black', 1.6)
    for z in (14, -2): g.pipe(curve3([(-34, -56, z), (-46, -56, z + 2), (-54, -48, z + 4), (-60, -36, z + 4)], 7), 3, 'gun_rubber', 10)
    made.append(g)

# The parts every hand grenade shares: a screwed-in fuse, the long lever, a split pin and its ring.
def fuse(g, y, body, mat='gun_grey', lever='gun_grey'):
    """body(y) says how far from the middle the lever must stay clear at a height."""
    g.lathe((0, y, 0), (0, 1, 0), [(0, 11.5), (3, 11.5), (3.4, 10), (5, 10), (5.4, 11), (13, 11), (14, 10)], mat, 12, split=.3); g.lathe((0, y + 13, 0), (0, 1, 0), [(0, 9), (9, 9), (11, 7.6), (12, 5)], mat, 28)
    path = [(-11, y + 21), (-9, y + 26), (0, y + 27.6), (9, y + 26.6), (15, y + 21)] + [(body(q) + 4.5, q) for q in [y + 8 - i * 6 for i in range(12)]]; path[-1] = (path[-1][0] + 4, path[-1][1]); mid = curve(path, 3, False); bm = bmesh.new(); rows = []
    for i, p in enumerate(mid):
        a, b = Vector(mid[max(i - 1, 0)]), Vector(mid[min(i + 1, len(mid) - 1)]); d = (b - a).normalized(); n = Vector((-d.y, d.x)); w = 7.4 - 1.6 * min(1, i / 20); rows.append([bm.verts.new(V((p[0] + n.x * h, p[1] + n.y * h, z))) for z, h in ((-w, -2.6), (-w, .2), (-w + 1.2, 1), (w - 1.2, 1), (w, .2), (w, -2.6), (w - 1.1, -2.6), (w - 1.1, -.4), (-w + 1.1, -.4), (-w + 1.1, -2.6))])
    for p, q in zip(rows, rows[1:]): [bm.faces.new((p[i], p[(i + 1) % 10], q[(i + 1) % 10], q[i])) for i in range(10)]
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); o = g.add(bm, lever); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .6
    for f in (1, -1): g.plate([(-10, y + 14), (6, y + 14), (6, y + 21), (0, y + 25), (-10, y + 24)], f * 8.6 - 1, f * 8.6 + 1, mat, .5)
    g.pipe([(-5, y + 18, -13), (-5, y + 18, 12)], 1.5, 'gun_steel', 10); g.pipe([(-5, y + 18, -12), (-6, y + 19, -14), (-9, y + 21, -15.5)], .8, 'gun_steel', 6); g.pipe([(-5, y + 18, -12), (-4.4, y + 16.4, -14), (-2, y + 13, -15.5)], .8, 'gun_steel', 6); g.lathe((1, y + 21, -10.6), (0, 0, 1), [(0, 1.6), (.5, 2.2), (21, 2.2), (21.4, 1.6)], 'gun_steel', 12)
    # the ring hangs from the eye of the pin
    g.pipe([(-5 + 3 * math.cos(a), y + 18 + 3 * math.sin(a), 14) for a in [i * math.tau / 16 for i in range(16)]], 1, 'gun_steel', 8, True); c = Vector((-9, y + 5, 17)); g.pipe([c + Vector((12.5 * math.cos(a), 12.5 * math.sin(a), 2.2 * math.sin(a) - 1)) for a in [i * math.tau / 40 for i in range(40)]], 1.15, 'gun_steel', 8, True)

if want('grenade_frag'):
    g = Own('grenade_frag', 25); g.soft = ('grenade_brown',); prof = lambda y: 28.5 * math.sqrt(max(0, 1 - ((y + 4) / 44) ** 2)) ** .82; bm = bmesh.new(); cols, rowsN = 6, 4; nu, nv = cols * 13, rowsN * 13; y0, y1 = -40, 31; grid = []
    for j in range(nv + 1):
        y = y0 + (y1 - y0) * j / nv; row = []
        for i in range(nu):
            fu, fv = i / nu * cols % 1, (j / nv * rowsN) % 1; du, dv = min(fu, 1 - fu) * 2, min(fv, 1 - fv) * 2; k = min(sm(min(1, max(0, (du - .12) / .26))), sm(min(1, max(0, (dv - .14) / .3)))) if 0 < j < nv else 0; a = i / nu * math.tau + math.tau / 16; r = prof(y) - 3.4 + 3.4 * k + .5 * noise.noise(Vector((math.cos(a) * 3, y * .12, math.sin(a) * 3))); row.append(bm.verts.new(V((r * math.cos(a), y, r * math.sin(a)))))
        grid.append(row)
    for p, q in zip(grid, grid[1:]): [bm.faces.new((p[i], p[(i + 1) % nu], q[(i + 1) % nu], q[i])) for i in range(nu)]
    bm.faces.new(grid[0]); bm.faces.new(grid[-1]); g.add(bm, 'grenade_brown'); g.lathe((0, -44, 0), (0, 1, 0), [(0, 7), (1, 8.6), (5, 9.4)], 'gun_grey', 28); g.lathe((0, -44.4, 0), (0, 1, 0), [(0, 4), (.6, 4)], 'gun_dark', 6)
    g.lathe((0, 28, 0), (0, 1, 0), [(0, 20), (2, 17.5), (6, 14.5), (9, 13.6), (10, 12.6)], 'grenade_brown', 40); g.lathe((0, 31.6, 0), (0, 1, 0), [(0, 15.8), (.4, 16.4), (2.6, 14.9), (3, 14.2)], 'gun_grey', 40, cap=False); fuse(g, 37, lambda y: 12 + 18.5 * sm(max(0, min(1, (44 - y) / 36)))); made.append(g)


# The plasma grenade: a dark flask with a steel shoulder and base, and orange rods let into its sides.
if want('grenade_plasma'):
    g = Own('grenade_plasma', 26); g.soft = ('plasma_orange',); R = 25
    g.lathe((0, -52, 0), (0, 1, 0), [(0, 14), (1, 19), (4, 23.5), (9, 25.6), (13, 25.8), (14, 24.4)], 'gun_grey', 56); g.lathe((0, -40, 0), (0, 1, 0), [(0, R - 1), (58, R - 1)], 'plasma_dark', 48, cap=False); g.lathe((0, 16, 0), (0, 1, 0), [(0, 24.4), (0, 25.8), (4, 25.8), (9, 24.4), (15, 20), (19, 15), (21, 12), (22, 11.6)], 'gun_grey', 56); g.lathe((0, -52.6, 0), (0, 1, 0), [(0, 9), (.8, 9)], 'gun_dark', 28)
    for i in range(8):
        a = i * math.tau / 8 + .2; d = Vector((math.cos(a), 0, math.sin(a))); e = Vector((-d.z, 0, d.x)); up = Vector((0, 1, 0)); g.pipe([d * (R - 1) + up * -41, d * R + up * -38, d * R + up * -34, d * R + up * 14, d * (R - .4) + up * 19, d * (R - 3) + up * 22], [2.5, 4.4, 5, 5, 4.2, 2], 'plasma_orange', 16)
        for f in (1, -1): g.pipe([d * (R - .6) + e * f * 5.4 + up * q for q in (-38, 16)], .9, 'gun_dark', 6)
        q = Vector((math.cos(a + math.pi / 8), 0, math.sin(a + math.pi / 8))); g.rivet(q * 25.4 + up * -41, q, 1.7); g.rivet(q * 25.4 + up * 18, q, 1.7)
    for y in (-14, 0): g.lathe((0, y, 0), (0, 1, 0), [(0, R - .9), (.4, R - .1), (1.6, R - .1), (2, R - .9)], 'gun_dark', 48, cap=False)
    fuse(g, 37, lambda y: 11 + 19 * sm(max(0, min(1, (40 - y) / 24)))); made.append(g)

# The pulse grenade: a steel ball with a great barred green eye, cooling fins round one side and red marks.
if want('grenade_pulse'):
    g = Own('grenade_pulse', 27); R = 38; O = Vector((0, 0, 0)); eye = Vector((-.42, -.16, .89)).normalized(); s1 = Vector((0, 1, 0)).cross(eye).normalized(); s2 = eye.cross(s1); ang = .74
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=56, v_segments=36, radius=R / 1000); M_ = V(eye).normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4(); bm.transform(M_); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.normalized().dot(V(eye).normalized()) > math.cos(ang - .05)], context='VERTS'); g.add(bm, 'pulse_steel')
    ringat = lambda q, r: [O + (eye * math.cos(q) + (s1 * math.cos(a) + s2 * math.sin(a)) * math.sin(q)) * r for a in [k * math.tau / 64 for k in range(64)]]
    g.pipe(ringat(ang, R + .4), 2.3, 'pulse_steel', 12, True); g.pipe(ringat(ang + .13, R + .2), .9, 'gun_steel', 8, True); g.pipe(ringat(ang - .075, R - 1.6), 1.2, 'gun_dark', 8, True)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=(R - 3.4) / 1000); bm.transform(M_); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.normalized().dot(V(eye).normalized()) < math.cos(ang + .08)], context='VERTS'); g.add(bm, 'eye_green')
    # bars across the eye
    for k in range(-3, 4):
        h = k * .185; pts = [O + (eye * math.sqrt(max(0, 1 - h * h - x * x)) + s2 * h + s1 * x).normalized() * (R - 2) for x in [(-1 + 2 * i / 24) * math.sqrt(max(0, math.sin(ang - .05) ** 2 - h * h)) for i in range(25)]]; g.pipe(pts, 1.25, 'gun_dark' if k % 2 else 'pulse_steel', 8)
        if k in (-1, 0, 1, 2): g.pipe(pts[1:9], .55, 'gun_red', 6); g.parts[-1].data.transform(Matrix.Translation(V(eye * 1.2)))
    g.orb(eye * (R - 3.6) + s1 * 9 + s2 * 7, 1.5, 'gun_glow', (1.8, .8, 1))
    # fins
    for k in range(6):
        y = -17 + k * 8.4; r = math.sqrt(R * R - y * y); pts = [(math.cos(a), math.sin(a)) for a in [-1.75 + 2.75 * i / 40 for i in range(41)]]; bm = bmesh.new(); rows = []
        for i, (c, q) in enumerate(pts): e = min(1, min(i, 40 - i) / 5) ** .6; rows.append([bm.verts.new(V(p)) for p in ((c * (r - 2), y - 1.7, q * (r - 2)), (c * (r + 5 * e), y - 1.1 + 1.2, q * (r + 5 * e)), (c * (r + 5 * e), y + 1.1 + 1.2, q * (r + 5 * e)), (c * (r - 2), y + 1.9, q * (r - 2)))])
        for p, q in zip(rows, rows[1:]): [bm.faces.new((p[i], p[(i + 1) % 4], q[(i + 1) % 4], q[i])) for i in range(4)]
        bm.faces.new(rows[0]); bm.faces.new(rows[-1]); g.add(bm, 'pulse_steel', .0005)
    # knobs, the red flap with its hinge, red studs down the left side, the cap underneath
    for d, r in (((.3, .82, .5), 6.4), ((.36, -.8, .5), 5.2), ((-.2, .4, -.9), 5.6), ((.1, -.6, -.8), 5)): d = Vector(d).normalized(); g.lathe(d * (R - 1.5), d, [(0, r + 2), (2.2, r + 2), (2.8, r + 1), (3, r), (5, r * .86), (6.4, r * .5), (6.9, .1)], 'gun_steel', 28)
    top = g.tree(g.parts[0]); fl = lambda u, v: ((0, 0, 0), (-.02 + u * .2 + .12 * v * u, .96, .32 + v * .36)); g.patch(top, fl, 'pulse_red', .2, 2.2, 14, 14, .6, .25); [g.rivet(d.normalized() * (R + 2.2), d, 1.6) for d in (Vector(fl(.7, .7)[1]), Vector(fl(-.7, .7)[1]), Vector(fl(0, -.7)[1]))]
    for a in (-.5, -.2, .1, .4, .7): d = Vector((-math.cos(a) * .97, math.sin(a), .1)).normalized(); g.lathe(d * (R - 1), d, [(0, 4), (2, 4), (3, 3.2), (3.4, 1.6)], 'pulse_red', 16)
    g.lathe((0, -R - 2.5, 0), (0, 1, 0), [(0, 9), (1, 12), (4, 13.4), (5, 13.4)], 'pulse_steel', 32); g.lathe((0, R - 1.5, -9), (0, 1, -.24), [(0, 7), (3, 7), (4, 6), (4, 4.4), (8, 4.4), (9, 3.6)], 'gun_steel', 24); made.append(g)

# A petrol bomb: a clear bottle not half full, a white rag in its neck.
if want('molotov'):
    g = Own('molotov', 159); g.soft = ('rag_white', 'glass_clear', 'rag_white'); bottle = g.lathe((0, -92, 0), (0, 1, 0), [(3, 8), (1.4, 18), (0, 25), (.8, 28.6), (4, 30.8), (8, 31.2), (12, 31), (92, 31), (100, 30.4), (108, 28), (116, 23.6), (124, 18.4), (132, 15), (142, 13.2), (156, 12.6), (160, 12.6), (161, 14.6), (162.4, 15.4), (169, 15.4), (170.4, 14.6), (171, 13), (171.6, 14), (173, 14.2), (175, 13.4), (175.4, 12), (174, 10.4), (170, 9.8)], 'glass_clear', 56, split=0); t = g.tree(bottle)
    g.lathe((0, -92, 0), (0, 1, 0), [(9, 31.15), (10.4, 31.7), (12, 31.15)], 'glass_clear', 56, cap=False, split=0); g.lathe((0, -92, 0), (0, 1, 0), [(90, 31.1), (91.4, 31.7), (93, 31)], 'glass_clear', 56, cap=False, split=0)
    g.lathe((0, -92, 0), (0, 1, 0), [(3, .1), (3, 22), (4.4, 28.4), (8, 30.2), (70, 30.2), (70.8, 29), (70.4, .1)], 'spirit', 48, split=.8); g.pipe([(0, 92, 0), (0, 60, 0), (3, 30, 2), (-4, 6, 3), (2, -14, -2), (8, -34, 4)], [8, 8.6, 8, 6, 6, 5], 'rag_white', 12)
    # the rag: a wad in the mouth and three folded tails that hang over the shoulder
    def cloth(path, wide, turn, folds, seed, mat='rag_white'):
        pts = [Vector(p) for p in curve3(path, 7)]; bm = bmesh.new(); rows = []; w = 18; sd = Vector((-math.sin(turn), 0, math.cos(turn)))
        for i, p in enumerate(pts):
            u = i / (len(pts) - 1); d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); n = d.cross(sd).normalized(); n = n if n.dot(Vector((math.cos(turn), .4, math.sin(turn)))) > 0 else -n; k = (.42 + .58 * sm(min(1, u * 1.5))) * wide; row = []
            for j in range(w + 1):
                v = j / w * 2 - 1; h = (3.2 * math.sin(v * folds + seed + u * 1.6) * (1 - .3 * u) + 1.6 * noise.noise(Vector((v * 2, u * 4, seed)))); end = (4 * noise.noise(Vector((v * 5, seed, 1))) if i == len(pts) - 1 else 0); row.append(p + sd * v * k + n * (h - 5 * v * v * (1 - u * .5)) + d * end)
            rows.append(row)
        f = [[bm.verts.new(V(p)) for p in r] for r in rows]; [bm.faces.new((f[i][j], f[i + 1][j], f[i + 1][j + 1], f[i][j + 1])) for i in range(len(rows) - 1) for j in range(w)]; o = g.add(bm, mat); m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .0011; m.offset = 0; return o
    g.blob([((0, 74, 0), (0, 92, 0), 9.4, 9), ((2, 95, 1), (13, 9, 12)), ((-5, 99, -3), (8, 8, 8)), ((6, 101, 4), (7, 7, 6))], 'rag_white', 2.2, 2, lambda p: p + p.normalized() * 2.2 * noise.noise(p * .16) if p.y > 84 else p)
    cloth([(3, 98, 2), (14, 101, 5), (22, 90, 9), (25, 70, 11), (28, 44, 13), (33, 22, 16)], 17, .45, 4.6, 1); cloth([(-3, 98, 0), (-13, 100, 2), (-20, 88, 4), (-22, 70, 6), (-25, 50, 8)], 14, 2.8, 5, 3); cloth([(0, 98, -3), (-1, 100, -13), (-2, 89, -20), (-1, 72, -22), (0, 54, -25)], 15, -1.6, 4.4, 6); cloth([(0, 97, 2), (1, 106, 4), (5, 115, 6), (12, 121, 9)], 10, .9, 4, 9)
    for i in range(4): g.pipe([((15.2 + .5 * math.sin(a * 3 + i)) * math.cos(a), 63 + i * 2.1 + .8 * math.sin(a + i), (15.2 + .5 * math.sin(a * 3 + i)) * math.sin(a)) for a in [k * math.tau / 40 for k in range(40)]], 1.1, 'rag_white', 8, True)
    g.orb((3, 66, 16.6), 2.6, 'rag_white'); g.pipe(curve3([(3, 66, 17), (6, 58, 20), (5, 48, 22), (8, 38, 26)]), .95, 'rag_white', 8); g.pipe(curve3([(3, 66, 17), (-3, 59, 19), (-4, 50, 20), (-8, 45, 24)]), .95, 'rag_white', 8); made.append(g)


# A stone, a lump of gold and one of uranium ore: the old game drew one lump in three colours.
for n_, p_, m_, k_ in (('rock', 19, 'rock_brown', 1), ('gold_nugget', 423, 'ore_gold', .62), ('uranium_ore', 426, 'ore_pale', .92)):
    if want(n_): g = Own(n_, p_); g.soft = (m_,); g.stone(m_, (50 * k_, 43 * k_, 46 * k_), 7, 22, 1.7, 5, .03); made.append(g)
