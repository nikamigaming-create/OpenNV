"""Small tools for building tin things in Blender: turned bodies, bent pipes, rounded boxes, paint that wears at its edges. Everything is
collected in parts; each part has a point it turns about and becomes one moving piece in the game. Runs inside Blender only.
"""
import math, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

# Skin, shirt, trousers (none is a dress) and hair of the four, in the order of FIGHTERS in cast.py.
LOSERS = (((.80, .57, .46), (.30, .37, .53), None, (.72, .70, .66)), ((.33, .21, .15), (.60, .56, .50), (.20, .21, .19), (.09, .08, .07)), ((.76, .57, .42), (.52, .29, .13), (.52, .29, .13), (.10, .08, .08)), ((.66, .46, .34), (.42, .51, .48), (.42, .51, .48), (.10, .08, .07)))
BOOTS = (.17, .11, .07)

parts = {}                                                               # name: (pivot, [objects])
pivot_of = {}
_now = None

def part(name, pivot=(0, 0, 0)):
    global _now
    _now = name
    parts[name] = []
    pivot_of[name] = Vector(pivot)

def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.clear()
    pivot_of.clear()

def _keep(mesh, colour, wear, smooth, bevel, sub=0, move=None):
    thing = bpy.data.objects.new('piece', mesh)
    bpy.context.collection.objects.link(thing)
    if move is not None: thing.matrix_world = move
    if bevel:
        m = thing.modifiers.new('edge', 'BEVEL')
        m.width = bevel
        m.segments = 2
        m.limit_method = 'ANGLE'
        m.angle_limit = math.radians(38)
        m.harden_normals = False
    if sub:
        m = thing.modifiers.new('round', 'SUBSURF')
        m.levels = m.render_levels = sub
    for p in mesh.polygons: p.use_smooth = smooth
    thing['colour'] = tuple(float(k) for k in colour)
    thing['wear'] = float(wear)
    parts[_now].append(thing)
    return thing

def turned(profile, colour, at=(0, 0, 0), sides=40, wear=.5, smooth=True, bevel=0., turn=None, squash=(1, 1)):
    """A body turned on a lathe: ``profile`` is a list of (radius, height)."""
    v, f = [], []
    n = len(profile)
    for r, z in profile:
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v.append((r * math.cos(a) * squash[0], r * math.sin(a) * squash[1], z))
    for i in range(n - 1):
        for k in range(sides):
            j = (k + 1) % sides
            f.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    f.append(tuple(reversed(range(sides))))
    f.append(tuple((n - 1) * sides + k for k in range(sides)))
    mesh = bpy.data.meshes.new('turned')
    mesh.from_pydata(v, [], f)
    mesh.update()
    return _keep(mesh, colour, wear, smooth, bevel, move=Matrix.Translation(at) @ (turn or Matrix()))

