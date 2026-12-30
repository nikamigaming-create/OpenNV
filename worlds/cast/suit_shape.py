"""Cuts and drapes a vault suit on the measures of the game's man, in Blender.

    blender -b -P worlds/cast/suit_shape.py -- <body.npz> <suit.npz> <belly in metres>

A close sheet is laid over the body, given a little too much cloth, and left to fall for a second: the folds are real ones.
Then the picture places are cut along its seams.
"""
import sys

import bmesh
import bpy
import numpy as np

CUFF = .004                                     # room for the hand
GRAIN = .0105                                   # metres between two threads that bend
EASE = .010                                     # room between skin and cloth
WRIST, HEM = .640, .20                           # where the sheet ends
NECK, HIGHEST = .092, 1.575                      # how wide the round hole for the neck is, and where the cloth ends behind it; suit.py lays the collar on its rim
BELT = 1.035                                    # metres from the floor
APART = .027                                    # each leg stays this far from the middle, or two legs become one skirt
SECONDS = 26                                    # frames of falling


def mesh_of(name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def applied(thing, kind, **settings):
    changed = thing.modifiers.new(kind, kind)
    for name, value in settings.items():
        setattr(changed, name, value)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.modifier_apply(modifier=changed.name)


def points_of(thing):
    out = np.empty(len(thing.data.vertices) * 3)
    thing.data.vertices.foreach_get('co', out)
    return out.reshape(-1, 3)


def set_points(thing, points):
    thing.data.vertices.foreach_set('co', points.ravel())
    thing.data.update()


def paunch(points, belly):
    """A man who has sat behind a desk for forty years."""
    x, y, z = points.T
    out = points.copy()
    front = np.clip((y + .02) / .12, 0, 1) * (np.abs(x) < .3)
    out[:, 1] += belly * np.exp(-((z - 1.10) / .13) ** 2) * front * np.exp(-(x / .17) ** 2)
    out[:, 0] += .35 * belly * np.sign(x) * np.exp(-((z - 1.08) / .14) ** 2) * np.clip(np.abs(x) / .12, 0, 1) * (np.abs(x) < .3)
    return out


def tailored(points):
    """What a tailor does that a skin does not: a flat front below the belt and room in the legs."""
    x, y, z = points.T
    out = points.copy()
    front = np.clip(1 - np.abs(z - .87) / .16, 0, 1) ** .5 * (np.abs(x) < .12) * (y > 0)
    out[:, 1] -= front * np.maximum(y - .116, 0)
    leg = np.clip((.92 - z) / .2, 0, 1) * np.clip((z - .22) / .12, 0, 1) * (np.abs(x) < .3)
    middle = np.c_[np.sign(x) * (.095 + .02 * (z < .5)), np.full(len(x), .01)]
    out[:, :2] += (out[:, :2] - middle) * (.16 * leg)[:, None]
    apart = APART * np.clip((.86 - z) / .06, 0, 1) * (np.abs(x) < .3)
    out[:, 0] = np.where(np.abs(out[:, 0]) < apart, np.sign(x) * apart, out[:, 0])
    return out


def sheet(points, faces):
    """A closed, even skin over the whole body, a little outside it."""
    thing = mesh_of('suit', tailored(points), faces)
    applied(thing, 'REMESH', mode='VOXEL', voxel_size=.012)
    applied(thing, 'DISPLACE', strength=EASE, mid_level=0)
    applied(thing, 'SMOOTH', factor=.6, iterations=12)
    applied(thing, 'REMESH', mode='VOXEL', voxel_size=GRAIN)
    applied(thing, 'SMOOTH', factor=.5, iterations=6)
    return thing


def opened(thing):
    """Cut off at the wrists, the neck and in the boots."""
    work = bmesh.new()
    work.from_mesh(thing.data)
    for at, way, there in (((WRIST, 0, 1.2), (.88, 0, -.47), lambda v: v.x > .5), ((-WRIST, 0, 1.2), (-.88, 0, -.47), lambda v: v.x < -.5),
                           ((0, 0, HEM), (0, 0, -1), lambda v: v.z < .4)):
        points = [v for v in work.verts if there(v.co)]
        around = {e for v in points for e in v.link_edges} | {f for v in points for f in v.link_faces}
        bmesh.ops.bisect_plane(work, geom=[*points, *around], plane_co=at, plane_no=way, clear_outer=True)
    hole = [v for v in work.verts if v.co.z > HIGHEST or v.co.z > 1.4 and v.co.xy.length < NECK]
    bmesh.ops.delete(work, geom=hole, context='VERTS')
    work.to_mesh(thing.data)
    work.free()


def held(points):
    """How firmly each point is held: at belt, neck, cuffs, shoulders and in the boots."""
    x, y, z = points.T
    side = np.abs(x)
    near = lambda far: np.clip(1 - far, 0, 1)
    return np.max([near((np.abs(z - BELT) - .012) / .02), near((np.hypot(x, y) - NECK - .01) / .03) * (z > 1.4), near((WRIST - .035 - side) / .03),
                   near((z - .24) / .05), .35 * near(np.abs(z - 1.50) / .05) * (side < .24)], 0)


def draped(thing, body):
    """Lets the cloth fall over the body."""
    points = points_of(thing)
    group = thing.vertex_groups.new(name='held')
    for number, share in enumerate(held(points)):
        if share > 0:
            group.add([number], float(share), 'REPLACE')
    bpy.context.view_layer.objects.active = body
    body.modifiers.new('hard', 'COLLISION')
    body.collision.thickness_outer = .004
    cloth = thing.modifiers.new('cloth', 'CLOTH')
    said = cloth.settings
    said.quality, said.mass, said.air_damping = 6, .35, 2
    said.tension_stiffness = said.compression_stiffness = 18
    said.shear_stiffness, said.bending_stiffness = 6, .25
    said.vertex_group_mass, said.pin_stiffness = 'held', 1
    said.shrink_min = -.055                      # more cloth than body
    cloth.collision_settings.distance_min = .004
    cloth.point_cache.frame_end = SECONDS
    scene = bpy.context.scene
    for frame in range(1, SECONDS + 1):
        scene.frame_set(frame)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.modifier_apply(modifier='cloth')
    applied(thing, 'SMOOTH', factor=.35, iterations=1)


def eased(thing):
    """Cuffs wide enough for the wrists of the game's hands, which are thicker than his arms."""
    out = np.empty(len(thing.data.vertices) * 3)
    thing.data.vertices.foreach_get('normal', out)
    points = points_of(thing)
    near = np.clip(1 - (WRIST - .02 - np.abs(points[:, 0])) / .05, 0, 1)
    set_points(thing, points + out.reshape(-1, 3) * (CUFF * near)[:, None])


def cut(thing):
    """The picture places of the cloth."""
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004)
    bpy.ops.object.mode_set(mode='OBJECT')


