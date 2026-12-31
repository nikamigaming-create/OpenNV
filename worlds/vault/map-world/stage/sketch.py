"""sketch.py <rehearsal> <picture> [seconds between]: a rough contact sheet of a rehearsal, through its own camera. For judging where things are, not how they look."""
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
raw = (HERE / 'Ground.bin').read_bytes(); west, south, square = struct.unpack('<3f', raw[4:16]); wide, tall = struct.unpack('<2i', raw[16:24]); n = wide * tall
high, hard = np.frombuffer(raw, 'f4', n, 24).reshape(tall, wide), np.frombuffer(raw, 'u1', n, 24 + 4 * n).reshape(tall, wide)
W, H = 480, 270; y, x = np.mgrid[0:tall, 0:wide]; land = np.c_[(x.ravel() + .5) * square + west, (y.ravel() + .5) * square + south, high.ravel()]; kinds = hard.ravel()
frames, now = [], None
for line in Path(sys.argv[1]).read_text().splitlines():
    q = line.split()
    if q[0] == 't': now = (list(map(float, q[1:])), [], []); frames.append(now)
    elif q[0] != 'o': now[1 if q[0] == 'p' else 2].append(list(map(float, q[1:])))
def drawn(frame):
    t, *view = frame[0]; at, to, fov = np.array(view[:3]), np.array(view[3:6]), view[6]; ahead = to - at; ahead /= np.linalg.norm(ahead); right = np.cross(ahead, (0, 0, 1)); right /= np.linalg.norm(right); up = np.cross(right, ahead); f = W / 2 / np.tan(np.radians(fov) / 2) / (W / H / (4 / 3))
    def seen(p): q = np.atleast_2d(p)[:, :3] - at; d = q @ ahead; ok = d > 1; d = np.maximum(d, 1); return np.c_[W / 2 + f * (q @ right) / d, H / 2 - f * (q @ up) / d, d], ok
    im = Image.new('RGB', (W, H), (18, 26, 40)); draw = ImageDraw.Draw(im); s, ok = seen(land); use = np.where(ok & (np.abs(s[:, 0] - W / 2) < W * .6) & (np.abs(s[:, 1] - H / 2) < H * .7) & (kinds < 3))[0]
    for k in use[np.argsort(-s[use, 2])]: r = max(1, f / s[k, 2] * .6); c = [(120, 112, 80), (60, 100, 55), (150, 60, 50)][kinds[k]]; g = .8 + .2 * ((k + k // wide) % 2); draw.rectangle((s[k, 0] - r, s[k, 1] - r * .5, s[k, 0] + r, s[k, 1] + r * .5), fill=tuple(int(v * g) for v in c))
    things = [(seen(p[2:5])[0][0], 'p', p) for p in frame[1] if seen(p[2:5])[1][0] and p[1]] + [(seen(p[1:4])[0][0], 'c', p) for p in frame[2] if seen(p[1:4])[1][0]]
    for q, what, p in sorted(things, key=lambda z: -z[0][2]):
        k = f / q[2]
        if what == 'c': r = p[4] * k / 2; draw.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=[(255, 140, 30), (190, 180, 170), (130, 110, 80), (255, 250, 190), (255, 230, 120)][int(p[0])])
        else: c = (90, 150, 230) if p[0] == 1 else (225, 70, 60); h = 4.4 * k; lying = p[1] in (7, 9); draw.line((q[0], q[1], q[0] + (h if lying else 0), q[1] - (0 if lying else h)), fill=c, width=max(1, int(h * .28)))
    draw.text((4, 4), f'{t:.1f}  {sum(p[0] == 1 and p[1] in (1, 2, 3, 4, 5, 6, 10) for p in frame[1])} : {sum(p[0] == 2 and p[1] in (1, 2, 3, 4, 5, 6, 10) for p in frame[1])}', fill=(255, 255, 255)); return im
every = float(sys.argv[3]) if len(sys.argv) > 3 else 2.; chosen, then = [], 0.
for fr in frames:
    if fr[0][0] >= then: chosen.append(fr); then = fr[0][0] + every
sheet = Image.new('RGB', (W * 4, H * ((len(chosen) + 3) // 4)))
for k, fr in enumerate(chosen): sheet.paste(drawn(fr), (k % 4 * W, k // 4 * H))
sheet.save(sys.argv[2], quality=85); print(len(chosen), 'pictures')
