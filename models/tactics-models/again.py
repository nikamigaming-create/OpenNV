"""Writes the .glb of a finished machine once more from its .blend. again.py -- name"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metal import *
import metal
name = sys.argv[-1]; bpy.ops.wm.open_mainfile(filepath=f'{metal.ROOT}/art/tactics/robots/{name}.blend'); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); deliver(arm, [o for o in bpy.data.objects if o is not arm], name)
