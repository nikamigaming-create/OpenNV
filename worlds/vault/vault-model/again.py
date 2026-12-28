"""Draws the map's pieces anew without baking the table again."""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, numpy as np; bpy.ops.wm.read_factory_settings(use_empty=True); import map_
d = dict(np.load(HERE + '/out/map.npz')); d = {k: v for k, v in d.items() if not k.startswith(('town ', 'label ', 'road ', 'top ', 'land', 'sea'))}; d.update(map_.pieces()); np.savez_compressed(HERE + '/out/map.npz', **d); print('label', len(d['label text|t']), len(d['label plate|t']))
