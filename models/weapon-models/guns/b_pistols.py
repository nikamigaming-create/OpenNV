# The pistols. The old pictures look at each gun from in front and to one side, close by, so tracing their outline would give a wedge.
# Here every gun is drawn in true millimetres instead (x towards the muzzle, y down, z towards the right side), and the camera of the
# old picture is found from a few points that can be made out in it. The likeness is measured through that camera, and the same camera
# tells each corner where it lies in the picture.
import numpy as np
VIEW = os.environ.get('VIEW')
def turning(a, b, c):
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]) @ np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
def seen(p, X):
    """Where points in millimetres fall on the 640x400 page, and how far off they are."""
    q = np.asarray(X, float) @ turning(*p[:3]).T; d = p[5] * 100 - q[:, 2]; f = p[6] * 100; return np.stack([p[7] * 100 + f * (q[:, 0] + p[3] * 100) / d, p[8] * 100 + f * (q[:, 1] + p[4] * 100) / d], 1), d
def camera(pairs, left, yaw=.7, dist=3.):
    X = np.array([a for a, b in pairs], float); Y = np.array([b for a, b in pairs], float) / 2; mid = X.mean(0); best = None
    for pitch, roll, y in [(a, b, c) for a in (-.3, 0, .3) for b in (-.3, 0, .3) for c in (-yaw, yaw)]:
            R = turning(pitch, y + (math.pi if left else 0), roll); t = -(R @ mid) / 100; p0 = np.array([pitch, y + (math.pi if left else 0), roll, t[0], t[1], dist + (R @ mid)[2] / 100, 6.8, 3.2, 2.0]); p = p0.copy(); weak = np.array([0, 0, 0, 0, 0, 0, 2, 12, 12.])
            def off(p): return np.concatenate([(seen(p, X)[0] - Y).ravel(), weak * (p - np.array([0, 0, 0, 0, 0, 0, 6.8, 3.2, 2.0]))])
            lam, r = 1., off(p)
            for _ in range(400):
                J = np.stack([(off(p + np.eye(9)[i] * 1e-5) - r) / 1e-5 for i in range(9)], 1); step = np.linalg.solve(J.T @ J + lam * np.diag(np.diag(J.T @ J) + 1e-9), -J.T @ r); n = off(p + step)
                if n @ n < r @ r: p, r, lam = p + step, n, lam * .4
                else: lam *= 4
                if lam > 1e9: break
            if seen(p, X)[1].min() > 0 and (best is None or r @ r < best[1] @ best[1]): best = (p, r)
    return best
def spline(P, steps=5, closed=False):
    P = [np.array(p, float) for p in P]; n = len(P); out = []
    for i in range(n if closed else n - 1):
        b, c = P[i], P[(i + 1) % n]; a = P[i - 1] if closed or i else 2 * b - c; d = P[(i + 2) % n] if closed or i + 2 < n else 2 * c - b
        for k in range(steps): u = k / steps; out.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out if closed else out + [P[-1]]
