"""Puts several pictures on one sheet: sheet.py -- out.jpg columns width a.jpg b.jpg ..."""
import sys
import bpy
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
out, cols, wide = a[0], int(a[1]), int(a[2])
tiles = []
for f in a[3:]:
    i = bpy.data.images.load(f); w, h = i.size; i.scale(wide, max(1, h * wide // w)); q = np.empty(i.size[0] * i.size[1] * 4, np.float32); i.pixels.foreach_get(q); tiles.append(q.reshape(i.size[1], i.size[0], 4))
rows = []
for k in range(0, len(tiles), cols):
    r = tiles[k:k + cols]; h = max(t.shape[0] for t in r); s = np.ones((h, wide * cols, 4), np.float32)
    for j, t in enumerate(r): s[h - t.shape[0]:, j * wide:(j + 1) * wide] = t
    rows.append(s)
s = np.concatenate(rows[::-1]); i = bpy.data.images.new('s', s.shape[1], s.shape[0]); i.pixels.foreach_set(s.ravel()); i.file_format = 'JPEG'; i.save(filepath=out, quality=88)
