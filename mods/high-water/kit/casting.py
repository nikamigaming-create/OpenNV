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


SQUEEZED, ROUNDS = .04, 4                 # a piece with a larger share of its skin squeezed is cut finer, and how often that is tried
PATCH, CRUMB = .36, .004                  # metres: how long the pieces are when cut finer once. Square metres (twice): what is not worth it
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
    # A limb is cut open along its underside, and one that is cut round also along its top.
    half, below = np.where(round_ > 0, 1, 0), np.abs(round_) > 1.6
    corner = places.reshape(-1, 3)[faces]
    skin = crowding(corner, np.zeros((len(faces), 3, 2)))[1]
    fine, chosen = np.zeros(len(owner), int), np.ones(len(owner), bool)
    for finer in range(ROUNDS):
        # Pieces that are cut finer: 4 strips round the limb, then 8, and shorter from one time to the next.
        strip = np.where(fine > 0, np.floor((round_ / np.pi + 1) * 2 * np.maximum(fine, 1) + .5).astype(int) % np.maximum(4 * fine, 1), 0)
        length = np.where(fine > 0, np.floor(along * fine / PATCH).astype(int), 0)
        seams(mesh, np.stack([owner, piece, fine, strip, length], 1), np.where((fine == 0) & (below | halved), half, -1))
        bpy.context.tool_settings.mesh_select_mode = False, False, True
        for kind, flags in ((mesh.vertices, np.zeros(len(mesh.vertices), bool)), (mesh.edges, np.zeros(len(mesh.edges), bool)), (mesh.polygons, chosen)): kind.foreach_set('select', flags)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=.002)
        bpy.ops.object.mode_set(mode='OBJECT')
        # A piece with holes in it, or a bulging one, is squeezed until parts of it have only a few points of the picture left.
        piece_of = pieces(mesh)
        share, _, area = crowding(corner, laid(mesh))
        usual = np.bincount(piece_of, weights=area) / np.bincount(piece_of, weights=skin)
        much = np.bincount(piece_of, weights=skin * (share < usual[piece_of] / 3)) / np.bincount(piece_of, weights=skin)
        chosen = (much > SQUEEZED)[piece_of] & (np.bincount(piece_of, weights=skin)[piece_of] > CRUMB)
        print(f'{len(much)} pieces, {len(np.unique(piece_of[chosen]))} of them squeezed')
        if not chosen.any() or finer == ROUNDS - 1: break
        fine[chosen] += 1
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    flat = laid(mesh) * np.array([larger.get(shape.limbs[n].name, 1.) for n in owner], 'f4')[:, None, None]
    mesh.uv_layers.active.data.foreach_set('uv', flat.ravel())
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=.0015, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    flat = laid(mesh)
    squeezed(corner, flat, np.array([larger.get(shape.limbs[n].name, 1.) for n in owner]) ** 2)
    return faces, flat


def laid(mesh):
    """Where every corner of every triangle lies on the picture."""
    flat = np.empty(len(mesh.polygons) * 6, 'f4')
    mesh.uv_layers.active.data.foreach_get('uv', flat)
    return flat.reshape(-1, 3, 2)


def seams(mesh, label, half):
    """Cuts the skin wherever the label changes, and between the halves 0 and 1."""
    _, number = np.unique(label, axis=0, return_inverse=True)
    number, form = number.ravel(), bmesh.new()
    form.from_mesh(mesh)
    for edge in form.edges:
        if len(edge.link_faces) != 2: edge.seam = True; continue
        a, b = (f.index for f in edge.link_faces)
        edge.seam = bool(number[a] != number[b] or (half[a] != half[b] and min(half[a], half[b]) >= 0))
    form.to_mesh(mesh)
    form.free()


def pieces(mesh):
    """The number of the piece that each triangle belongs to, when the skin is cut along its seams."""
    form = bmesh.new()
    form.from_mesh(mesh)
    form.faces.ensure_lookup_table()
    piece, many = np.full(len(form.faces), -1), 0
    for start in form.faces:
        if piece[start.index] >= 0: continue
        piece[start.index], edge = many, [start]
        while edge:
            for side in edge.pop().edges:
                if side.seam: continue
                for face in side.link_faces:
                    if piece[face.index] < 0: piece[face.index] = many; edge.append(face)
        many += 1
    form.free()
    return piece


def crowding(corner, flat):
    """How much of the picture each triangle has for its size, and that size."""
    skin = np.linalg.norm(np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]), axis=1)
    a, b = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    return area / np.maximum(skin, 1e-12), skin, area


def squeezed(corner, flat, finer):
    """Says how much of the skin has less than a third of the picture that it should have. ``finer``: how much more each triangle was given."""
    share, skin, area = crowding(corner, flat)
    share = share / finer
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
