"""The finished humanoid in the poses it takes in the game, and near."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
import metal, humanoid as h
P = h.poses(); bpy.ops.wm.open_mainfile(filepath=f'{metal.ROOT}/art/tactics/robots/humanoid_robot.blend'); stage(); made = [o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups]; [setattr(o, 'hide_render', True) for o in made]
for i, p in enumerate(('walk', 'walk2', 'rifle', 'heavy', 'launch', 'punch', 'sneak')): [posed(o, P[p], (-i * 1.15, 0, 0)) for o in made]
look(f'{OUT}/man_poses.png', (-3.45, 0, .85), 160, 11, 1.7, (2200, 760), 48, 10)
