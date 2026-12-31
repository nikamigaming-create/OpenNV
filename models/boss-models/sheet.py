import bpy, sys, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; out, names = a[0], a[1:]; D = 'D:/code/OpenNV/local/boss-models/out/'; P = []
for n in names: i = bpy.data.images.load(D + n + '.jpg'); w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); P.append(p.reshape(h, w, 4))
h = max(p.shape[0] for p in P); s = np.hstack([np.pad(p, ((h - p.shape[0], 0), (0, 0), (0, 0))) for p in P]); o = bpy.data.images.new('s', s.shape[1], h); o.pixels.foreach_set(s.astype(np.float32).ravel()); o.filepath_raw = D + out + '.jpg'; o.file_format = 'JPEG'; o.save()