def box(size, colour, at=(0, 0, 0), bevel=.006, wear=.5, turn=None, taper=1.):
    x, y, z = (k / 2 for k in size)
    v = [(sx * x * (taper if sz > 0 else 1), sy * y * (taper if sz > 0 else 1), sz * z) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    mesh = bpy.data.meshes.new('box')
    mesh.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    mesh.update()
    return _keep(mesh, colour, wear, True, bevel, move=Matrix.Translation(at) @ (turn or Matrix()))

def pipe(points, radius, colour, sides=14, wear=.4, closed=False):
    """A round pipe along points; ``radius`` one number or one for each point."""
    p = [Vector(k) for k in points]
    n = len(p)
    radius = [radius] * n if isinstance(radius, (int, float)) else radius
    v, f = [], []
    up = None
    for i in range(n):
        ahead = (p[min(i + 1, n - 1)] - p[max(i - 1, 0)]).normalized()
        up = ahead.orthogonal().normalized() if up is None else (up - ahead * up.dot(ahead)).normalized()
        side = ahead.cross(up)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v.append(p[i] + (up * math.cos(a) + side * math.sin(a)) * radius[i])
    for i in range(n - 1):
        for k in range(sides):
            j = (k + 1) % sides
            f.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    f.append(tuple(reversed(range(sides))))
    f.append(tuple((n - 1) * sides + k for k in range(sides)))
    mesh = bpy.data.meshes.new('pipe')
    mesh.from_pydata(v, [], f)
    mesh.update()
    return _keep(mesh, colour, wear, True, 0)

def coil(radius, wire, low, high, rounds, colour, at=(0, 0), steps=16):
    n = int(rounds * steps)
    pipe([(at[0] + radius * math.cos(2 * math.pi * k / steps), at[1] + radius * math.sin(2 * math.pi * k / steps), low + (high - low) * k / n) for k in range(n + 1)], wire, colour, sides=8)

def ball(radius, colour, at, squash=(1, 1, 1), wear=.4, sides=24, rows=14):
    profile = [(max(radius * math.sin(math.pi * k / rows), 1e-4), -radius * math.cos(math.pi * k / rows)) for k in range(rows + 1)]
    return turned(profile, colour, at, sides, wear, turn=Matrix.Diagonal((*squash, 1)))

def rivets(places, radius, colour, out=(0, 0, 1)):
    turn = Vector((0, 0, 1)).rotation_difference(Vector(out)).to_matrix().to_4x4()
    for at in places:
        turned([(radius, 0), (radius * .92, radius * .35), (radius * .5, radius * .62), (radius * .05, radius * .7)], colour, at, 10, .8, turn=turn)

def words(text, size, colour, at, turn, deep=.006):
    curve = bpy.data.curves.new('words', 'FONT')
    curve.body = text
    curve.size = size
    curve.extrude = deep
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.resolution_u = 3
    thing = bpy.data.objects.new('words', curve)
    bpy.context.collection.objects.link(thing)
    thing.matrix_world = Matrix.Translation(at) @ turn
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    made = _keep(mesh, colour, .2, False, 0, move=thing.matrix_world.copy())
    bpy.data.objects.remove(thing)
    return made

def lump(balls, colour, wear=0, size=.012, smooth=6, hollows=()):
    """Soft bodies that flow into each other: ``balls`` are (x, y, z, radius) with an optional squash; ``hollows`` are pressed in."""
    data = bpy.data.metaballs.new('lump')
    data.resolution = size
    data.threshold = .6
    thing = bpy.data.objects.new('lump', data)
    bpy.context.collection.objects.link(thing)
    for b in (*balls, *hollows):
        e = data.elements.new(type='ELLIPSOID' if len(b) > 4 else 'BALL')
        e.co = b[:3]
        e.radius = b[3] * 1.45
        e.use_negative = b in hollows
        if len(b) > 4: e.size_x, e.size_y, e.size_z = b[4]
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(thing)
    made = _keep(mesh, colour, wear, True, 0)
    m = made.modifiers.new('soft', 'SMOOTH')
    m.iterations = smooth
    return made

def boot(x, y, z=0.):
    """One empty boot that stands on z, its toe towards -y."""
    pipe([(x, y, z), (x, y, z + .10), (x, y + .005, z + .20), (x, y + .01, z + .28)], [.058, .056, .060, .068], BOOTS, 20, .4)
    lump([(x, y - .05, z + .045, .058), (x, y - .12, z + .040, .052), (x, y + .02, z + .045, .055)], BOOTS, .4, .012, 4)
    box((.105, .25, .018), (.07, .06, .05), (x, y - .045, z + .010), .006, .2)

def flushed(thing, spots, colour):
    """Soft spots of another colour in the paint: each is (x, y, z, reach)."""
    thing['spots'] = [float(k) for spot in spots for k in spot]
    thing['blush'] = tuple(colour)

def _noise(p, size, seed):
    """Smooth noise in space, from 0 to 1."""
    q = p / size + seed * 17.31
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = np.sin((i[:, 0] + dx) * 127.1 + (i[:, 1] + dy) * 311.7 + (i[:, 2] + dz) * 74.7) * 43758.5453
                out = out + (h - np.floor(h)) * np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1]) * np.abs(1 - dz - f[:, 2])
    return out

