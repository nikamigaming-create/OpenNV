"""Turns a sculpted shape into a mesh the game can draw: inside Blender.

The shape is filled with small cubes, its skin is taken off, thinned out where it is plain, and cut open along the underside of every
limb so that it lies flat on a picture.
"""
import bmesh
import bpy
import numpy as np
import openvdb

LONGEST = .25                             # metres. A longer side of a triangle means that a limb is gone
FINE_IN_COARSE = 4                        # small cubes along the side of a large one


def cubes(shape, low, high, size):
    """Distances to the drawn skin in cubes of this size. Only the ones close to the skin are measured finely."""
    low = np.asarray(low, float)
    many = np.ceil((np.asarray(high) - low) / (size * FINE_IN_COARSE)).astype(int)
    rough = size * FINE_IN_COARSE
    middles = low + (np.indices(many).reshape(3, -1).T + .5) * rough - size / 2
    far = shape.in_parts(middles, lambda p: shape.smooth(p)[0])
    close = np.nonzero(np.abs(far) < rough * 1.8 + .02)[0]
    whole = np.repeat(np.repeat(np.repeat(np.clip(far, -.05, .05).reshape(many), FINE_IN_COARSE, 0), FINE_IN_COARSE, 1), FINE_IN_COARSE, 2)
    corner = np.stack(np.unravel_index(close, many), 1) * FINE_IN_COARSE
    inside = np.indices((FINE_IN_COARSE,) * 3).reshape(3, -1).T
    cell = (corner[:, None] + inside).reshape(-1, 3)
    whole[tuple(cell.T)] = shape.in_parts(low + cell * size, lambda p: shape.skin(p)[0])
    return whole.astype('f4'), low


def peel(whole, low, size):
    """The skin as a mesh in Blender."""
    grid = openvdb.FloatGrid(.05)
    grid.copyFromArray(whole)
    points, quads = grid.convertToQuads(isovalue=0.)
    mesh = bpy.data.meshes.new('skin')
    mesh.from_pydata((np.asarray(points) * size + low).tolist(), [], np.asarray(quads).tolist())
    thing = bpy.data.objects.new('skin', mesh)
    bpy.context.collection.objects.link(thing)
    return thing


def only_largest(thing):
    """Drops crumbs that hang in the air."""
    form = bmesh.new()
    form.from_mesh(thing.data)
    form.verts.ensure_lookup_table()
    seen, best = set(), []
    for start in form.verts:
        if start.index in seen: continue
        piece, edge = [start], [start]
        seen.add(start.index)
        while edge:
            for e in edge.pop().link_edges:
                for v in e.verts:
                    if v.index not in seen: seen.add(v.index), piece.append(v), edge.append(v)
        if len(piece) > len(best): best = piece
    keep = {v.index for v in best}
    bmesh.ops.delete(form, geom=[v for v in form.verts if v.index not in keep], context='VERTS')
    form.to_mesh(thing.data)
    form.free()


LEVELS = 4                                # of need, each thinned out by itself


def thin(thing, triangles, wanted):
    """Takes points away until about so many triangles are left. ``wanted(points)``: 0 to 1, how much each place needs its points.

    The tool's own weights drown the shape: it then empties whole limbs before it touches a head. So every level of need gets its own turn.
    """
    mesh = thing.data
    places = np.empty(len(mesh.vertices) * 3, 'f4')
    mesh.vertices.foreach_get('co', places)
    level = np.minimum((np.clip(wanted(places.reshape(-1, 3)), 0, 1) * LEVELS).astype(int), LEVELS - 1)
    many = np.bincount(level, minlength=LEVELS)
    dense = 1 + 3 * np.arange(LEVELS) / (LEVELS - 1)                        # a place that needs its points most keeps four times as many
    ratio = np.minimum(dense * triangles / (2 * (many * dense).sum()), 1)
    mark = mesh.attributes.new('level', 'INT', 'POINT')
    mark.data.foreach_set('value', level.astype('i4'))
    bpy.context.view_layer.objects.active = thing
    thing.select_set(True)
    for n in range(LEVELS):
        if many[n] < 50: continue
        now = np.empty(len(mesh.vertices), 'i4')
        mesh.attributes['level'].data.foreach_get('value', now)
        chosen = now == n
        for kind, flags in ((mesh.polygons, np.zeros(len(mesh.polygons), bool)), (mesh.edges, np.zeros(len(mesh.edges), bool)), (mesh.vertices, chosen)): kind.foreach_set('select', flags)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='VERT')
        bpy.ops.mesh.decimate(ratio=float(ratio[n]))
        bpy.ops.object.mode_set(mode='OBJECT')
    form = bmesh.new()
    form.from_mesh(mesh)
    bmesh.ops.triangulate(form, faces=form.faces[:])
    side = max(form.edges, key=lambda e: e.calc_length())
    longest, ends = side.calc_length(), [tuple(round(c, 2) for c in v.co) for v in side.verts]
    form.to_mesh(mesh)
    form.free()
    print('thinned to', len(mesh.polygons), 'triangles, longest side', round(longest, 3), 'm')
    if longest > LONGEST: raise SystemExit(f'A limb has collapsed between {ends[0]} and {ends[1]}')


