"""blender -b --python film_rock.py -- <canyon|cliff> <out.glb> [look.jpg]
Rock that water has worn: the gullies follow the fall of the slope, and fine ones run into coarse ones.
canyon: 640 by 520 metres of mountains round a dry river bed, y up, seen from +z.   cliff: a wall 46 by 26 metres that looks to +z."""
import bpy, sys, os, math
import numpy as np
A = sys.argv[sys.argv.index('--') + 1:]
KIND, OUT = A[0], A[1]
TAU = 2 * math.pi
fr = lambda x: x - np.floor(x)
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def spot(x, y, own):
    x, y = fr(x * .3183099 + .1 + own * .137), fr(y * .3678794 + .1 + own * .071)
    a = 16 * .3183099; s = fr(x * y * (x + y) * 1.)
    return fr(np.sin(x * 127.1 + y * 311.7 + own) * 43758.5453)
def grain(x, y, own=0):
    cx, cy = np.floor(x), np.floor(y); fx, fy = x - cx, y - cy
    ux, uy = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    def way(i, j):
        t = TAU * spot(cx + i, cy + j, own); return np.cos(t) * (fx - i) + np.sin(t) * (fy - j)
    return (way(0, 0) * (1 - ux) + way(1, 0) * ux) * (1 - uy) + (way(0, 1) * (1 - ux) + way(1, 1) * ux) * uy
def layers(x, y, own, turns=6, gain=.5):
    s, a = 0, 1
    for k in range(turns): s = s + a * grain(x, y, own + k); x, y, a = x * 2.03, y * 2.03, a * gain
    return s
def ridged(x, y, own, turns=5):
    s, a, w = 0, .55, 1
    for k in range(turns):
        r = (1 - np.abs(grain(x, y, own + k)) * 2.2) ** 2; s = s + a * r * w; w = np.clip(r * 1.4, 0, 1); x, y, a = x * 2.07, y * 2.07, a * .5
    return s
def gullies(x, y, dx, dy, own):                                    # waves across the fall line, blended from cell to cell
    cx, cy = np.floor(x), np.floor(y); fx, fy = x - cx, y - cy; h, gx, gy, sw = 0, 0, 0, 0
    for i in (-1, 0, 1, 2):
        for j in (-1, 0, 1, 2):
            hx, hy = spot(cx + i, cy + j, own) * .6 - .3, spot(cx + i, cy + j, own + 5.3) * .6 - .3
            vx, vy = fx - i - hx, fy - j - hy; w = np.exp(-2 * (vx * vx + vy * vy)); m = (vx * dx + vy * dy) * TAU
            h, sw = h + np.cos(m) * w, sw + w; gx, gy = gx - np.sin(m) * dx * w, gy - np.sin(m) * dy * w
    return h / sw, gx / sw, gy / sw