def gathered(rust=(.30, .15, .07), metal=(.46, .44, .40), rays=48, reach=.35, seed=1):
    """Every part as points, normals, colours and triangles about its own pivot. Colour carries shade from what stands close, worn edges and grime."""
    graph = bpy.context.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    every, faces, at, got = [], [], 0, {}
    for name, things in parts.items():
        rows = []
        for thing in things:
            mesh = thing.evaluated_get(graph).to_mesh()
            mesh.calc_loop_triangles()
            m = np.array(thing.matrix_world)
            turn = m[:3, :3]
            v = np.array([p.co[:] for p in mesh.vertices]) @ turn.T + m[:3, 3]
            tri = np.array([t.vertices[:] for t in mesh.loop_triangles])
            normals = np.array([[mesh.corner_normals[l].vector[:] for l in t.loops] for t in mesh.loop_triangles]) @ np.linalg.inv(turn)
            normals /= np.linalg.norm(normals, axis=2, keepdims=True).clip(1e-9)
            if np.linalg.det(turn) < 0:
                tri = tri[:, ::-1]
                normals = normals[:, ::-1]
            corners = np.concatenate([np.repeat(tri.reshape(-1)[:, None], 1, 1).astype(float), np.round(normals.reshape(-1, 3), 2)], 1)
            _, first, back = np.unique(corners, axis=0, return_index=True, return_inverse=True)
            rows.append((v[tri.reshape(-1)[first]], normals.reshape(-1, 3)[first], back.reshape(-1, 3), thing['colour'], thing['wear'], np.array(thing.get('spots', [])).reshape(-1, 4), np.array(thing.get('blush', (0, 0, 0)))))
            every.append(v)
            faces.append(tri + at)
            at += len(v)
        got[name] = rows
    tree = BVHTree.FromPolygons(np.concatenate(every).tolist(), np.concatenate(faces).tolist())
    luck = np.random.default_rng(5)
    ways = luck.normal(size=(rays, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    out = {}
    for name, rows in got.items():
        vs, ns, cs, ts, count = [], [], [], [], 0
        for v, n, t, colour, wear, spots, blush in rows:
            shade = np.empty(len(v))
            for k in range(len(v)):
                start = Vector(v[k] + n[k] * .002)
                facing = ways @ n[k]
                hits = sum(1 for w in range(rays) if facing[w] > .12 and tree.ray_cast(start, Vector(ways[w]), reach)[0])
                shade[k] = 1 - hits / max((facing > .12).sum(), 1)
            rough = .6 * _noise(v, .035, seed) + .4 * _noise(v, .011, seed + 1)
            grime = _noise(v, .09, seed + 2)
            c = np.tile(np.array(colour, float), (len(v), 1)) * (.82 + .36 * grime)[:, None]
            bare = np.clip((rough - 1 + wear * .62) * 7, 0, 1)[:, None]
            c = c * (1 - bare) + np.array(metal) * (.55 + .6 * rough)[:, None] * bare
            red = np.clip((_noise(v, .02, seed + 3) - .62 + .3 * (1 - shade)) * 5, 0, 1)[:, None] * wear
            c = c * (1 - red) + np.array(rust) * (.7 + .7 * rough)[:, None] * red
            for *at, reach_ in spots:
                near = np.exp(-(((v - at) ** 2).sum(1) / reach_ ** 2))[:, None]
                c = c * (1 - near) + blush * near
            c *= (.22 + .78 * shade ** 1.3)[:, None]
            vs.append(v)
            ns.append(n)
            cs.append(c)
            ts.append(t + count)
            count += len(v)
        out[name] = (np.concatenate(vs) - np.array(pivot_of[name]), np.concatenate(ns), np.concatenate(cs).clip(0, 1), np.concatenate(ts), np.array(pivot_of[name]))
    return out

def saved(path, made):
    np.savez_compressed(path, names=list(made), **{f'{name}|{what}': data for name, rows in made.items() for what, data in zip('vnctp', rows)})

def seen(path, made, eyes, size=(700, 700), sun=(-.4, -.8, .9)):
    """Pictures of the finished parts with their painted colours, side by side."""
    import os
    for thing in list(bpy.data.objects): bpy.data.objects.remove(thing)
    paint = bpy.data.materials.new('paint')
    paint.use_nodes = True
    nodes = paint.node_tree.nodes
    look = nodes['Principled BSDF']
    look.inputs['Roughness'].default_value = .42
    look.inputs['Metallic'].default_value = .25
    col = nodes.new('ShaderNodeVertexColor')
    col.layer_name = 'c'
    paint.node_tree.links.new(col.outputs[0], look.inputs['Base Color'])
    for name, (v, n, c, t, p) in made.items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata((v + p).tolist(), [], t.tolist())
        layer = mesh.color_attributes.new('c', 'FLOAT_COLOR', 'POINT')
        layer.data.foreach_set('color', np.c_[c ** 2.2, np.ones(len(c))].ravel())
        mesh.materials.append(paint)
        mesh.normals_split_custom_set_from_vertices(n.tolist())
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(thing)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items else 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = size
    world = bpy.data.worlds.new('w')
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (.30, .32, .36, 1)
    lamp = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    lamp.data.energy = 3.2
    lamp.rotation_euler = Vector(sun).to_track_quat('Z', 'Y').to_euler()
    bpy.context.collection.objects.link(lamp)
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    bpy.context.collection.objects.link(eye)
    scene.camera = eye
    for k, (at, to, lens) in enumerate(eyes):
        eye.location = at
        eye.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
        eye.data.lens = lens
        scene.render.filepath = f'{path}-{k}.png'
        bpy.ops.render.render(write_still=True)
