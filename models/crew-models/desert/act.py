"""Tries body language on the owned man before it goes into a film. Turns are those of ClassicBearing: degrees, game axes."""
import sys, math, os; sys.path.insert(0, 'D:/code/OpenNV/local/people-models'); import stage, bpy, numpy as np
from mathutils import Matrix, Euler
sys.path.insert(0, 'D:/code/OpenNV/local/crew-models/desert')
stage.REF = 'D:/code/OpenNV/local/crew-models/desert/ref'; LOOK = 'D:/code/OpenNV/local/crew-models/desert/look/'
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])                  # game axes into Blender's
def turn(v):
    x, y, z = np.radians(v); R = np.array(Matrix.Rotation(y, 3, 'Y') @ Matrix.Rotation(x, 3, 'X') @ Matrix.Rotation(z, 3, 'Z')); return C @ R @ C.T
class Actor(stage.Person):
    bearing = {}
    def world(s, pose, turns=None):
        before = super().world(pose)
        if not s.bearing or pose is None: return before
        turned, after = {}, {}
        for name, parent, _ in s.bones:
            own = np.eye(4)
            if name in s.bearing: R = turn(s.bearing[name]); j = before[name][:3, 3]; own[:3, :3] = R; own[:3, 3] = j - R @ j
            turned[name] = turned.get(parent, np.eye(4)) @ own; after[name] = turned[name] @ before[name]
        return after
def prop(name, at, turn_=0, only=None):
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath='D:/code/OpenNV/runtime/assets/classic/props/' + name + '.glb')
    for o in set(bpy.data.objects) - old:
        if only and o.name.split('.')[0] not in only: bpy.data.objects.remove(o); continue
        o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn_), 4, 'Z') @ o.matrix_world
