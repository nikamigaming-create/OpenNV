"""The crew's shared film tools, with the pictures and scratch of the desert films kept in their own folder."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'film-models'))
import kit
kit.PICTURES, kit.WORK = os.path.join(HERE, 'pictures'), os.path.join(HERE, 'work')
from kit import *
from surfaces import *
from tiles import *
import tiles
tiles.WORK = kit.WORK
PICTURES, WORK, HERE = kit.PICTURES, kit.WORK, os.path.dirname(kit.WORK)


def solid(name, v, f, uv, mat, smooth=True):
    """An object with its own charts: uv holds one place per point."""
    me = bpy.data.meshes.new(name); f = np.asarray(f); me.from_pydata(np.asarray(v, float).tolist(), [], f.tolist())
    loops = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', loops)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32)[loops].ravel())
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons)); me.materials.append(mat); me.validate()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o
