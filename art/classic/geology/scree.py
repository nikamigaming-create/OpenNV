"""Build original fractured stone meshes. Run with Blender --background --python.
No game files are accessed. World placement and surfaces belong to the runtime.
"""

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

root = Path(__file__).resolve().parents[3]
output = root / "runtime/assets/classic/geology"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0


def fracture(target, rng, center, scale, tilt, cuts, roundness):
    # Split sandstone, with bedding surfaces roughly parallel and a second
    # joint set at a shallow angle. Remaining edges get a small worn bevel.
    rock = bmesh.new()
    vertices = []
    for i in range(cuts):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        p = [math.copysign(abs(x) ** roundness, x) for x in d]
        p[2] = min(p[2], .67 + .15 * p[0] - .06 * p[1])
        p[2] = max(p[2], -.61 + .11 * p[0])
        p[1] = min(p[1], .72 + .25 * p[0] - .13 * p[2])
        p[0] = max(p[0], -.76 - .18 * p[2])
        vertices.append(rock.verts.new(p))
    bmesh.ops.convex_hull(rock, input=vertices, use_existing_faces=False)
    bmesh.ops.delete(rock, geom=[v for v in rock.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(rock, angle_limit=.088, verts=list(rock.verts), edges=list(rock.edges))
    bmesh.ops.recalc_face_normals(rock, faces=list(rock.faces))
    if cuts >= 36:
        bmesh.ops.bevel(rock, geom=list(rock.edges), offset=.027, segments=1,
                        affect="EDGES", clamp_overlap=True)
    trans = Euler(tilt).to_matrix()
    points = [trans @ Vector(tuple(a*b for a,b in zip(v.co, scale))) for v in rock.verts]
    # Set each stone in the sediment, including chips outside the main pile.
    base = min(v.z for v in points)
    verts = {v: target.verts.new((p.x+center[0], p.y+center[1], p.z-base+center[2]))
             for v, p in zip(rock.verts, points)}
    for face in rock.faces:
        target.faces.new([verts[v] for v in face.verts])
    rock.free()


def piece(index, pile):
    rng = random.Random(73821 + index + 1000*pile)
    bm = bmesh.new()
    if pile:
        tall = index in (3, 6, 7, 8)
        size = .64 if tall else .34
        fracture(bm, rng, (0,0,0), (.54, .46, size), (.17, -.22, -index*.9), 74, .72)
        for i in range(36):
            theta = (i * 2.4 + rng.uniform(-.27,.27))
            radius = rng.uniform(.37, .64) if i < 7 else rng.uniform(.56, 1.04)
            r = rng.uniform(.17, .34) if i < 7 else rng.uniform(.027, .137)
            center = (radius * math.cos(theta), radius * .72 * math.sin(theta), 0)
            scale = (r, .77*r, r*rng.uniform(.46,1.24))
            fracture(bm, rng, center, scale, (rng.random()*.35, rng.random()*.28, theta+.85),
                     40 if i < 7 else 17, rng.uniform(.53, .95))
    else:
        fracture(bm, rng, (0,0,0), (1, .88, .87), (.12, -.19, -index*.76), 34, .48 + index*.084)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    if not all(e.is_manifold and e.is_contiguous for e in bm.edges):
        raise RuntimeError("Non-manifold stone")
    name = ("scree_" if pile else "shard_") + str(index)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # Mix a rounded per-vertex normal with the fractured face normals.
    mesh.normals_split_custom_set([
        tuple(face.normal.lerp(mesh.vertices[mesh.loops[k].vertex_index].normal, .56).normalized())
        for face in mesh.polygons for k in face.loop_indices
    ])
    bpy.ops.export_scene.gltf(filepath=str(output/(name+".glb")), export_format="GLB",
                              use_selection=True, export_yup=True, export_materials="NONE",
                              export_animations=False)
    obj.location = ((index-1)%5*2.55, ((index-1)//5 + (0 if pile else 2))*2.5, 0)


for index in range(1, 11):
    piece(index, True)
for index in range(1, 5):
    piece(index, False)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_name("scree.blend")), compress=True)
