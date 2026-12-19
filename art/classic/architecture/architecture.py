"""Original architectural mesh tools. Dimensions in meters, Y up, +Z forward."""

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

root = Path(__file__).resolve().parents[3]
output = root / "runtime/assets/classic/architecture"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.use_file_compression = True


def finish(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_name(name+".blend")), compress=True)


def material(name, color, metallic=0., roughness=.87):
    def linear(x):
        s = int(x, 16) / 255.
        return s/12.92 if s < .04045 else ((s+.055)/1.055)**2.4
    col = tuple(linear(color[i:i+2]) for i in (0,2,4)) + (1.,)
    surface = bpy.data.materials.new(name)
    surface.diffuse_color = col
    surface.use_nodes = True
    p = surface.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    return surface


class Assembly:
    def __init__(self):
        self.palette = []
        self.geometry = bmesh.new()

    def parts(self, color, points, faces, origin, rotation, bevel, smooth=False):
        if color not in self.palette:
            self.palette.append(color)
        idx = self.palette.index(color)
        transform = Euler(rotation, "XYZ").to_matrix()
        mesh = bmesh.new()
        vs = []
        for pt in points:
            x, y, z = transform @ Vector(pt) + Vector(origin)
            vs.append(mesh.verts.new((x,-z,y)))
        for face in faces:
            mesh.faces.new([vs[i] for i in face])
        bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
        if bevel:
            bmesh.ops.bevel(mesh, geom=[e for e in mesh.edges if e.calc_face_angle(0) > .33], offset=bevel, segments=2,
                            affect="EDGES", clamp_overlap=True)
        if not all(e.is_manifold for e in mesh.edges):
            raise ValueError("Open architectural surface")
        copied = {v:self.geometry.verts.new(v.co) for v in mesh.verts}
        for face in mesh.faces:
            out = self.geometry.faces.new([copied[v] for v in face.verts])
            out.material_index = idx
            out.smooth = smooth
        mesh.free()

    def prism(self, color, center, contour, depth, bevel=0., rotation=(0,0,0)):
        pts = [(x,y,z) for z in (-depth*.5,depth*.5) for x,y in contour]
        n = len(contour)
        faces = [list(reversed(range(n))), list(range(n,2*n))]
        faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
        self.parts(color, pts, faces, center, rotation, bevel)

    def box(self, color, center, size, bevel=0., rotation=(0,0,0)):
        x,y,z = (s*.5 for s in size)
        self.prism(color,center,[(-x,-y), (x,-y), (x,y), (-x,y)], 2*z, bevel, rotation)

    def disk(self, color, center, radius, depth, bevel=0., n=48, rotation=(0,0,0)):
        self.prism(color, center,
                   [(radius*math.cos(i*math.tau/n),radius*math.sin(i*math.tau/n)) for i in range(n)],
                   depth, bevel, rotation)

    def lathe(self, color, center, profile, n=64, rotation=(0,0,0)):
        points = [(r*math.cos(i*math.tau/n),r*math.sin(i*math.tau/n),z) for r,z in profile for i in range(n)]
        faces = []
        for layer in range(len(profile)):
            for i in range(n):
                j, a, b = (i+1)%n, n*layer, n*((layer+1)%len(profile))
                faces.append((a+i,a+j,b+j,b+i))
        self.parts(color, points, faces, center, rotation, 0.)

    def export(self, name, offset=(0,0,0)):
        mesh = bpy.data.meshes.new(name)
        self.geometry.to_mesh(mesh)
        self.geometry.free()
        for surface in self.palette:
            mesh.materials.append(surface)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.gltf(filepath=str(output/(name+".glb")), export_format="GLB",
                                  use_selection=True, export_yup=True, export_materials="EXPORT",
                                  export_animations=False)
        # The editable scene shows the assembly together. Each runtime part
        # remains in its own object coordinates and is bound independently.
        obj.location = (offset[0], -offset[2], offset[1])