def blur(a, n):
    k = np.ones(n) / n; a = np.apply_along_axis(lambda r: np.convolve(np.pad(r, n // 2, 'edge'), k, 'valid')[:len(r)], 1, a); return np.apply_along_axis(lambda r: np.convolve(np.pad(r, n // 2, 'edge'), k, 'valid')[:len(r)], 0, a)
def worn(h, x, y, cell, first, deep, turns, own):
    gy, gx = np.gradient(blur(h, 25), cell); steep = np.hypot(gx, gy); s = smooth(.12, .75, steep)
    dx, dy = gy * 1.9 / np.maximum(.35, steep), -gx * 1.9 / np.maximum(.35, steep); sx = sy = 0; f, a = 1 / first, deep
    for k in range(turns):
        e, ex, ey = gullies(x * f, y * f, dx + sy, dy - sx, own + k); h = h + (e - .35) * a * s; sx, sy = sx + ex * .55, sy + ey * .55; f, a = f * 2.05, a * .42
    return h
if KIND == 'canyon':
    W, D, NX, NY = 640., 520., 1600, 1300; X, Y = np.meshgrid(np.linspace(-W / 2, W / 2, NX), np.linspace(-D / 2, D / 2, NY)); cell = W / (NX - 1)   # Y is Godot's z
    wx, wy = X + 26 * layers(X / 120, Y / 120, 3, 4), Y + 26 * layers(X / 120 + 7, Y / 120, 9, 4)
    foot = -20 + 30 * np.sin(X / 95.) + 14 * np.sin(X / 37. + 1)                       # where the mountain begins
    up = np.maximum(0, foot - wy)
    h = 6 * layers(wx / 60, wy / 60, 21, 5) + up * .86 * (.52 + .78 * ridged(wx / 150 + wy / 420, wy / 260, 31, 3))
    along = (X + 120) * .80 + (Y - 70) * .60; off = -(X + 120) * .60 + (Y - 70) * .80   # a spur comes in from the left and dips to the right
    spur = 58 * smooth(235, 20, along) * np.exp(-(off / 34) ** 2) * (1 + .5 * layers(wx / 45, wy / 45, 44, 4))
    h = np.maximum(h, 0) * 1. + spur + 16 * smooth(120, 260, Y) * ridged(wx / 90, wy / 90, 51, 4) * smooth(60, -200, X)
    h = worn(h, wx, wy, cell, 92, 13, 5, 61) + 1.5 * layers(X / 8, Y / 8, 71, 6, .6) + .8 * ridged(X / 5, Y / 5, 81, 4)
    KEEP = 4; tint = (.50, .43, .22)
else:
    W, D, NX, NY = 46., 26., 1840, 1040; X, Y = np.meshgrid(np.linspace(-W / 2, W / 2, NX), np.linspace(D / 2, -D / 2, NY)); cell = W / (NX - 1)     # Y is height
    wx, wy = X + 1.8 * layers(X / 9, Y / 14, 3, 4), Y + 1.2 * layers(X / 7, Y / 6, 9, 4)
    fold = np.abs(np.sin(wx * .30 + 2.6 * layers(wx / 15, wy / 34, 5, 3)))                                                        # folds that hang like cloth
    h = 2.7 * fold ** .8 + 1.5 * layers(wx / 6, wy / 11, 13, 4)
    sag = wy + 1.4 * np.sin(wx * .33) + 1.8 * layers(wx / 5, wy / 5, 17, 3)
    h = h + .34 * np.abs(np.sin(sag * 2.1)) ** .6 + .16 * np.abs(np.sin(sag * 5.3 + 2 * layers(X / 3, Y / 3, 19, 3))) + .35 * layers(X / 1.2, Y / 1.2, 23, 6, .55)   # bedding, sagged and cracked
    for cx, cy, r, turn in ((6.4, 2.6, 2.1, 1), (-10.5, -1.8, 1.7, -1), (14.5, -5.4, 1.5, 1), (-3.4, 4.7, 1.2, -1)):              # coils that the tribe has cut
        q, t = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx) * turn; h = h - .26 * smooth(.35, .75, np.abs(np.sin((q * 3.4 / r * 1.9 - t / 2)))) * smooth(r, r * .8, q)
    KEEP = 5; tint = (.40, .34, .16)
gy, gx = np.gradient(h, cell)
high = np.clip((h - blur(h, 9)) / (cell * 2.2), -1, 1); broad = np.clip((h - blur(h, 41)) / (cell * 12), -1, 1); steep = np.hypot(gx, gy)
clean, flat, dark = tint; flatness = smooth(.75, .25, steep) if KIND == 'canyon' else 0
shade = (clean * (1 - .12 * flatness)) * (1 + .22 * high + .34 * broad) * (1 + .34 * layers(X / (W / 40), Y / (W / 40), 91, 6)); shade = np.clip(shade, dark * .35, .8)
big = lambda a: a[::1, ::1]
def picture(name, rgb, plain):
    hgt, wid = rgb.shape[:2]; im = bpy.data.images.new(name, wid, hgt, alpha=False); im.colorspace_settings.name = 'Non-Color' if plain else 'sRGB'
    px = np.ones((hgt, wid, 4), np.float32); px[..., :3] = rgb if plain else np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-6) ** (1 / 2.4) - .055); im.pixels.foreach_set(px[::-1].ravel()); im.pack(); return im