def flatten(thing, shape, cuts, larger):
    """Cuts the skin and lays it flat. ``cuts``: {limb: metres along it where it is cut round; such a limb is also cut along its top}. ``larger``: {limb: how much finer it is drawn}."""
    mesh = thing.data
    places = np.empty(len(mesh.vertices) * 3, 'f4')
    mesh.vertices.foreach_get('co', places)
    faces = np.empty(len(mesh.polygons) * 3, 'i4')
    mesh.polygons.foreach_get('vertices', faces)
    faces = faces.reshape(-1, 3)
    middle = places.reshape(-1, 3)[faces].mean(1)
    _, where = shape.smooth(middle)
    owner = where.share.argmax(0)
    pick = np.arange(len(owner))
    along, round_ = where.s[owner, pick], where.angle[owner, pick]
    piece, halved = np.zeros(len(owner), int), np.isin(owner, [shape.index[name] for name in cuts])
    for name, places_ in cuts.items():
        n = shape.index[name]
        piece[owner == n] = np.searchsorted(places_, along[owner == n])
    side = round_ > 0
    form = bmesh.new()
    form.from_mesh(mesh)
    form.faces.ensure_lookup_table()
    for edge in form.edges:
        if len(edge.link_faces) != 2: edge.seam = True; continue
        a, b = (f.index for f in edge.link_faces)
        edge.seam = bool(owner[a] != owner[b] or piece[a] != piece[b] or (side[a] != side[b] and (abs(round_[a]) > 1.6 or halved[a])))
    form.to_mesh(mesh)
    form.free()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    # The other ways squeeze a piece with holes in it until a flank has only a few points of the picture left.
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', iterations=30, margin=.002)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    flat = np.empty(len(faces) * 6, 'f4')
    mesh.uv_layers.active.data.foreach_get('uv', flat)
    flat = flat.reshape(-1, 3, 2) * np.array([larger.get(shape.limbs[n].name, 1.) for n in owner], 'f4')[:, None, None]
    mesh.uv_layers.active.data.foreach_set('uv', flat.ravel())
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=.004, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    flat = np.empty(len(faces) * 6, 'f4')
    mesh.uv_layers.active.data.foreach_get('uv', flat)
    flat = flat.reshape(-1, 3, 2)
    squeezed(places.reshape(-1, 3)[faces], flat)
    return faces, flat


def squeezed(corner, flat):
    """Says how much of the skin has less than a third of the picture that it should have."""
    skin = np.linalg.norm(np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]), axis=1)
    a, b = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    share = area / np.maximum(skin, 1e-12)
    print(f'laid flat: {skin[share < np.median(share) / 3].sum() / skin.sum():.1%} of the skin is squeezed, {area.sum() / 2:.0%} of the picture is used')


def cast(shape, low, high, size, triangles, wanted, cuts, larger):
    """Points, places on the picture and triangles. A point on a cut is there twice, once for each side of it."""
    whole, low = cubes(shape, low, high, size)
    thing = peel(whole, low, size)
    only_largest(thing)
    print('peeled', len(thing.data.vertices), 'points')
    thin(thing, triangles, wanted)
    faces, flat = flatten(thing, shape, cuts, larger)
    points = np.empty(len(thing.data.vertices) * 3, 'f4')
    thing.data.vertices.foreach_get('co', points)
    corner = np.c_[faces.reshape(-1, 1), np.round(flat.reshape(-1, 2) * 16384).astype(int)]
    alone, back = np.unique(corner, axis=0, return_inverse=True)
    uv = np.c_[alone[:, 1] / 16384, 1 - alone[:, 2] / 16384].astype('f4')
    bpy.data.objects.remove(thing)
    points, faces = points.reshape(-1, 3)[alone[:, 0]], back.reshape(-1, 3).astype('i4')
    a, b, c = (points[faces[:, k]].astype(float) for k in range(3))
    if (a * np.cross(b, c)).sum() < 0: raise SystemExit('The skin is inside out')
    return points, uv, faces