class Shot(Gun):
    def __init__(s, name, pid, grip, left=False, pairs=(), yaw=.7, dist=3.):
        super().__init__(name, pid, 1, grip, left); s.m = .001; s.cutters = []; s.eye = None
        if pairs:
            s.eye, r = camera(pairs, left, yaw, dist); e = r[:-9].reshape(-1, 2) * 2
            if VIEW: print('MATCH eye', name, np.round(s.eye, 2), ' off:', ' '.join(f'{a:.0f},{b:.0f}' for a, b in e))
    def at(s, x, y, z=0): return Vector(((x - s.grip[0]) * .001, -z * .001, -(y - s.grip[1]) * .001))
    # z is given in millimetres to everything here, unlike the kit.
    def box(s, pts, z0, z1, mat, bevel=.8, holes=(), seg=2):
        o = s.slab(pts, z0, z1, mat, bevel * .001, holes)
        for m in o.modifiers: m.segments = seg if bevel > .45 else 1
        return o
    def both(s, pts, z, high, mat, bevel=.3): return [s.box(pts, f * (z - 1), f * (z + high), mat, bevel) for f in (1, -1)]
    def right(s, pts, z, high, mat, bevel=.3): return s.box(pts, z - 1, z + high, mat, bevel)
    def leftside(s, pts, z, high, mat, bevel=.3): return s.box(pts, -z + 1, -z - high, mat, bevel)
    def loft(s, secs, mat, bevel=0, seg=2):
        """Skins cross-sections given as rings of (x, y, z)."""
        bm = bmesh.new(); R = [[bm.verts.new(s.at(*p)) for p in ring] for ring in secs]; n = len(R[0])
        for a, b in zip(R, R[1:]): [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]
        bm.faces.new(R[0]); bm.faces.new(R[-1]); o = s.add(bm, mat, bevel * .001, seg); return o if bevel else s.soft(o)
    def soft(s, o):
        """Marks a part whose narrow faces are only its curve, not edges that wear."""
        o.data.attributes.new('soft', 'INT', 'FACE').data.foreach_set('value', [1] * len(o.data.polygons)); return o
    def bar(s, x0, x1, half, mat, bevel=.8, rake0=0, rake1=0, seg=2):
        """A length of something with one cross-section: half is its right side, (y, z) from the top down."""
        ring = list(half) + [(y, -z) for y, z in reversed(half) if z > 0]; top = min(y for y, _ in ring)
        return s.loft([[(x0 + rake0 * (y - top), y, z) for y, z in ring], [(x1 + rake1 * (y - top), y, z) for y, z in ring]], mat, bevel, seg)
    def sweep(s, path, mat, e=2., n=16, steps=5, cap=3, z=0, bevel=0, closed=False, ribs=None):
        """Something that runs along a path of (x, y, half width on the page, half thickness): grips, guards, triggers, hammers. e squares its section off."""
        P = spline(path, steps, closed) if steps > 1 else [np.array(p, float) for p in path]; rows = []; N = len(P)
        for i, p in enumerate(P):
            a, b = P[(i - 1) % N if closed else max(i - 1, 0)], P[(i + 1) % N if closed else min(i + 1, N - 1)]; d = (b - a)[:2]; d = d / max(np.linalg.norm(d), 1e-9); rows.append((p[:2], d, p[2], p[3]))
        if cap and not closed:
            def end(r, f): c, d, w, t = r; k = min(w, t); return [(c + d * f * k * math.sin(q) * .8, d, max(w - k * (1 - math.cos(q)), .05), max(t - k * (1 - math.cos(q)), .05)) for q in [math.pi / 2 * j / cap * .93 for j in range(1, cap + 1)]]
            rows = end(rows[0], -1)[::-1] + rows + end(rows[-1], 1)
        secs = []
        for j, (c, d, w, t) in enumerate(rows):
            ring = []
            for i in range(n):
                q = (i + .5) * math.tau / n; u, v = math.cos(q), math.sin(q); u, v = math.copysign(abs(u) ** (2 / e), u) * w, math.copysign(abs(v) ** (2 / e), v) * t; ring.append((c[0] - d[1] * u, c[1] + d[0] * u, v + z))
            secs.append(ring)
        if closed: secs.append(secs[0])
        o = s.loft(secs, mat, bevel)
        if closed: bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) > 4], context='FACES_ONLY'); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
        return o
    def pillow(s, pts, spine, rows, mat, z=0):
        """A carved grip: the outline drawn in towards its middle line as it gets thicker. rows are (how far in 0..1, half thickness)."""
        S = np.array(spine, float); to = []; rows = [*rows, (.96, rows[-1][1] + .1)]
        for p in np.array(pts, float):
            best = min((a + (b - a) * min(max(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0), 1) for a, b in zip(S, S[1:])), key=lambda q: np.linalg.norm(q - p)); to.append((p, best))
        for _ in range(12): to = [(p, (to[i - 1][1] + 2 * q + to[(i + 1) % len(to)][1]) / 4) for i, (p, q) in enumerate(to)]
        ring = lambda k, t: [(*(p + (q - p) * k), t + z) for p, q in to]; return s.loft([ring(k, -t) for k, t in rows[::-1]] + [ring(k, t) for k, t in rows], mat)
    def turn(s, a, b, rings, mat, z=0, n=32, bevel=.35, flat=1):
        o = s.round(a, b, rings, mat, z, n, flat, bevel * .001)
        for m in o.modifiers:
            if m.type == 'BEVEL': m.segments = 2 if bevel > .4 else 1
        return o
    def across(s, x, y, r, z0, z1, mat, n=20, bevel=.3):
        n = 10 if r < 2.2 else max(16, min(36, int(12 + r * 1.6)))
        return s.box([(x + r * math.cos(i * math.tau / n), y + r * math.sin(i * math.tau / n)) for i in range(n)], z0, z1, mat, bevel)
    def pin(s, x, y, r, z, high=.5, mat='gun_steel', sides=(1, -1)):
        for f in sides: s.across(x, y, r, f * (z - 1), f * (z + high), mat, 18, .25)
    def bolt(s, x, y, r, z, sides=(1, -1), a=.4, mat='gun_steel'):
        """A slotted screw."""
        c, q = math.cos(a), math.sin(a); h = math.asin(.2)
        for f in sides:
            s.across(x, y, r * .97, f * (z - 1), f * (z + .12), 'gun_dark', 16, 0)
            for turn in (0, math.pi): s.box([(x + r * math.cos(w), y + r * math.sin(w)) for w in [a + turn + h + (math.pi - 2 * h) * i / 9 for i in range(10)]], f * (z - 1), f * (z + .5), mat, .18, seg=1)
    def cut(s, o, make):
        """Takes what make draws out of o, before its edges are rounded."""
        for q in (o if isinstance(o, list) else [o]):
            k = len(s.parts); make(); new = s.parts[k:]; del s.parts[k:]
            for c in new:
                s.cutters.append(c); c.hide_render = True; m = q.modifiers.new('cut', 'BOOLEAN'); m.object = c; m.solver = 'EXACT'; m.material_mode = 'TRANSFER'; q.modifiers.move(len(q.modifiers) - 1, sum(x.type == 'BOOLEAN' for x in q.modifiers) - 1)
        return o
    def asleep(s): [setattr(m, 'show_viewport', False) for o in s.parts for m in o.modifiers]
    def word(s, words, x, y, size, z, mat='gun_dark', high=.15): s.asleep(); k = len(s.parts); s.text(words, (x, y), size, z, mat, high); [s.soft(o) for o in s.parts[k:]]
    def finish(s):
        [setattr(m, 'show_viewport', True) for o in s.parts for m in o.modifiers]; o = super().finish(); [bpy.data.objects.remove(c) for c in s.cutters]; return o
    def shade(s, o):
        """The kit's own shading of corners and rounded edges, reading the mesh in one go: on a mesh with many cuts the kit's takes minutes."""
        from mathutils.bvhtree import BVHTree
        me = o.data; get = lambda what, name, n, k=1, t=float: (lambda a: (what.foreach_get(name, a), a.reshape(-1, k) if k > 1 else a)[1])(np.zeros(n * k, np.float32 if t is float else np.int32)); np_, nv, nl = len(me.polygons), len(me.vertices), len(me.loops)
        co, normal, middle, area, corner = get(me.vertices, 'co', nv, 3).astype(float), get(me.polygons, 'normal', np_, 3).astype(float), get(me.polygons, 'center', np_, 3).astype(float), get(me.polygons, 'area', np_), get(me.corner_normals, 'vector', nl, 3); of = get(me.loops, 'vertex_index', nl, 1, int); start, many = get(me.polygons, 'loop_start', np_, 1, int), get(me.polygons, 'loop_total', np_, 1, int)
        soft = me.attributes.get('soft'); smooth = get(soft.data, 'value', np_, 1, int) if soft else np.zeros(np_)
        if soft: me.attributes.remove(soft)
        faces = [of[a:a + n].tolist() for a, n in zip(start, many)]; tree = BVHTree.FromPolygons(co.tolist(), faces); mv = me.attributes.get('moves'); of_ = get(mv.data, 'value', np_, 1, int) if mv else np.zeros(np_, int); alone = {k: BVHTree.FromPolygons(co.tolist(), [f for f, q in zip(faces, of_) if q == k]) for k, n in enumerate(s.names) if n in ('magazine', 'round')}; rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(20) for z in [1 - (i + .5) / 20]]; known = {}
        keys = [[(min(a, b), max(a, b)) for a, b in zip(f, f[1:] + f[:1])] for f in faces]; around = {}; [around.setdefault(e, []).append(i) for i, k in enumerate(keys) for e in k]; up = list(range(np_))
        def root(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for f in around.values(): [up.__setitem__(root(f[0]), root(q)) for q in f[1:]]
        out = np.ones((nl, 4), np.float32)
        for i, f in enumerate(faces):
            v = co[f]; thin = area[i] / max(np.linalg.norm(v - np.roll(v, 1, 0), axis=1).max(), 1e-6); turn = 0
            if thin < .0026 and not smooth[i]:
                for e in keys[i]:
                    for q in around[e]:
                        if q != i and (middle[q] - middle[i]) @ normal[i] < 0: turn = max(turn, math.acos(max(-1, min(1, normal[i] @ normal[q]))))
            edge, piece = 1 if thin < .0026 and turn > .25 else 0, (root(i) * .61803) % 1
            for l in range(start[i], start[i] + many[i]):
                n = Vector(corner[l].tolist()); w = int(of[l]); key = (w, int(of_[i]), round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in known: q = n.to_track_quat('Z', 'Y'); c = Vector(co[w].tolist()) + n * .0006; known[key] = 1 - .75 * sum(alone.get(int(of_[i]), tree).ray_cast(c, q @ r, .05)[0] is not None for r in rays) / len(rays)
                a = known[key]; out[l] = (.8 + .2 * a if many[i] > 12 and area[i] > 1e-4 else a, edge, piece, 1) # a wide face with cuts in it would show long dark wedges
        at = me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER'); at.data.foreach_set('color', out.ravel())
    def score(s, o):
        me = o.data; V = np.array([v.co for v in me.vertices]) * 1000; W = np.stack([V[:, 0] + s.grip[0], s.grip[1] - V[:, 2], -V[:, 1]], 1); long_, tall = np.ptp(W[:, 0]), np.ptp(W[:, 1]); near = -1 if s.left else 1; me.calc_loop_triangles(); T = np.array([t.vertices[:] for t in me.loop_triangles])
        uv = me.uv_layers[0].data; s.match = 0
        if s.eye is None: 
            for l in uv: l.uv = (0, 0)
        else:
            page = lambda X: (seen(s.eye, X)[0] - np.array(s.off)) / s.k; A = page(W); B = page(W * np.array([1, 1, -1]))
            for p in me.polygons:
                Q = B if -p.normal.y * near < -.02 else A
                for l in p.loop_indices: u = Q[me.loops[l].vertex_index]; uv[l].uv = (u[0] / s.w, 1 - u[1] / s.h)
            im = bpy.data.images.load(f'{PICS}/o{s.pid}.png'); old = np.array(im.pixels[:]).reshape(s.h, s.w, 4)[::-1, :, 3] > .5; ours = np.zeros((s.h, s.w), bool)
            for a, b, c in A[T]:
                area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if abs(area) < 1e-9: continue
                x0, x1 = max(int(min(a[0], b[0], c[0]) - .5), 0), min(int(max(a[0], b[0], c[0])) + 1, s.w); y0, y1 = max(int(min(a[1], b[1], c[1]) - .5), 0), min(int(max(a[1], b[1], c[1])) + 1, s.h)
                if x1 <= x0 or y1 <= y0: continue
                py, px = np.mgrid[y0:y1, x0:x1] + .5; w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / area; w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / area; ours[y0:y1, x0:x1] |= (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
            s.match = (old & ours).sum() / (old | ours).sum()
        print(f'MATCH {s.name} {s.match:.3f} triangles {len(T)} long {long_:.0f} tall {tall:.0f}', flush=True); s.k = float(max(long_ / s.w, tall / s.h)); s.match = float(s.match)
        if VIEW and s.eye is not None: s.look(o, W)
    def look(s, o, W):
        """For checking: the model as the old picture's camera has it."""
        q, d = seen(s.eye, W); me = o.data.copy(); c = bpy.data.objects.new('look', me); bpy.context.collection.objects.link(c); [setattr(x, 'hide_render', x is not c) for x in bpy.data.objects]; near = d.min()
        for v, p, e in zip(me.vertices, q, d): v.co = (p[0] / 100, -p[1] / 100, (near - e) * near / e / 25)
        for m in me.materials: m.diffuse_color = (*[(x / 255) ** 1.6 for x in P[m.name]], 1)
        if (W[0, 0] * 0 + (-1 if s.left else 1)) < 0: pass
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.collection.objects.link(cam); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 6.4; cam.data.clip_end = 1000; cam.location = (3.2, -2, 50); r = bpy.context.scene; r.camera = cam; r.render.engine = 'BLENDER_WORKBENCH'; r.render.resolution_x, r.render.resolution_y = 1280, 800; y = r.display.shading; y.light = 'STUDIO'; y.color_type = 'MATERIAL'; y.show_cavity = True; y.cavity_type = 'BOTH'; y.show_object_outline = False
        if r.world is None: r.world = bpy.data.worlds.new('w')
        r.world.color = (.3, .31, .29); r.render.filepath = f'{VIEW}/c_{s.name}.png'; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(c); bpy.data.objects.remove(cam); [setattr(x, 'hide_render', False) for x in bpy.data.objects]
def oct_(y0, y1, z, c=2., cb=None):
    """Half a box section with its corners taken off."""
    cb = c if cb is None else cb; return [(y0, z - c), (y0 + c, z), (y1 - cb, z), (y1, z - cb)]
rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
ring = lambda x, y, r, n=24, flat=1: [(x + r * math.cos(i * math.tau / n), y + r * flat * math.sin(i * math.tau / n)) for i in range(n)]
def slant(x0, y0, x1, y1, lean): return [(x0 + lean, y0), (x1 + lean, y0), (x1, y1), (x0, y1)]

def gun(name):
    """Builds a gun only when it is asked for."""
    want = [n for n in os.environ.get('ONLY', '').split(',') if n]; return lambda make: made.append(make(name)) if not want or name in want else None

# Colt 6520, the 10mm pistol: a tall square frame with a low slide on top, a comb of ribs below the muzzle and a ribbed brown fore-end.
@gun('pistol_10mm')
def _(name):
    g = Shot(name, 8, (36, 62), False, [((0, 0, 13), (243, 240)), ((186, 0, 13), (912, 70)), ((4, 48, 15), (245, 445)), ((186, 48, 15), (925, 450)), ((186, 48, -15), (1040, 452)), ((187, 8.5, 0), (990, 135)), ((150, 19, 15), (718, 250)), ((150, 48, 15), (718, 442)), ((10, 122, 12), (245, 715)), ((52, 122, 12), (365, 715))])
    # The slide runs back over a barrel that stays. The grip is hollow and the magazine goes up into it.
    with g.piece('slide'):
        s = g.bar(-5, 186, [(0, 6), (1.2, 9.5), (4.5, 13), (12, 14)], 'gun_grey', .7)
        g.cut(s, lambda: g.box(rect(98, -3, 134, 7.5), 2, 20, 'gun_dark', 0))
        g.cut(s, lambda: g.turn((-60, 8.5), (200, 8.5), [(.24, 7.7), (1, 7.7)], 'gun_dark', bevel=0))
        for i in range(9): g.cut(s, lambda: [g.box(slant(1 + i * 3.6, 2.4, 2.7 + i * 3.6, 11, 1.5), f * 12.4, f * 16, 'gun_dark', 0) for f in (1, -1)])
        g.right(rect(101, 3.5, 112, 6), 9, .9, 'gun_dark', .2)
        g.box([(150, 1), (166, -6.6), (170, -8), (180, -8), (182, -6), (183, 1)], -3.4, 3.4, 'gun_plate', .7); g.box([(174, -10), (181, -10), (181, -7), (170, -7)], -1.4, 1.4, 'gun_steel', .4); g.bar(158, 184, [(-2.4, 5.5), (1.5, 7.5)], 'gun_plate', .5)
        for f in (1, -1): g.box([(16, 1), (18, -4.8), (26, -4.8), (29, 1)], f * 1.7, f * 6.4, 'gun_black', .5); g.across(17.6, -2.4, .9, f * 3, f * 4.4, 'gun_white', 10, .1)
        g.box([(14, 1), (15, -1.6), (31, -1.6), (33, 1)], -7.4, 7.4, 'gun_black', .5)
    g.turn((60, 8.5), (189, 8.5), [(0, 7.4), (.985, 7.4), (1, 6.6), (1, 5), (.8, 5)], 'gun_steel'); g.turn((150, 8.5), (180, 8.5), [(0, 5.1), (1, 5.1)], 'gun_dark', bevel=0); g.bar(99, 133, [(2, 4.6), (3.4, 6.6), (8, 7.2)], 'gun_steel', .4)
    g.bar(-1, 185.5, [(11, 12.4), (13, 12.4)], 'gun_dark', 0); g.bar(-2, 186, [(12.8, 14.2), (19, 14.6)], 'gun_plate', .6); g.bar(0, 185, [(18, 13), (21, 13)], 'gun_dark', 0)
    b = g.bar(0, 186, [(20.4, 14), (21.4, 15), (46, 15), (48, 13)], 'gun_plate', .8)
    for y in (24.5, 30, 35.5, 41): g.cut(b, lambda: g.box(rect(172, y, 190, y + 3), -11.6, 11.6, 'gun_dark', 0))
    for y in (22.2, 27.7, 33.2, 38.7, 44.2): g.box(rect(184, y, 187.6, y + 2), -12.6, 12.6, 'gun_plate', .7)
    g.cut(b, lambda: [g.box(rect(4, y, 60, y + 2.4), f * 13.8, f * 17, 'gun_dark', 0) for f in (1, -1) for y in (25, 34, 43)])
    g.cut(b, lambda: [g.box(rect(98, 37.5, 142, 41), f * 13.4, f * 17, 'gun_dark', 0) for f in (1, -1)]); g.cut(b, lambda: [g.box(rect(149.3, 18, 150.7, 50), f * 14.2, f * 17, 'gun_dark', 0) for f in (1, -1)])
    g.pin(72, 31, 7.2, 14.6, .9, 'gun_plate'); g.pin(72, 31, 6.2, 14.6, 1.05, 'gun_dark')
    g.both(rect(102, 38.2, 134, 40.3), 14, .4, 'gun_steel', .25); g.pin(136, 35.5, 2.8, 14.5, 2.4); g.pin(72, 31, 4.2, 14, 2.2); g.both([(84, 26), (93, 23), (96, 26), (93, 44), (87, 45), (83, 40)], 14.6, 2.4, 'gun_steel', .7); g.both([(68, 29.8), (90, 32), (90, 35), (68, 32.6)], 14.6, 1.6, 'gun_steel', .4)
    g.both([(154, 24), (169, 23), (169, 45), (154, 45)], 14.4, 1.1, 'gun_plate', .5); g.both(rect(166, 24, 169.4, 34), 15, 1.6, 'gun_bright', .4); [g.bolt(x, y, 1.9, 15) for x, y in ((158, 41), (104, 25), (142, 45), (62, 45.4))]; g.word('10MM AUTO', 104, 34.5, 3.6, 14.95, 'gun_white')
    g.turn((183, 17.5), (188, 17.5), [(0, 3), (.8, 3), (1, 2.4), (1, 1.5), (.3, 1.5)], 'gun_steel', n=20)
    g.sweep([(-1, 15, 3, 3), (-6, 14, 3.4, 3.2), (-9, 9, 2.4, 3.2)], 'gun_steel', 3, 12, 4)
    grip = [(5, 46), (58, 46), (58, 54), (55, 66), (54, 119), (10, 119), (8, 80), (5, 62)]; h = g.box(grip, -13.6, 13.6, 'gun_black', 3.4, seg=3); g.cut(h, lambda: g.box(rect(12.6, 30, 49.4, 140), -9.2, 9.2, 'gun_dark', 0)); g.both([(11, 55), (41, 55), (41, 113), (13, 113), (11.5, 80)], 13, 1.5, 'gun_black', 1)
    g.both([(15, 59), (30, 59), (30, 110), (16.4, 110)], 13.8, 1.4, 'gun_wood_dark', .8)
    for i in range(12): g.both(rect(15.4, 61 + i * 4.1, 29.6, 63.1 + i * 4.1), 15, .9, 'gun_wood_dark', .45)
    g.both(rect(34, 60, 38.5, 110), 14, 1, 'gun_plate', .5); [g.box(rect(52, 72 + i * 4, 55.6, 74.2 + i * 4), -9, 9, 'gun_dark', .4) for i in range(11)]; [g.bolt(x, y, 2.1, 14.2) for x, y in ((36.2, 57), (36.2, 114.5))]
    h = g.box([(6, 117), (56, 117), (58, 121), (57, 126), (30, 129), (9, 126), (5, 122)], -14.4, 14.4, 'gun_plate', 1.6); g.cut(h, lambda: g.box(rect(12.6, 100, 49.4, 140), -9.2, 9.2, 'gun_dark', 0)); g.both(rect(14, 120, 48, 122), 14.2, .5, 'gun_dark', .2); g.pin(51, 112, 1.6, 13.4, .8)
    g.sweep([(58, 50, 1.6, 5), (60, 66, 1.6, 5), (66, 70.5, 1.7, 5), (84, 70.5, 1.7, 5), (96, 68, 2, 5), (101, 60, 2.6, 6), (101, 48, 3, 6)], 'gun_plate', 4, 12, 5)
    with g.piece('trigger'): g.sweep([(80, 46, 3.2, 3), (80, 54, 2.4, 3), (77.5, 60, 1.8, 3), (78.4, 66, 1.3, 2.8)], 'gun_steel', 3, 12, 5)
    g.sweep([(98, 54, 6, 9), (106, 56, 8.6, 11.5), (130, 58, 10.4, 12.6), (160, 58, 10.4, 12.6), (174, 56, 9, 11.5), (180, 53, 5.5, 8.5)], 'gun_wood_dark', 2.8, 24, 5)
    for i in range(14): x = 107 + i * 4.3; h = 9.6 + 1.6 * abs(math.sin(math.pi * i / 13)) ** .5; g.sweep([(x, 47.5, 1.25, 11.6), (x, 52, 1.25, 13.4), (x, 59, 1.25, 13.4), (x, 58 + h * .75, 1.25, 11.2), (x, 58 + h, 1.25, 6)], 'gun_wood_dark', 4, 12, 3, 0)
    g.box([(100, 45), (184, 45), (182, 51), (102, 51)], -12.4, 12.4, 'gun_black', 1); g.box([(128, 66), (164, 66), (162, 71), (130, 71)], -4.5, 4.5, 'gun_black', 1)
    with g.piece('magazine'):
        m = g.box(rect(14, 44, 48, 126), -8.2, 8.2, 'gun_steel', 1.4); g.cut(m, lambda: g.box(rect(16, 40, 46, 52), -6.6, 6.6, 'gun_dark', 0))
        for f in (1, -1): g.box(rect(16, 44, 46, 46), f * 5, f * 8.2, 'gun_steel', .5)
        for i in range(6): g.pin(26, 58 + i * 10.5, 1.7, 8, .12, 'gun_dark')
        g.both(rect(33, 54, 36, 118), 8.1, .5, 'gun_steel', .3); g.box(rect(17, 51, 45, 53), -6.4, 6.4, 'gun_plate', .3)
        g.box([(10, 126), (52, 126), (52, 131), (48, 134), (14, 134), (10, 131)], -11.5, 11.5, 'gun_plate', 1.4); g.both(rect(16, 129, 46, 130.6), 11.4, .5, 'gun_dark', .2)
    with g.piece('round'):
        g.turn((18.5, 46.5), (36.5, 46.5), [(0, 4.6), (.05, 5), (.12, 4.4), (.18, 5), (1, 4.95)], 'gun_brass', n=20, bevel=.2); g.turn((36.5, 46.5), (45, 46.5), [(0, 4.7), (.45, 4.5), (.8, 3.3), (1, 1.8)], 'gun_copper', n=20, bevel=.3)
    g.handling = dict(origin=(36, 62, .001), feed=dict(kind='magazine', piece='magazine', way=(0, 96), grab=(31, 130)), work=dict(piece='slide', way=(-42, 0), grab=(18, 6), springs=True, stays=True, chambers=True), trigger=dict(pivot=(80, 46), turn=16), round=True, port=(116, 2, 12))
    return g

# Desert Eagle: a three-cornered barrel over a slide with long arms, a rubber grip on a steel frame. The other has a longer magazine.
def eagle(g, long_=False):
    prof = lambda t: [(t, 6), (t + 1.2, 7.4), (15, 14.6), (18, 16)]
    with g.piece('slide'):
        s = g.bar(3, 82, prof(0) + [(43.6, 16), (45, 14.8)], 'gun_steel', .7, .0, 0)
        g.cut(s, lambda: g.box([(-5, -6), (24, -6), (3, 16), (3, 60), (-5, 60)], -30, 30, 'gun_steel', 0)); g.cut(s, lambda: g.box(rect(60, -6, 90, 11.5), -3, 30, 'gun_dark', 0))
        for i in range(9): g.cut(s, lambda: [g.box(rect(8 + i * 5, 17.5, 10.6 + i * 5, 42.4), f * 15, f * 20, 'gun_dark', 0) for f in (1, -1)])
        g.turn((58, 10), (84, 10), [(0, 9), (1, 9)], 'gun_grey', bevel=.3); g.right(rect(63, 6, 78, 10), 8, 1.6, 'gun_plate', .4)
    b = g.bar(82, 214, prof(0) + [(26.5, 15.4), (27.5, 14.4)], 'gun_steel', .7); g.cut(b, lambda: [g.box(rect(103, -3, 104, 30), f * 6, f * 20, 'gun_dark', 0) for f in (1, -1)])
    n = g.bar(213.6, 262, prof(0) + [(46, 16), (54, 14.5), (58, 10)], 'gun_steel', 1); g.cut(n, lambda: [g.box(rect(200, 45.2, 270, 46.2), f * 15, f * 20, 'gun_dark', 0) for f in (1, -1)])
    g.cut(n, lambda: g.turn((240, 11), (266, 11), [(0, 5.7), (1, 5.7)], 'gun_dark', bevel=0)); g.turn((255, 11), (262.8, 11), [(0, 8.4), (.92, 8.4), (1, 7.6), (1, 5.6), (0, 5.6)], 'gun_bright', bevel=.3)
    g.cut(n, lambda: [g.turn((254, 39), (266, 39), [(0, 2.6), (1, 2.6)], 'gun_dark', f * 8, 18, 0) for f in (1, -1)]); g.turn((258, 27), (263, 27), [(0, 5), (.8, 5), (1, 4.4)], 'gun_grey', n=24); g.box(rect(262.5, 26.4, 263.2, 27.6), -4, 4, 'gun_dark', 0)
    for f in (1, -1): g.turn((256, 39), (262.6, 39), [(0, 2.5), (.8, 2.5), (1, 2)], 'gun_grey', f * 8, 16, .2)
    g.bar(84, 236, [(-1.6, 3.6), (1, 4.4)], 'gun_steel', .4); [g.box(rect(90 + i * 8, -2, 92.4 + i * 8, .4), -4.2, 4.2, 'gun_dark', .2) for i in range(18)]
    g.box([(232, .6), (246, -6.8), (249, -8), (255, -8), (257, .6)], -2.4, 2.4, 'gun_black', .5); g.box([(230, .8), (232, -1.8), (258, -1.8), (260, .8)], -4.6, 4.6, 'gun_black', .5)
    with g.piece('slide'):
        for f in (1, -1): g.box([(10, 3), (12, -6), (22, -6.4), (25, 2.6)], f * 2, f * 8.4, 'gun_black', .6); g.across(10.6, -2.6, 1, f * 4, f * 6, 'gun_white', 10, .1)
        g.box([(8, 5), (9.6, -1.6), (28, -1.6), (30, 2)], -9, 9, 'gun_black', .7)
    g.bar(81, 214, [(27, 12), (47, 12)], 'gun_dark', 0); g.turn((78, 11), (84, 11), [(0, 8), (1, 8), (1, 5.8), (0, 5.8)], 'gun_grey', bevel=.3); g.turn((79, 11), (83, 11), [(0, 5.7), (1, 5.7)], 'gun_dark', bevel=0)
    with g.piece('slide'): g.bar(80, 213, [(31, 14.8), (32.4, 16.2), (45, 16.2)], 'gun_steel', .7); g.word('DESERT EAGLE', 116, 41.4, 4.6, 16.1)
    fr = g.bar(-1, 213, [(45.8, 14.6), (46.6, 15.4), (56, 15.4), (58.4, 13)], 'gun_grey', .8); g.cut(fr, lambda: [g.box(rect(120, 51, 206, 52.2), f * 14.8, f * 20, 'gun_dark', 0) for f in (1, -1)])
    g.sweep([(6, 50, 6, 11), (-4, 52, 4.6, 9.4), (-11, 56, 2.6, 7.4)], 'gun_grey', 3, 16, 4); g.sweep([(6, 40, 6, 4), (-1, 34, 5, 4), (-5, 25, 3.4, 4), (-9, 20, 2.2, 4.4)], 'gun_steel', 3.4, 14, 4)
    for i in range(4): g.box(rect(-10.4 + i * 1.3, 18.2 - i * .1, -9.8 + i * 1.3, 19.6), -4.2, 4.2, 'gun_dark', .1)
    for f in (1, -1):
        g.across(26, 14.5, 5, f * 12, f * 17.6, 'gun_bright', 24, .5); g.box([(24, 12.6), (39, 15), (41, 19), (38, 20.6), (25, 17.8)], f * 13, f * 19, 'gun_bright', .8); g.across(17, 19.5, 1.2, f * 14, f * 16.5, 'gun_red', 12, .15)
    g.pin(164, 50.6, 4, 15, 1.4); g.both([(161, 47.6), (173, 53.4), (175, 57), (171, 57.6), (160, 53.6)], 15, 2.2, 'gun_steel', .7); g.leftside([(66, 47), (104, 47.5), (106, 50), (88, 51.6), (68, 53)], 15, 2.2, 'gun_steel', .6)
    for x, y in ((112, 52), (201, 55), (62, 54), (30, 54)): g.pin(x, y, 1.7, 15.2, .5)
    g.word('.44 MAGNUM PISTOL', 116, 22.6, 3, 15.2, high=.35)
    # frame below, guard, trigger
    well = lambda: g.box([(19.6, 47), (51.6, 47), (45.2, 172), (13.2, 172)], -8.8, 8.8, 'gun_dark', 0); g.cut(fr, well); lower = g.box([(10, 57), (112, 57), (106, 63), (60, 65), (52, 72), (12, 72)], -13, 13, 'gun_grey', 1.4); g.cut(lower, well)
    g.sweep([(44, 66, 3.4, 6.5), (45.4, 82, 2.6, 6.5), (52, 90, 2.2, 6.5), (74, 91, 2, 6.5), (94, 91, 2.2, 6.5), (102, 87, 2.6, 6.8), (100.6, 78, 2.4, 6.8), (102, 62, 3.4, 7)], 'gun_steel', 4, 14, 5); [g.box(rect(102.4, 74 + i * 2.4, 104, 75.2 + i * 2.4), -5, 5, 'gun_dark', .2) for i in range(5)]
    
    with g.piece('trigger'): g.sweep([(70, 58, 4, 3.6), (71, 68, 3, 3.6), (68, 77, 2.2, 3.6), (69.6, 85, 1.5, 3.2)], 'gun_bright', 3, 14, 5)
    h = [(14, 60), (56, 60), (56, 74), (53.5, 90), (54, 120), (57, 158), (2, 156), (5, 130), (11, 100), (14, 80)]; g.cut(g.box(h, -12.4, 12.4, 'gun_steel', 3, seg=3), well)
    r = curve([(13, 62), (30, 60.6), (45, 62), (45.6, 80), (44.6, 100), (44.4, 125), (46, 152), (24, 151), (3.6, 149), (6.4, 128), (11.4, 100), (13.4, 80)], 3, True, (0, 2, 6, 8)); g.both(r, 9, 7.4, 'gun_rubber', 3.2)
    for k in range(2):
        for i in range(19): y = 83 + i * 2.9; g.both(rect(16 - i * .33 + k * 13.4, y, 28 - i * .33 + k * 13.4, y + 1.7), 16, .5, 'gun_rubber', .3)
    g.both(ring(29, 75, 5.6, 24, .8), 16, .45, 'gun_steel', .2); g.word('DE', 26, 76.6, 3.2, 16.3); g.bolt(24, 144, 2.4, 16.1); [g.box(rect(51, 96 + i * 5, 54.4 + i * .28, 98.4 + i * 5), -8, 8, 'gun_grey', .4) for i in range(11)]; g.leftside(ring(50, 78, 3.6, 18), 12, 2.6, 'gun_steel', .4)
    g.cut(g.box([(0, 153), (58.6, 156), (59, 161), (0, 158)], -14, 14, 'gun_bright', 1), well)
    with g.piece('magazine'): g.box([(20.4, 52), (50.6, 52), (45, 160), (14.6, 160)], -8.2, 8.2, 'gun_black', .8); [g.both(rect(24 - i * .8, 62 + i * 16, 27 - i * .8, 65 + i * 16), 7.4, 1, 'gun_dark', .1) for i in range(5)]
    with g.piece('round'): g.turn((24, 46), (52, 46), [(0, 6), (.05, 6), (.07, 5.4), (.62, 5.4), (.64, 5), (.82, 4.4), (.95, 2.6), (1, 1.4)], 'gun_brass', n=20, bevel=.1)
    if not long_:
        with g.piece('magazine'): g.box([(2, 157.6), (58, 160.4), (64, 163), (63, 167), (30, 169), (3, 165)], -13.4, 13.4, 'gun_black', 1.4); g.box(rect(18, 165, 40, 170), -6, 6, 'gun_steel', .8)
        return
    with g.piece('magazine'):
        m = g.box([(4, 156), (56, 158), (58, 186), (40, 189), (6, 182)], -11.4, 11.4, 'gun_black', 1.6); [g.pin(12 + i * 8.5, 170 + i * .8, 2.4, 11.3, .3) for i in range(3)]; [g.pin(12 + i * 8.5, 170 + i * .8, 1.5, 11.5, .3, 'gun_dark') for i in range(3)]
        g.both([(41, 161), (54, 162), (56, 184), (43, 186)], 11, 1, 'gun_steel', .5); [g.box(rect(54, 164 + i * 5, 57.8, 166 + i * 5), -7, 7, 'gun_steel', .4) for i in range(4)]
        g.box([(3, 181), (40, 187.6), (60, 184.6), (64, 187), (61, 191), (40, 194), (4, 187)], -13.4, 13.4, 'gun_plate', 1.2)
EYE = [((4, 3, 14), (222, 170)), ((76, 0, 13), (390, 135)), ((262, 2, 10), (1010, 62)), ((262, 57, 13), (1005, 365)), ((82, 57, 15), (400, 365)), ((262, 11, 0), (1078, 95)), ((262, 46, -15), (1115, 290)), ((262, 2, -9), (1100, 75)), ((3, 152, 14), (185, 680)), ((82, 31, 16), (392, 250)), ((214, 28, 16), (806, 200))]
@gun('desert_eagle')
def _(name): g = Shot(name, 18, (30, 82), False, EYE); eagle(g); g.handling = dict(origin=(30, 82, .001), feed=dict(kind='magazine', piece='magazine', way=(-6.4, 125), grab=(30, 164)), work=dict(piece='slide', way=(-44, 0), grab=(24, 28), springs=True, stays=True, chambers=True), trigger=dict(pivot=(70, 58), turn=14), round=True, port=(70, 4, 14)); return g
@gun('desert_eagle_ext')
def _(name): g = Shot(name, 404, (30, 82), False, [(a, ((x - 154) * .9104 + 197.6, (y - 20) * .9104 + 20)) for a, (x, y) in EYE]); eagle(g, True); g.handling = dict(origin=(30, 82, .001), feed=dict(kind='magazine', piece='magazine', way=(-6.4, 125), grab=(30, 180)), work=dict(piece='slide', way=(-44, 0), grab=(24, 28), springs=True, stays=True, chambers=True), trigger=dict(pivot=(70, 58), turn=14), round=True, port=(70, 4, 14)); return g

# The .44 Magnum revolver, and the same with a speed loader carried in a spring clip below the barrel.
def magnum(g, wood, metal='gun_plate'):
    C, R = 13.2, 21.6; g.turn((40, 0), (151.6, 0), [(0, 10.4), (.1, 10.4), (.12, 9.6), (.9, 9.2), (.905, 9.8), (.99, 9.8), (1, 9), (1, 5.9), (.6, 5.9)], metal); g.turn((100, 0), (130, 0), [(0, 5.85), (1, 5.85)], 'gun_dark', bevel=0)
    rib = g.bar(48, 150, [(-14.4, 3.8), (-13.6, 4.6), (-7, 4.6)], metal, .4); g.cut(rib, lambda: [g.across(66 + i * 15, -11, 1.9, -9, 9, 'gun_dark', 14, 0) for i in range(4)]); [g.box(rect(56 + i * 3, -14.8, 57.4 + i * 3, -14), -3.4, 3.4, 'gun_dark', .1) for i in range(22)]
    g.box([(123, -13.6), (138, -20.4), (143, -21.8), (148, -21.8), (149.6, -13.6)], -1.9, 1.9, metal, .5); g.box([(120, -13), (124, -15.6), (149, -15.6), (150.4, -13)], -3.6, 3.6, metal, .5); g.box([(142, -20.4), (147.6, -20.4), (148.2, -16), (138, -16)], -2.1, 2.1, 'gun_red', .2)
    # the shroud under the barrel with the ejector rod in it
    u = g.box([(50, 4), (118, 4), (117, 11), (106, 22), (100, 24.4), (50, 25.4)], -7, 7, metal, 2, seg=3); g.cut(u, lambda: [g.box([(60, 12.6), (98, 12.6), (101, 14.6), (98, 17), (60, 17)], f * 5.4, f * 9, 'gun_dark', 0) for f in (1, -1)]); g.turn((54, 14.8), (100, 14.8), [(0, 1.9), (1, 1.9)], 'gun_steel', 4.6, 12, .1); g.turn((54, 14.8), (100, 14.8), [(0, 1.9), (1, 1.9)], 'gun_steel', -4.6, 12, .1); g.pin(108, 12, 1.6, 6.8, .5)
    body = curve([(56, -13.6), (53, -16.4), (30, -17.4), (-2, -17.4), (-10, -14), (-18, -6), (-25, 5), (-29, 18), (-30, 32), (-26, 44), (-20, 56), (4, 54), (24, 49), (40, 47), (54, 43), (57, 34)], 2, True, (0, 1, 3, 10, 14, 15))
    g.box(body, -9, 9, metal, 1.6, [[(1, -9.6), (1, 36), (43, 36), (43, -9.6)]]); g.box([(-13, 34), (44, 35), (52, 41), (40, 46), (10, 50), (-13, 50)], -9.8, 9.8, metal, 1.4)
    for f in (1, -1): g.box(curve([(0.6, -6), (-7, -5), (-14, 4), (-17, 15), (-14, 28), (-7, 34.6), (.6, 35)], 3, True, (0, 6)), f * 7, f * 13.6, metal, 1.6)
    g.both([(-25, 14), (-16, 20), (-8, 36), (6, 41), (6, 47), (-10, 49), (-22, 44), (-27, 32)], 8.6, .8, metal, .5); g.both([(45, -8), (54, -8), (54, 40), (45, 36)], 8.6, 1.4, metal, .7); g.line((49.6, 6), (47.6, 35), 10, wide=.6, high=.12)
    for x, y, r, z in ((-20, 26, 2.1, 9.2), (-6, 45, 2, 9.4), (28, 42.5, 2, 9.6), (50, -13, 1.6, 8.8), (46, 42, 1.7, 9.6)): g.bolt(x, y, r, z)
    with g.piece('cylinder'):
        g.turn((-2, C), (46, C), [(0, 4), (1, 4)], 'gun_steel', n=16); rows = []; N = 72
        for x, r, d in ((1.4, R - 1, 0), (2.4, R, 0), (13, R, 0), (17, R, 1.6), (22, R, 3.4), (41.4, R, 3.4), (42.4, R - 1, 3)):
            ring_ = []
            for i in range(N): a = i * math.tau / N; k = (a + math.pi / 6) % (math.pi / 3) - math.pi / 6; q = r - d * max(0, 1 - (k / .25) ** 2) ** .5; ring_.append((x, C - q * math.cos(a), q * math.sin(a)))
            rows.append(ring_)
        c = g.loft(rows, metal, 0); c.modifiers.new('e', 'EDGE_SPLIT').split_angle = .6
        for i in range(6):
            a = i * math.tau / 6 + math.pi / 6; k = i * math.tau / 6; g.turn((40, C - 13.2 * math.cos(k)), (42.7, C - 13.2 * math.cos(k)), [(0, 5.6), (1, 5.6)], 'gun_dark', 13.2 * math.sin(k), 18, 0); p = (C - (R - .1) * math.cos(a + .32)); g.ball((7.6, p), 1.5, 'gun_dark', (R - .1) * math.sin(a + .32), 1)
            g.turn((1, C - 13.2 * math.cos(k)), (3, C - 13.2 * math.cos(k)), [(0, 6.6), (1, 6.6)], 'gun_brass', 13.2 * math.sin(k), 18, .2)
    with g.piece('cylinder'): g.turn((43, C), (50, C), [(0, 5), (1, 5)], 'gun_steel', n=18); g.sweep([(46, C + 2, 3, 3), (46, 26, 3, 3), (46, 36, 3.4, 3.4)], 'gun_steel', 3, 12, 4, 1, 0)
    g.box([(-5, -16.6), (-3, -20.6), (3, -20.6), (12, -18.6), (22, -18), (23, -16.6)], -4, 4, 'gun_black', .5)
    for f in (1, -1): g.box([(-5, -17), (-4.6, -24), (-.6, -24), (1, -17)], f * 1.6, f * 7, 'gun_black', .5); g.across(-1.6, -20, 1.5, f * 6, f * 8, 'gun_steel', 12, .2)
    g.sweep([(-12, 14, 7, 3.4), (-16, 3, 5.6, 3.4), (-18, -7, 4, 3.4), (-21.6, -14, 2.8, 4.2), (-27, -17.4, 1.8, 5.2)], 'gun_steel', 3, 14, 5); [g.box(rect(-27.6 + i * 1.5, -19.8 + i * .3, -26.9 + i * 1.5, -17.8), -4.6, 4.6, 'gun_dark', .1) for i in range(4)]
    g.leftside([(-17, 8), (-6, 10), (-4.6, 15), (-8, 19), (-18, 17)], 13, 2.4, 'gun_steel', .7); [g.leftside(rect(-15.6 + i * 2.2, 10.6, -14.6 + i * 2.2, 16.6), 15.2, .5, 'gun_dark', .1) for i in range(4)]
    g.word('.44 MAGNUM', 62, 2.2, 4, 9.2, 'gun_white', .5)
    g.sweep([(38, 45, 3, 5), (34, 53, 1.7, 4.8), (25, 63, 1.5, 4.6), (10, 68.6, 1.5, 4.6), (-5, 66, 1.6, 4.8), (-13, 57, 2.2, 5), (-15, 47, 3, 5)], 'gun_steel', 3.4, 14, 6); 
    with g.piece('trigger'): g.sweep([(8, 46, 4, 3.4), (9, 53, 2.7, 3.6), (6, 60, 1.9, 3.8), (7.2, 65, 1.3, 3.4)], 'gun_steel', 2.8, 14, 5)
    g.pin(8, 44, .4, .4, .1); [g.box(rect(9.6 - i * .4, 51 + i * 2, 10.8 - i * .5, 51.6 + i * 2), -2.6, 2.6, 'gun_dark', .1) for i in range(5)]
    # the steel of the grip shows along its front and under the butt
    g.box(curve([(-20, 42), (-16, 57), (-28, 70), (-39, 88), (-50, 106), (-56, 115), (-66, 118.6), (-76, 115), (-77, 100), (-66, 74), (-56, 48), (-36, 22)], 3, True, (0, 4)), -7, 7, 'gun_steel', 2.6, seg=3)
    g.sweep([(-31, 16, 9, 8.6), (-34, 30, 15.5, 13), (-38, 44, 18.4, 14.6), (-46, 59, 16.4, 14.4), (-56, 76, 14.8, 14.2), (-65.4, 90, 15.6, 15), (-71, 100, 15.8, 15)], wood, 2.5, 26, 5, 6)
    g.bolt(-55, 75, 3, 14.3, a=1.1); g.both(ring(-55, 75, 4.4, 20), 13.4, 1, 'gun_brass', .3); g.both(ring(-37, 38, 4.6, 20), 13.4, 1.6, 'gun_brass', .3); g.word('S', -38.7, 39.8, 3.4, 14.9)
# Where the cylinder's middle comes to lie when it is swung out: 21.8 beside the crane's hinge at (36, -9) instead of above it.
SWUNG = (27., -31.8)
def rounds_out(g, count):
    """The cartridges as they go into the open cylinder, seen only in the hand."""
    with g.piece('loader' if count > 1 else 'shell'):
        for i in range(count):
            a = i * math.tau / 6; y, z = SWUNG[0] - (13.2 * math.cos(a) if count > 1 else 13.2), SWUNG[1] + (13.2 * math.sin(a) if count > 1 else 0)
            g.turn((.6, y), (2.4, y), [(0, 6.6), (1, 6.6)], 'gun_brass', z, 18, .2); g.turn((2, y), (30, y), [(0, 5.5), (1, 5.4)], 'gun_brass', z, 18, .1); g.turn((29.6, y), (40, y), [(0, 5.3), (.3, 5.1), (.7, 3.8), (1, 1.6)], 'gun_copper', z, 18, .1)
        if count > 1: g.turn((-16, SWUNG[0]), (.4, SWUNG[0]), [(0, 6), (.06, 7.4), (.4, 7.4), (.44, 12), (.5, 20), (.96, 20.6), (1, 20)], 'gun_grey', SWUNG[1], 36, .5); g.turn((-22, SWUNG[0]), (-15, SWUNG[0]), [(0, 9), (.1, 10), (.9, 10), (1, 9)], 'gun_steel', SWUNG[1], 24, .4)
    each = dict(kind='rounds', piece='loader' if count > 1 else 'shell', way=(-60, 0), grab=(-14, 27, -31.8) if count > 1 else (6, 13.8, -31.8), open=True, each=count)
    g.handling = dict(origin=(*g.grip, .001), true=True, feed=each, work=dict(piece='cylinder', way=(0, 13.8, -31.8), grab=(22, 13.2, -10), pivot=(22, 36, -9), axis=(1, 0, 0), degrees=-90), trigger=dict(pivot=(8, 46), turn=16))
GRIP = [((151, -21, 0), (65, 135)), ((151, 10, 0), (95, 297)), ((-4, -24, 0), (665, 28)), ((10, 69, 0), (790, 500)), ((43, -5, -12), (510, 140)), ((43, 30, -12), (560, 290)), ((-26, -18, 0), (812, 105)), ((50, -14, -9), (450, 105)), ((104, 23, -6), (290, 335)), ((52, 43, -9), (590, 405)), ((-58, 120, 0), (1100, 652)), ((-86, 104, 0), (1228, 570)), ((-30, 72, 0), (940, 480)), ((93, 38, 0), (365, 400)), ((87, 65, 0), (425, 550)), ((75, 118, 0), (480, 745))]
@gun('magnum_44')
def _(name):
    g = Shot(name, 313, (-28, 34), False, [((151, 0, 0), (1155, 305)), ((148, -22, 0), (1205, 165)), ((151, 10, 0), (1140, 385)), ((-4, -24, 0), (590, 25)), ((10, 69, 0), (470, 608)), ((52, -15, 8), (790, 110)), ((-26, -18, 0), (492, 85)), ((52, 43, 9), (690, 505)), ((104, 23, 6), (955, 420)), ((-88, 106, 0), (68, 640)), ((-64, 120, 0), (180, 775)), ((-34, 72, 0), (330, 560))]); magnum(g, 'gun_wood'); rounds_out(g, 1); return g
@gun('magnum_44_speed')
def _(name):
    g = Shot(name, 398, (-28, 34), True, GRIP, .3); magnum(g, 'gun_wood'); A, B = np.array([93., 33.]), np.array([76., 113.]); at = lambda t: tuple(A + (B - A) * t / np.linalg.norm(B - A)); ux, uy = (B - A) / np.linalg.norm(B - A)
    g.box([(74, 20), (106, 18), (106, 26.4), (74, 27.4)], -8.4, 8.4, 'gun_steel', 1.2); g.both(rect(78, 10, 82, 24), 7, 1.4, 'gun_steel', .5); g.both(rect(97, 10, 101, 22), 7, 1.4, 'gun_steel', .5); g.sweep([(92, 24, 4, 5), (91, 32, 3.4, 5), (89.6, 40, 3.4, 5)], 'gun_steel', 4, 12, 4); g.pin(80, 23, 1.6, 8.2, .6); g.pin(99, 21.6, 1.6, 8.2, .6)
    g.turn(at(0), at(48), [(0, 7), (.03, 8.6), (.17, 8.6), (.2, 6.6), (.3, 6.6), (.33, 12), (.38, 20), (.44, 24.6), (.5, 26), (.8, 26), (.86, 25), (.9, 22), (1, 22)], 'gun_grey', n=40, bevel=.5)
    for i in range(14): a = i * math.tau / 14; g.sweep([(*(np.array(at(2)) + 8.5 * math.cos(a) * np.array([uy, -ux])), .8, .8), (*(np.array(at(7)) + 8.5 * math.cos(a) * np.array([uy, -ux])), .8, .8)], 'gun_steel', 2, 6, 1, 1, 8.5 * math.sin(a))
    g.turn(at(27), at(29), [(0, 26.3), (1, 26.3)], 'gun_steel', n=40)
    for i in range(6): a = i * math.tau / 6 + .3; o = np.array([uy, -ux]) * 15 * math.cos(a); p, q = np.array(at(42)) + o, np.array(at(84)) + o; g.turn(tuple(p), tuple(q), [(0, 6.4), (.06, 6.4), (.08, 5.7), (.1, 6.2), (.62, 6.2), (.64, 5.8)], 'gun_gold', 15 * math.sin(a), 16, .15); g.turn(tuple(p + (q - p) * .6), tuple(q), [(0, 5.7), (.35, 5.6), (.7, 4.4), (.92, 2.8), (1, 1.6)], 'gun_copper', 15 * math.sin(a), 16, .1)
    rounds_out(g, 6); return g

# The .223 pistol: a rifle's action cut down to a pistol, with two triggers, two red lamps and an amber grip.
@gun('pistol_223')
def _(name):
    g = Shot(name, 241, (4, 66), False, [((-4, 6, 12), (222, 85)), ((200, 2, 10), (1035, 48)), ((200, 2, -10), (1100, 50)), ((0, 30, 14), (238, 195)), ((220, 39.5, 0), (1130, 255)), ((190, -7, 0), (1000, 22)), ((160, 87, 11), (825, 480)), ((160, 55, 11), (830, 325)), ((83, 49, 11), (520, 285)), ((-32, 142, 10), (125, 640)), ((8, 170, 10), (250, 772)), ((70, 122, 0), (490, 603)), ((99, 74, 12), (573, 395)), ((194, 82, 0), (1010, 460))])
    top = [(0, 7), (1.4, 10.4), (5, 13.2), (9, 14)]
    b = g.bar(46, 192, top + [(28.6, 14), (30.4, 12.6)], 'gun_black', .8); g.cut(b, lambda: g.box(rect(104, -3, 163, 9.4), 4, 30, 'gun_dark', 0)); g.cut(b, lambda: [g.box(rect(56, 24, 186, 25.4), f * 13.2, f * 20, 'gun_dark', 0) for f in (1, -1)])
    g.turn((100, 9), (166, 9), [(0, 7.4), (1, 7.4)], 'gun_steel', bevel=0); g.right(rect(118, 4.4, 134, 8.6), 6, 1.4, 'gun_plate', .3); [g.box(rect(150 + i * 3, 1.4, 151.4 + i * 3, 9), 5, 7.7, 'gun_dark', .1) for i in range(4)]
    g.bar(190, 201, [(1.2, 6.6), (2.6, 9.6), (6, 12.4), (9.6, 13), (28, 13), (29.6, 11.6)], 'gun_black', 1); g.bar(188.6, 190.6, [(-.4, 7.4), (1.2, 11), (5, 13.9), (9, 14.7), (28.8, 14.7), (30.8, 13)], 'gun_plate', .4)
    g.turn((196, 13), (203, 13), [(0, 9), (.8, 9), (1, 8), (1, 5), (.2, 5)], 'gun_plate', bevel=.4); g.turn((192, 13), (198.6, 13), [(0, 5.2), (1, 5.2)], 'gun_dark', bevel=0)
    g.box([(182, .8), (187, -5.6), (194, -7.4), (195.4, -7.4), (196.4, .8)], -1.7, 1.7, 'gun_black', .5); g.bar(178, 199, [(-1.8, 3.8), (1, 5)], 'gun_black', .5)
    g.bar(52, 100, [(-1.4, 3.4), (.8, 4.4)], 'gun_black', .4); [g.box(rect(54 + i * 4, -1.9, 55.8 + i * 4, .3), -4, 4, 'gun_dark', .15) for i in range(11)]
    # breech: end cap, dark ring, bolt with its handle
    g.bar(-6, 38, [(1, 5), (3, 9.6), (8, 13), (12, 13.6), (29, 13.6), (31, 12)], 'gun_black', 1.6, -.0); g.bar(37, 47, [(1.6, 6.4), (3, 9.6), (6, 12), (9.6, 12.6), (30, 12.6)], 'gun_dark', .3); g.bar(40, 43.4, [(.4, 6.6), (1.8, 10), (5.4, 12.8), (9.4, 13.5), (30, 13.5)], 'gun_plate', .4)
    g.bolt(18, 12, 2.4, 13.6, a=.9); g.both([(-2, 19), (30, 19), (30, 21), (-2, 21)], 13.4, .5, 'gun_plate', .2); g.turn((-10, 14), (-5, 14), [(0, 6), (.2, 7.6), (1, 8)], 'gun_plate', n=28, bevel=.5); g.turn((-11, 14), (-9, 14), [(0, 2.4), (1, 2.4)], 'gun_steel', n=16)
    with g.piece('bolt'):
        g.sweep([(42, 14, 2.6, 2.6), (42, 14.2, 2.6, 2.6)], 'gun_steel', 2, 12, 1, 1, 12.6)
        P = [(42, 13, 13.0), (43, 13.6, 17), (45, 17, 21), (48, 23, 23)]
        for a, c in zip(P, P[1:]): bm = bmesh.new(); A, B = g.at(*a), g.at(*c); d = (B - A).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); L = [[bm.verts.new(q + (u * math.cos(i * math.tau / 14) + w * math.sin(i * math.tau / 14)) * .0024) for i in range(14)] for q in (A - d * .0006, B + d * .0006)]; [bm.faces.new((L[0][i], L[0][(i + 1) % 14], L[1][(i + 1) % 14], L[1][i])) for i in range(14)]; bm.faces.new(L[0]); bm.faces.new(L[1]); g.add(bm, 'gun_steel')
        g.ball((48.6, 25, ), 4.6, 'gun_steel', 23.4)
    # lower barrel
    g.turn((60, 39.5), (221, 39.5), [(0, 10), (.72, 10), (.725, 11), (.8, 11), (.805, 10.4), (.88, 10.4), (.89, 12.2), (.985, 12.2), (1, 11), (1, 6), (.8, 6)], 'gun_black', n=36, bevel=.4); g.turn((200, 39.5), (214, 39.5), [(0, 6), (1, 6)], 'gun_dark', bevel=0); [g.turn((207 + i * 3.6, 39.5), (208.6 + i * 3.6, 39.5), [(0, 12.35), (1, 12.35)], 'gun_dark', n=36, bevel=0) for i in range(3)]
    g.box([(56, 29), (190, 29), (190, 34), (56, 40)], -8, 8, 'gun_black', 1); g.pin(175, 34, 3.4, 9.6, 3.6, 'gun_bright'); g.pin(175, 34, 1.4, 13, .4, 'gun_dark'); g.both([(150, 31), (182, 31), (182, 37.4), (150, 37.4)], 8, 2.4, 'gun_plate', .5); g.both(rect(88, 31.6, 144, 33.6), 8, 2.2, 'gun_steel', .4)
    # the round frame behind the triggers
    g.box(curve([(2, 28), (40, 28), (82, 30), (84, 52), (86, 78), (60, 80), (36, 79), (22, 72), (10, 58), (2, 44)], 3, True, (0, 2, 4)), -11, 11, 'gun_black', 2)
    for x, y, q in ((22, 48, 14.5), (62, 50, 17)): g.pin(x, y, q, 10.4, 2.6, 'gun_black'); g.pin(x, y, q * .72, 12.6, .9, 'gun_plate'); g.pin(x, y, q * .56, 13.2, .7, 'gun_black')
    g.bolt(22, 48, 3.4, 13.8); g.bolt(62, 50, 3.4, 13.8, a=1.3); [g.pin(62 + 7 * math.cos(i * 1.047 + .5), 50 + 7 * math.sin(i * 1.047 + .5), 1, 13.6, .5) for i in range(6)]
    g.both([(38, 36), (46, 34), (47, 66), (39, 70)], 10.6, 2, 'gun_plate', .7); g.both(rect(30, 34, 52, 37.6), 10.6, 2.8, 'gun_steel', .6); g.bolt(42.6, 61, 1.8, 12.6); g.bolt(30, 71, 2, 11.2); g.bolt(78, 73, 2, 11.2)
    # the box ahead of the triggers, its lamps and the clip
    m = g.box([(82, 47), (160, 54), (161, 88), (146, 88), (122, 79), (82, 77)], -12, 12, 'gun_black', 1.2); g.both([(82, 47.6), (160, 54.4), (160, 56.6), (82, 49.8)], 11.6, 1, 'gun_steel', .35); g.both([(157.4, 56), (160, 56.2), (161, 87), (158.4, 87)], 11.6, 1, 'gun_steel', .35)
    g.cut(m, lambda: [g.box([(92, 68.6), (134, 72), (134, 79), (92, 77.4)], f * 11, f * 20, 'gun_dark', 0) for f in (1, -1)])
    for x, y in ((99, 73.4), (120.4, 75.2)):
        g.pin(x, y, 3.1, 10.6, 1.8, 'gun_steel')
        for f in (1, -1): g.ball((x, y), 2.4, 'gun_lamp', f * 12.2, .8)
    g.both([(104, 72.2), (115.6, 73.2), (115.6, 75.4), (104, 74.4)], 10.6, 1.3, 'gun_steel', .3); g.both([(125, 74), (132, 74.6), (132, 77), (125, 76.4)], 10.6, 1.3, 'gun_steel', .3)
    g.both([(96, 54.4), (148, 59), (148, 66.6), (96, 63)], 11.8, .6, 'gun_plate', .3); g.word('.223', 101, 61.6, 4.4, 12.4, 'gun_white'); [g.bolt(x, y, 1.6, 12) for x, y in ((88, 53), (152, 62), (152, 82), (88, 73))]
    with g.piece('magazine'):
        c = g.box(rect(159, 50, 184, 84), -8.6, 8.6, 'gun_dark', 1.2); [g.both(rect(163 + i * 5, 54, 165.4 + i * 5, 82), 8.2, .9, 'gun_black', .3) for i in range(4)]; g.box([(160, 83), (186, 83), (186, 87.6), (162, 87.6)], -7, 7, 'gun_black', 1)
        g.box([(184, 48), (194, 48), (192.6, 80), (185.4, 80)], -6.4, 6.4, 'gun_plate', 1); g.both(rect(187, 54, 190.6, 74), 6.2, .6, 'gun_dark', .2); g.turn((174, 82.6), (200, 82.6), [(0, 2.4), (.7, 2.4), (.72, 4.2), (.95, 4.2), (1, 3.4)], 'gun_steel', n=20); g.box([(184, 76), (194, 76), (193, 85), (185, 85)], -4, 4, 'gun_plate', .8)
    # guard and both triggers
    g.sweep([(21, 72, 2.4, 3.6), (22, 88, 1.8, 3.6), (30, 103, 1.6, 3.6), (45, 115, 1.5, 3.6), (64, 122, 1.5, 3.6), (78, 119, 1.5, 3.6), (84, 107, 1.5, 3.6), (86, 90, 1.6, 3.6), (87, 74, 2.2, 3.6)], 'gun_steel', 3.4, 14, 6)
    for x in (40, 63):
      with g.piece('trigger' if x == 63 else ''): k = 0 if x == 40 else 6; g.sweep([(x, 74, 4, 2.8), (x + 1.4, 83 + k * .3, 2.8, 3), (x, 92 + k * .8, 2, 3.2), (x + 2.4, 99 + k, 1.4, 3)], 'gun_steel', 3, 14, 5)
    # grip: frame strap, wood, butt plate
    g.box(curve([(6, 40), (26, 66), (31, 90), (33, 108), (30, 122), (30, 146), (34, 152), (34, 164), (24, 170), (8, 171), (-31, 143), (-28, 112), (-14, 76), (-4, 40)], 2, True, (0, 13)), -6.4, 6.4, 'gun_black', 1.6)
    w = curve([(-1, 34), (3, 40), (12, 58), (25, 71), (29, 88), (31, 104), (27, 118), (24, 140), (20, 162), (8, 165), (-12, 152), (-32, 139), (-33.6, 120), (-31, 102), (-21, 84), (-17, 66), (-10, 46), (-5, 35)], 3, True, (0, 8, 11))
    g.pillow(w, [(1, 44), (6, 74), (0, 104), (-4, 132), (6, 152)], [(0, 5), (.015, 9), (.07, 12.2), (.17, 14.4), (.32, 15.8), (.52, 16.6), (.8, 17)], 'gun_wood'); g.box([(-34, 137.6), (-11, 152), (9, 166), (24, 166), (24, 171), (7, 171.6), (-13, 157.6), (-35, 142.4)], -13.4, 13.4, 'gun_steel', 1.2); g.bolt(4, 82, 2.6, 17.1); g.bolt(-3, 132, 2.6, 17.1)
    g.handling = dict(origin=(4, 66, .001), feed=dict(kind='magazine', piece='magazine', way=(0, 70), grab=(174, 84)), work=dict(piece='bolt', way=(-36, 0), grab=(48, 25, 23), springs=True, stays=True, chambers=True), trigger=dict(pivot=(63, 74), turn=12), port=(130, 4, 12))
    return g

# The 14mm pistol: a round-shouldered slide with a tail, windows in its side, a magazine ahead of the trigger and a great wooden grip.
@gun('pistol_14mm')
def _(name):
    g = Shot(name, 22, (44, 72), False, [((52, 2, 6), (330, 110)), ((195, 0, 6), (1050, 30)), ((195, 62, 14), (1050, 405)), ((195, 62, -14), (1142, 400)), ((0, 24, 0), (130, 235)), ((203, 13, 0), (1110, 135)), ((13, 86, 12), (155, 560)), ((70, 122, 12), (400, 775)), ((97, 113, 11), (560, 710)), ((117, 27, 15), (640, 215)), ((181, 52, 15), (985, 350)), ((80, 60, 15), (445, 405))])
    s = g.bar(44, 196, [(1.6, 5), (3, 8), (7, 12), (12, 14.8), (17, 15.8), (24, 15.8), (28.6, 14.6)], 'gun_grey', .6)
    g.cut(s, lambda: g.box(rect(92, -3, 126, 13), 2, 30, 'gun_dark', 0)); g.turn((84, 13), (130, 13), [(0, 10), (1, 10)], 'gun_steel', bevel=0); g.right(rect(104, 6, 118, 10), 8, 1.8, 'gun_plate', .3)
    g.bar(46, 195, [(-.8, 4.4), (4, 6.4)], 'gun_black', .5)
    for i in range(13): g.box([(50 + i * 11, .6), (51.4 + i * 11, -2.6), (56 + i * 11, -2.6), (57.4 + i * 11, .6)], -4, 4, 'gun_steel', .5)
    # tail
    with g.piece('bolt'):
        g.turn((40, 16), (92, 16), [(0, 10.6), (1, 10.6)], 'gun_steel', n=28, bevel=.4)
        g.loft([[(x, y0 + (y1 - y0) * (.5 - .5 * math.cos(a)), t * math.sin(a)) for a in [i * math.tau / 24 for i in range(24)]] for x, y0, y1, t in ((0, 22, 27, 3), (3, 18.6, 29.6, 6.4), (10, 14, 31.6, 9.6), (22, 9, 34, 12), (36, 4.6, 37, 13.6), (50, 2.4, 36, 14.2), (56, 2.4, 32, 14))], 'gun_grey', 0)
        for i in range(6): g.both([(22 + i * 4.6, 13 - i), (24 + i * 4.6, 12.6 - i), (26 + i * 4.6, 29 - i * .2), (24 + i * 4.6, 29.2 - i * .2)], 10.6 + i * .55, 1.8, 'gun_plate', .4)
        for f in (1, -1): g.box([(46, 3), (48, -5), (55, -5), (57, 3)], f * 1.8, f * 6.6, 'gun_black', .6)
    g.box([(180, 0), (184, -6), (191, -7), (192.6, 0)], -2, 2, 'gun_steel', .5)
    g.bar(56, 195, [(28, 13), (34, 13)], 'gun_dark', 0)
    fr = g.box([(52, 32), (196, 32), (196, 62), (82, 62), (66, 48)], -15, 15, 'gun_black', 1.6); g.box([(50, 31), (118, 31), (118, 34.4), (52, 34.4)], -15.6, 15.6, 'gun_plate', .5)
    g.cut(fr, lambda: [g.box(q, f * 13, f * 20, 'gun_dark', 0) for f in (1, -1) for q in (rect(119, 33, 137, 54), rect(140, 32.6, 157, 54), rect(160, 32.2, 180, 54))])
    for a, b_ in ((121.6, 136), (142.6, 156), (162.6, 179)): g.both([(a, 36), (b_, 35), (b_, 53), (a, 53)], 12.6, 1.6, 'gun_plate', .7); [g.both(rect(a + 2, 39 + i * 4, b_ - 2, 40.2 + i * 4), 14.1, .3, 'gun_dark', .1) for i in range(3)]
    for a in (115.4, 137.4, 157.4, 180.4): g.both(rect(a, 28.6, a + 2.2, 55), 14.6, 1.5, 'gun_grey', .4)
    g.both(rect(113, 55, 183, 57), 14.6, .7, 'gun_dark', .2); g.both(rect(113, 43, 116, 57), 14.6, 1, 'gun_grey', .4); g.both(rect(186, 30, 194.6, 60), 14.4, 1.1, 'gun_grey', .6); [g.bolt(x, y, 1.8, 15) for x, y in ((90, 56), (74, 47), (108, 38))]; g.bolt(190.4, 56, 1.8, 15.4); g.word('14MM', 84, 45.6, 4.6, 15, 'gun_white')
    g.pin(100, 51, 3, 14.6, 2); g.both([(86, 49.6), (100, 49), (100, 53), (87, 52.4)], 14.8, 1.4, 'gun_steel', .4)
    # muzzle
    g.turn((188, 14), (204, 14), [(0, 14.2), (.8, 14.2), (.92, 13.4), (1, 12), (1, 10.6), (.86, 9), (.86, 7.4), (.1, 7.4)], 'gun_grey', n=40, bevel=.4); g.turn((184, 14), (200, 14), [(0, 7.6), (1, 7.6)], 'gun_dark', bevel=0); g.turn((193, 14), (195, 14), [(0, 14.7), (1, 14.7)], 'gun_dark', n=40, bevel=0)
    g.box([(195, 34), (203.6, 35), (203.6, 58), (201, 61), (195, 61)], -13, 13, 'gun_black', 1.4); g.turn((200, 43), (206, 43), [(0, 5), (.8, 5), (1, 4), (1, 2.4), (.3, 2.4)], 'gun_steel', n=24)
    # rail, magazine
    g.box([(122, 61), (198, 61), (196, 73), (126, 73), (122, 68)], -10.4, 10.4, 'gun_dark', 1); g.box([(158, 61), (186, 61), (186, 75.6), (160, 75.6)], -11.6, 11.6, 'gun_plate', 1); w = g.box([(103, 60), (134, 60), (133, 70), (103, 72)], -12.2, 12.2, 'gun_plate', 1.2); well = lambda: g.box([(108.6, 40), (135.6, 40), (131.6, 80), (102.6, 80)], -10.8, 10.8, 'gun_dark', 0); g.cut(w, well); g.cut(fr, well); [g.both(rect(164 + i * 5, 64, 166 + i * 5, 73), 11.4, .5, 'gun_dark', .15) for i in range(4)]
    with g.piece('magazine'):
        m = g.box([(109.4, 44), (134.6, 44), (125, 101), (98, 100)], -10.4, 10.4, 'gun_black', 1.4); g.both([(107.6, 73), (112, 73), (106.4, 97), (102, 97)], 10, 1, 'gun_plate', .5); g.both([(116, 73), (120.4, 73), (114.8, 97), (110.4, 97)], 10, 1, 'gun_plate', .5)
        g.box([(97.4, 101.6), (125.6, 102.6), (124, 116), (110, 117), (96, 114)], -11.6, 11.6, 'gun_plate', 1.4); g.box([(99, 99), (124, 100), (124, 104), (98, 103)], -10, 10, 'gun_dark', .3); [g.box([(127 - i * 1.6, 76 + i * 9), (130 - i * 1.6, 76 + i * 9), (129.5 - i * 1.6, 79 + i * 9), (126 - i * 1.6, 79 + i * 9)], -6, 6, 'gun_dark', .3) for i in range(3)]; g.both(ring(110, 109, 2.2, 14), 11.4, .5, 'gun_steel', .2)
    # guard, trigger
    g.sweep([(76, 54, 2.6, 5), (77, 66, 2.2, 5), (82, 76, 1.9, 5), (92, 79.6, 1.8, 5), (102, 79, 1.9, 5), (106, 70, 2.4, 5)], 'gun_steel', 3.4, 14, 6); 
    with g.piece('trigger'): g.sweep([(90, 55, 4, 3.4), (91, 66, 3, 3.6), (88.6, 71.6, 2, 3.6), (89.6, 76, 1.3, 3.2)], 'gun_steel', 3, 14, 5)
    # grip
    g.pillow(curve([(36, 33), (56, 33), (72, 47), (86, 63), (83, 73), (72, 75), (58, 66), (44, 52), (38, 43)], 3, True, (0, 1)), [(46, 38), (60, 52), (76, 67)], [(0, 6), (.03, 10), (.12, 11.8), (.3, 12.9), (.6, 13.5)], 'gun_wood')
    g.pillow(curve([(34, 46), (45, 46), (57, 54), (68, 64), (74.6, 78), (75, 96), (73, 112), (71, 125), (40, 127.4), (14, 124), (12, 108), (12.6, 88), (15.6, 71), (23, 55)], 4, True, (8, 9)), [(41, 66), (43, 84), (42, 108)], [(0, 8), (.02, 12), (.08, 15.4), (.2, 17.4), (.4, 18.6), (.7, 19)], 'gun_wood')
    g.box([(38, 40), (60, 40), (74, 60), (68, 76), (40, 76)], -10, 10, 'gun_wood_dark', 1); g.bolt(45, 80, 3, 19.1); g.bolt(43, 110, 3, 19.1); g.bolt(62, 55, 2.2, 13.6)
    g.handling = dict(origin=(44, 72, .001), feed=dict(kind='magazine', piece='magazine', way=(-14, 86), grab=(111, 112)), work=dict(piece='bolt', way=(-30, 0), grab=(36, 20), springs=True, stays=True, chambers=True), trigger=dict(pivot=(90, 56), turn=14), port=(110, 2, 14))
    return g

# Mauser C96: the broom handle.
@gun('mauser')
def _(name):
    g = Shot(name, 122, (8, 52), True, [((204, 0, 0), (40, 205)), ((199, -19, 0), (65, 112)), ((204, 7, 0), (55, 268)), ((66, -10, -9), (800, 128)), ((2, -20, 0), (1200, 88)), ((64, 20, -11), (822, 285)), ((63, 98, 0), (870, 605)), ((62, 88, -11), (825, 565)), ((-12, 112, 0), (1255, 600)), ((12, 148, 0), (1140, 715)), ((21, 30, -9), (1085, 325)), ((34, 80, -11), (1000, 540)), ((34, -18, 0), (980, 88))], .3)
    g.turn((60, 0), (205, 0), [(0, 9.6), (.1, 9.6), (.13, 8.8), (.2, 8.3), (.9, 7), (.905, 7.6), (.99, 7.6), (1, 6.8), (1, 4.5), (.5, 4.5)], 'gun_black', n=36); g.turn((130, 0), (160, 0), [(0, 4.45), (1, 4.45)], 'gun_dark', bevel=0)
    g.turn((190, 0), (200, 0), [(0, 8.2), (1, 8.2)], 'gun_black', n=36); g.box([(178, -5), (178, -8.4), (190, -9.6), (194, -11), (196, -17), (198, -19), (201, -19), (201, -5)], -2, 2, 'gun_black', .5)
    e = g.bar(-2, 72, [(-10.6, 7), (-9.4, 8.6), (-1, 9.4), (8, 9.4)], 'gun_black', .7, 0, 0); g.cut(e, lambda: g.box(rect(44, -14, 62, -4), -5, 5, 'gun_dark', 0)); g.cut(e, lambda: [g.box(rect(6, -6, 40, -1), f * 8.6, f * 20, 'gun_dark', 0) for f in (1, -1)]); g.box(rect(38, -9.2, 62, -4), -4.6, 4.6, 'gun_steel', .6)
    g.loft([[(x, y - r * math.cos(a), r * math.sin(a)) for a in [i * math.tau / 24 for i in range(24)]] for x, y, r in ((70, -.6, 10.6), (77, -.2, 10.3), (84, 0, 9.4))], 'gun_black', 0)
    # tangent sight, bolt end, hammer
    hb = g.box([(-3, -9), (-3, -16), (0, -17.6), (32, -16.6), (37, -9)], -6.4, 6.4, 'gun_black', .8); g.cut(hb, lambda: [g.box(rect(4, -14.6, 26, -12), f * 5.8, f * 9, 'gun_dark', 0) for f in (1, -1)]); g.box([(36, -9), (39, -13), (64, -11), (66, -9)], -5, 5, 'gun_plate', .7)
    g.box([(5, -17), (6, -19.8), (30, -19), (33, -16.4)], -4.2, 4.2, 'gun_steel', .5); g.box([(12, -18), (13.4, -21.8), (18, -21.8), (19.4, -18)], -5.8, 5.8, 'gun_steel', .6); [g.box(rect(21 + i * 2.2, -19.8, 21.6 + i * 2.2, -19), -3.4, 3.4, 'gun_dark', .05) for i in range(5)]; g.pin(31, -14, 1.8, 6, 1); g.box([(3, -17), (4, -22), (7, -22), (8, -17)], -3.4, 3.4, 'gun_black', .5)
    with g.piece('bolt'):
        g.turn((0, -2.4), (40, -2.4), [(0, 5), (1, 5)], 'gun_steel', n=24, bevel=.2); g.turn((-9, -2.4), (4, -2.4), [(0, 5.6), (.1, 6.4), (.5, 6.4), (.55, 5.4), (1, 5.4)], 'gun_steel', n=28)
        for i in range(16): a = i * math.tau / 16; g.sweep([(-8.2, -2.4 - 6.3 * math.cos(a), .7, .7), (-4.4, -2.4 - 6.3 * math.cos(a), .7, .7)], 'gun_plate', 2, 6, 1, 1, 6.3 * math.sin(a))
    h = g.box(curve([(x - 7, y) for x, y in ((0, 12), (-2, 0), (-5, -8), (-4, -17), (2, -21), (8, -18), (9, -10), (6, -4), (7, 8))], 4), -2.6, 2.6, 'gun_steel', .7); g.cut(h, lambda: g.across(-5.2, -13.6, 3.2, -9, 9, 'gun_dark', 18, 0)); g.box([(-14, -15), (-10.4, -20), (-7, -21), (-10, -13)], -3.6, 3.6, 'gun_steel', .5)
    # frame with its milled panels
    f_ = g.box([(-3, 5), (73, 5), (76, 9), (70, 20), (68, 26), (34, 26), (24, 32), (4, 34), (-4, 24)], -10.4, 10.4, 'gun_black', .9)
    g.cut(f_, lambda: [g.box(q, f * 9.4, f * 20, 'gun_plate', 0) for f in (1, -1) for q in ([(38, 10), (66, 10), (62, 22), (38, 22)], rect(18, 9, 34, 23), rect(1, 9, 14, 20))])
    g.both(rect(23, 13, 30, 19), 9, 1.2, 'gun_plate', .4); g.pin(8, 14.6, 2.6, 9.2, 1.3); g.leftside([(-2, 2), (3, 2), (4, 14), (0, 16), (-3, 12)], 10, 1.8, 'gun_steel', .6); g.pin(27.6, 27, 1.6, 10, .6); g.word('WAFFENFABRIK MAUSER', 39.6, 16.4, 1.55, 9.5, high=.25); g.word('9', 4.4, 31, 5, 10.5, 'gun_red', .1)
    for i in range(5): g.both(rect(41 + i * 4.4, 19.4, 43 + i * 4.4, 20.4), 9.2, .5, 'gun_dark', .1)
    # magazine ahead of the trigger
    m = g.box([(35, 22), (68, 22), (66.4, 58), (65, 98), (56, 95), (36, 82)], -10, 10, 'gun_black', 1); g.cut(m, lambda: [g.box([(41, 32), (61.6, 32), (60, 85), (42, 76)], f * 9.2, f * 20, 'gun_plate', 0) for f in (1, -1)])
    g.box([(33.6, 80), (57, 94), (68.6, 97.6), (68.6, 101.6), (62, 103.6), (55, 98.6), (33.6, 84.6)], -10.6, 10.6, 'gun_plate', .9); g.across(60, 100, 2.4, -5, 5, 'gun_steel', 14, .4); g.pin(39, 28, 1.6, 9.8, .6); g.bolt(64, 27, 1.5, 9.9)
    # guard and trigger
    g.sweep([(37, 70, 3, 4.4), (33, 75, 1.8, 4.4), (26, 76, 1.6, 4.4), (20.6, 70, 1.6, 4.4), (18.6, 58, 1.8, 4.4), (18, 40, 2.4, 4.4)], 'gun_black', 3.4, 14, 6); 
    with g.piece('trigger'): g.sweep([(28, 28, 3.4, 2.8), (29.2, 38, 2.8, 3), (27, 47, 2, 3), (28.2, 55, 1.4, 2.8)], 'gun_steel', 3, 14, 5)
    # grip: steel strap all round, brown grooved panels
    out = curve([(20, 26), (19, 50), (20, 90), (23, 130), (22, 141), (15, 148), (4, 147), (-6, 138), (-12, 120), (-10, 96), (-5, 64), (-2, 40), (-4, 26)], 4, True, (0, 12)); g.box(out, -6.6, 6.6, 'gun_black', 1.6)
    g.sweep([(8.6, 37, 8.2, 8.6), (7.6, 52, 9.2, 10.4), (6, 75, 11.2, 12), (5.4, 100, 13.4, 13.4), (6, 122, 14.4, 14), (7, 130, 13.8, 13.6)], 'gun_wood_dark', 2.4, 28, 6, 4)
    for i in range(20):
        y = 42 + i * 4.7; t = (y - 37) / 95; c = 8.6 - 3.4 * min(t * 1.6, 1) + (t > .85) * .6; w = 8.2 + 6.1 * min(1, t * 1.15); k = 9.3 + 4.9 * min(1, t * 1.2); q = .94; g.sweep([(c, y - .9, w * q, k), (c, y, w * 1.02, k + .95), (c, y + .9, w * q, k)], 'gun_wood_dark', 2.4, 20, 1, 0)
    for f in (1, -1): g.across(6.6, 86, 3.4, f * 10, f * 14, 'gun_steel', 20, .3); g.box(rect(4, 85.5, 9.2, 86.5), f * 13, f * 14.1, 'gun_dark', 0)
    g.sweep([(2, 146, 1.2, 1.2), (0, 152, 1.2, 1.2), (6, 155.6, 1.2, 1.2), (12, 152, 1.2, 1.2), (11, 146, 1.2, 1.2)], 'gun_steel', 2, 10, 5)
    with g.piece('clip'):
        g.box(rect(38.4, -66, 40.6, -8), -5.4, 5.4, 'gun_steel', .4)
        for i in range(7): y = -12.6 - i * 8; g.turn((40, y), (59, y), [(0, 4.9), (.05, 4.9), (.08, 4.6), (.9, 4.4), (1, 3.9)], 'gun_brass', n=18, bevel=.1); g.turn((58, y), (70, y), [(0, 3.9), (.5, 3.4), (.85, 1.9), (1, .8)], 'gun_copper', n=18, bevel=.1)
    g.handling = dict(origin=(8, 52, .001), true=True, feed=dict(kind='rounds', piece='clip', way=(0, -64), grab=(50, -50), open=True, each=99), work=dict(piece='bolt', way=(-26, 0), grab=(-6, -2.4), springs=True, stays=True, chambers=True), trigger=dict(pivot=(28, 28), turn=16), port=(52, -9, 6)); return g

# The zip gun has no picture of its own, only a sign with its name. A pipe on a carved board, a nail for a striker, rubber bands to drive it.
@gun('zip_gun')
def _(name):
    g = Shot(name, 300, (6, 34)); P = 'gun_wood'
    o = curve([(-26, 6), (-10, 3), (30, 3), (96, 4), (108, 7), (110, 14), (102, 21), (74, 23), (40, 24), (31, 32), (27, 48), (22, 72), (17, 96), (6, 101), (-14, 97), (-20, 88), (-14, 66), (-10, 46), (-14, 32), (-27, 24), (-31, 14)], 4); g.pillow(o, [(100, 13), (30, 13), (4, 20), (4, 50), (-1, 86)], [(0, 6), (.03, 9.4), (.12, 11.8), (.28, 13.2), (.55, 14)], P)
    # barrel: water pipe with its thread, a coupling and a cap
    with g.piece('barrel'):
        g.turn((44, 0), (168, 0), [(0, 9), (.9, 9), (.905, 8.7), (.985, 8.7), (1, 8), (1, 5.4), (.7, 5.4)], 'gun_grey', bevel=.4); g.turn((135, 0), (158, 0), [(0, 5.35), (1, 5.35)], 'gun_dark', bevel=0); g.turn((43.6, 0), (52, 0), [(0, 5.35), (1, 5.35)], 'gun_dark', bevel=0); [g.turn((156.6 + i * 1.7, 0), (157.6 + i * 1.7, 0), [(0, 9.1), (.5, 9.5), (1, 9.1)], 'gun_grey', bevel=0) for i in range(6)]; [g.turn((45.4 + i * 1.7, 0), (46.4 + i * 1.7, 0), [(0, 9.1), (.5, 9.6), (1, 9.1)], 'gun_grey', bevel=0) for i in range(5)]
    g.turn((18, 0), (45, 0), [(0, 11.4), (.06, 13), (.94, 13), (1, 11.4)], 'gun_rust', n=6, bevel=.8); g.turn((-10, 0), (19, 0), [(0, 9.6), (.1, 12), (.3, 12.4), (.32, 11.2), (.36, 11.2), (.38, 12.4), (.92, 12.4), (1, 11.4)], 'gun_grey', bevel=.6); [g.sweep([(-7 + 0, -12 * math.cos(a), .9, .9), (-2, -12.2 * math.cos(a), .9, .9)], 'gun_grey', 3, 8, 1, 1, 12.2 * math.sin(a)) for a in [i * math.tau / 14 for i in range(14)]]
    # weld between barrel and coupling
    for i in range(11): a = i * math.tau / 11 + .2; g.ball((45.6 + .5 * math.sin(i * 5.1), 9.8 * math.cos(a)), 1.9 + .4 * math.sin(i * 2.3), 'gun_steel', 9.8 * math.sin(a))
    # striker: a cut nail in a spool, a spring and the rubber bands to the hooks
    g.turn((-52, 0), (-6, 0), [(0, 5.4), (.03, 5.8), (.07, 5.8), (.08, 2.3), (1, 2.3)], 'gun_steel', n=20, bevel=.25); g.turn((-46, 0), (-34, 0), [(0, 8.6), (.12, 9), (.24, 9), (.3, 6), (.7, 6), (.76, 9), (.88, 9), (1, 8.6)], 'gun_wood_dark', n=28, bevel=.4)
    for i in range(8): x = -32 + i * 2.8; g.turn((x, .3), (x + 1.3, -.3), [(0, 4), (.3, 4.6), (.7, 4.6), (1, 4)], 'gun_steel', n=18, bevel=0)
    g.pin(56, 12, 1.5, 12, 6); g.pin(56, 12, 2.6, 17.4, .8)
    for k in (-1.1, 1.1):
        for f in (1, -1): g.sweep([(-40, k, 1.3, .7, ), (-30, 1.2 + k, 1, .7), (10, 6 + k, 1, .7), (52, 11.4 + k * .9, 1.1, .7), (58, 12 + k * .8, 1.2, .7)], 'gun_rust' if k > 0 else 'gun_tan', 3, 10, 4, 1, f * 15.6)
        g.sweep([(-40.6 + k, -8.8, .9, 1), (-41.2 + k, 0, .9, 1), (-40.6 + k, 6, .9, 1)], 'gun_tan', 3, 8, 3, 1, 0)
    for f in (1, -1): g.box(rect(-42.6, -2.4, -37.6, 2.6), f * 5, f * 16.3, 'gun_tan', .6)
    g.box([(-30, 5), (-22, -2), (-17, -14), (-13, -15.6), (-11, -14), (-13, -9), (-12, 6)], -3.4, 3.4, 'gun_steel', .7); g.box(rect(-16, -17.4, -11, -13), -6, 6, 'gun_steel', .7)
    # pipe clamps round barrel and board
    for x in (66, 94):
        g.bar(x, x + 9, [(-10, 0), (-9.8, 3.4), (-7.8, 7.2), (-4, 9.9), (2, 11.8), (5, 14.2), (16, 14.8), (22, 12.6), (25, 6)], 'gun_steel', .4); [g.bar(x + 1.6 + i * 1.7, x + 2.4 + i * 1.7, [(-10.25, 0), (-10.05, 3.5), (-8, 7.4), (-4.2, 10.1), (-1, 11)], 'gun_dark', 0) for i in range(4)]
        g.right(rect(x - .6, 6, x + 9.6, 15), 14, 3.4, 'gun_steel', .8); g.turn((x + 4.5, 3.4), (x + 4.5, 17.6), [(0, 2.6), (.9, 2.6), (.92, 3.6), (1, 3.6)], 'gun_steel', 18.4, 16, .2)
    g.turn((116, 0), (128, 0), [(0, 9.2), (.1, 10.3), (.9, 10.3), (1, 9.2)], 'gun_rubber', bevel=.2); g.turn((119.4, .3), (125.4, -.3), [(0, 10.2), (.1, 10.9), (.9, 10.9), (1, 10.2)], 'gun_rubber', bevel=.2)
    for i in range(7): g.turn((130 + i * 1.5, 0), (131.4 + i * 1.5, .2), [(0, 9), (.5, 9.9), (1, 9)], 'gun_copper', n=28, bevel=0)
    # sights
    g.box([(148, -7), (149, -13.6), (152, -14.4), (153, -7)], -1.2, 1.2, 'gun_steel', .4); g.box(rect(145, -10, 156, -8), -3, 3, 'gun_steel', .6)
    for f in (1, -1): g.box([(24, -11), (24, -17.4), (28, -17.4), (30, -11)], f * 1.4, f * 5, 'gun_steel', .4)
    g.box(rect(21, -13.6, 33, -11), -5.4, 5.4, 'gun_steel', .5)
    # trigger of bent sheet, guard of strip iron
    with g.piece('trigger'): g.sweep([(36, 20, 3, 3.2), (39, 28, 2, 3.4), (38, 36, 1.4, 3.4), (42, 44, 1.1, 3.2)], 'gun_rust', 5, 12, 5)
    g.sweep([(74, 24.4, 1.1, 6), (66, 26, 1.1, 6), (62, 34, 1, 6), (57, 48, 1, 6), (46, 53.6, 1, 6), (34, 53, 1, 6), (25, 50, 1.2, 6)], 'gun_steel', 6, 12, 5); g.turn((70, 24), (70, 27.6), [(0, 2.4), (.7, 2.4), (1, 1.6)], 'gun_steel', n=16)
    g.both([(-22, 8), (6, 8), (10, 14), (6, 20), (-20, 20)], 12.6, 1.5, 'gun_rust', .5); [g.bolt(x, y, 2.2, 14, a=x) for x, y in ((-17, 14), (3, 14))]; g.pin(37, 17, 1.8, 13, 1.6); g.bolt(84, 14, 2.2, 13.2)
    # tape and cord about the grip
    ax = lambda t: (13 - 14 * t, 46 + 50 * t)
    for i, (t, m) in enumerate(((.12, 'gun_cloth'), (.28, 'gun_cloth'), (.44, 'gun_leather'), (.6, 'gun_cloth'), (.74, 'gun_cloth'))): c = np.array(ax(t)) + (-4 - t * 2, 0); w = (19.4, 19, 19, 19, 19)[i]; g.sweep([(c[0] + 1.3, c[1] - 5.2, w - .5, 14.9), (c[0] + 1.05, c[1] - 4.2, w + .3, 15.6), (c[0] - 1.05, c[1] + 4.2, w + .3, 15.6), (c[0] - 1.25, c[1] + 5, w - .5, 14.9)], m, 4, 32, 1, 0)
    # a tally cut in the board
    for i in range(4): g.both([(32 + i * 3, 9), (33 + i * 3, 9), (32.6 + i * 3, 18), (31.6 + i * 3, 18)], 13.4, .35, 'gun_wood_dark', .05)
    with g.piece('shell'): g.turn((47, 0), (49, 0), [(0, 6.6), (1, 6.6)], 'gun_brass', n=20, bevel=.2); g.turn((48.6, 0), (74, 0), [(0, 5), (1, 4.9)], 'gun_brass', n=20, bevel=.1); g.turn((73.6, 0), (82, 0), [(0, 4.7), (.6, 3.4), (1, 1.4)], 'gun_copper', n=20, bevel=.1)
    g.handling = dict(origin=(6, 34, .001), feed=dict(kind='rounds', piece='shell', way=(0, -60), grab=(62, 0), open=True), work=dict(piece='barrel', way=(44, 0), grab=(122, 0)), trigger=dict(pivot=(36, 20), turn=14))
    return g