def boots(points, faces):
    """Leather over both feet, with a thick sole."""
    low = points[:, 2] < .40
    kept = np.flatnonzero(low)
    number = np.full(len(points), -1)
    number[kept] = np.arange(len(kept))
    thing = mesh_of('boots', points[kept], number[faces[low[faces].all(1)]])
    applied(thing, 'SOLIDIFY', thickness=.02, offset=1)
    applied(thing, 'REMESH', mode='VOXEL', voxel_size=.009)
    applied(thing, 'SMOOTH', factor=.6, iterations=14)
    work = bmesh.new()
    work.from_mesh(thing.data)
    bmesh.ops.bisect_plane(work, geom=[*work.verts, *work.edges, *work.faces], plane_co=(0, 0, .31), plane_no=(0, 0, 1), clear_outer=True)
    work.to_mesh(thing.data)
    work.free()
    at = points_of(thing)
    x, y, z = at.T
    middle = np.c_[np.sign(x) * .105, np.full(len(x), .04)]
    sole = np.clip((.034 - z) / .008, 0, 1)
    at[:, :2] += (at[:, :2] - middle) * (.07 * sole)[:, None]
    at[:, 2] = np.maximum(z, .001)
    set_points(thing, at)
    return thing


def corners(mesh):
    mesh.calc_loop_triangles()
    uv = np.array([c.uv for c in mesh.uv_layers[0].data])
    own = np.array([c.vertex_index for c in mesh.loops])
    triangles = np.array([t.loops for t in mesh.loop_triangles])
    _, first, back = np.unique(np.c_[own, np.round(uv, 5)], axis=0, return_index=True, return_inverse=True)
    return own[first], uv[first], back.ravel()[triangles]


def main(source, target, belly):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    store = np.load(source)
    points, faces = paunch(store['points'], float(belly)), store['faces']
    body = mesh_of('body', points, faces)
    applied(body, 'REMESH', mode='VOXEL', voxel_size=.012)
    suit = sheet(points, faces)
    opened(suit)
    still = points_of(suit)
    draped(suit, body)
    eased(suit)
    print('fell', np.linalg.norm(points_of(suit) - still, axis=1).mean(), len(suit.data.vertices), len(suit.data.polygons), flush=True)
    out = {}
    for name, thing in (('suit', suit), ('boots', boots(points, faces))):
        cut(thing)
        own, uv, triangles = corners(thing.data)
        out.update({f'{name}/points': points_of(thing)[own], f'{name}/uv': uv, f'{name}/faces': triangles, f'{name}/own': own})
    np.savez_compressed(target, **out)


main(*sys.argv[sys.argv.index('--') + 1:])