bpy.ops.wm.read_factory_settings(use_empty=True)
hc = h[::KEEP, ::KEEP]; xc, yc = X[::KEEP, ::KEEP], Y[::KEEP, ::KEEP]; ny, nx = hc.shape
# The mesh carries the coarse shape, the normal map what is finer than its squares.
from_ = lambda a: np.repeat(np.repeat(a, KEEP, 0), KEEP, 1)[:h.shape[0], :h.shape[1]]
cy, cx = np.gradient(blur(h, KEEP * 2 + 1), cell); nxm, nym = -(gx - cx), (gy - cy); ln = np.sqrt(nxm ** 2 + nym ** 2 + 1)
norm = np.stack([nxm / ln, nym / ln, 1 / ln], -1) * .5 + .5
V = np.stack([xc, -yc, hc], -1) if KIND == 'canyon' else np.stack([xc, -hc, yc], -1)
idx = np.arange(ny * nx).reshape(ny, nx); F = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1).reshape(-1, 4)
me = bpy.data.meshes.new('rock'); me.from_pydata(V.reshape(-1, 3).tolist(), [], F.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
uv = me.uv_layers.new(name='uv'); u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(1, 0, ny)); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', li)
uv.data.foreach_set('uv', np.stack([u.ravel()[li], v.ravel()[li]], -1).astype(np.float32).ravel())
m = bpy.data.materials.new('rock_' + KIND); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']; b.inputs['Roughness'].default_value = 1; b.inputs['Specular IOR Level'].default_value = .1
t = n.new('ShaderNodeTexImage'); t.image = picture(f'rock_{KIND}_colour', np.repeat(shade[..., None], 3, -1), False); l.new(t.outputs[0], b.inputs['Base Color'])
t = n.new('ShaderNodeTexImage'); t.image = picture(f'rock_{KIND}_normal', norm, True); q = n.new('ShaderNodeNormalMap'); l.new(t.outputs[0], q.inputs['Color']); l.new(q.outputs[0], b.inputs['Normal'])
me.materials.append(m); me.update(); o = bpy.data.objects.new('rock', me); bpy.context.collection.objects.link(o)
print('ROCK', V.reshape(-1, 3).min(0).round(1), V.reshape(-1, 3).max(0).round(1), len(F) * 2)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=90, export_yup=True)
if len(A) > 2:
    from mathutils import Vector
    view = dict(canyon=((20, 95, 285), (6, 50, 0), 36, (.82, .60, .22)), cliff=((0, 3, 26), (0, 0, 0), 45, (-.7, .75, .5)))[KIND]; g = lambda p: Vector((p[0], -p[2], p[1]))
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); bpy.context.collection.objects.link(c); c.location = g(view[0]); c.rotation_euler = (g(view[1]) - g(view[0])).to_track_quat('-Z', 'Y').to_euler(); c.data.sensor_fit = 'VERTICAL'; c.data.angle = math.radians(view[2]); c.data.clip_end = 3000
    s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); bpy.context.collection.objects.link(s); s.rotation_euler = g(view[3]).to_track_quat('Z', 'Y').to_euler(); s.data.energy = 5
    sc = bpy.context.scene; sc.camera = c; sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.06, .06, .06, 1); sc.view_settings.view_transform = 'Standard'
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.resolution_x, sc.render.resolution_y = 1000, 562; sc.render.image_settings.file_format = 'JPEG'; sc.render.filepath = A[2]; bpy.ops.render.render(write_still=True)
