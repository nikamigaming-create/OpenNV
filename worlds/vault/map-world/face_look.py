"""Draws faces outside the game: python face_look.py <out.jpg> [race woman bold]  -- the twelve drawn ones, or without a race those of folk.py."""
import io, sys
import cv2, numpy as np
from PIL import Image
from build import nif
import faces, shapes
from faces import Face

def parts(raw):
    """Points, picture places and triangles of each shape in a model."""
    out = []
    def walk(node):                                                       # all of them are drawn around the head bone, wherever their own file hangs them
        art = next((bytes(p.texture_set.textures[0]).decode('latin1').lower() for p in getattr(node, 'properties', []) if getattr(p, 'texture_set', None)), '')
        if type(node).__name__ in ('NiTriShape', 'NiTriStrips') and node.data and len(node.data.vertices):
            uv = node.data.uv_sets[0] if len(node.data.uv_sets) else []; out.append((np.array([(p.x, p.y, p.z) for p in node.data.vertices]), np.array([(q.u, q.v) for q in uv]), np.array(node.data.get_triangles()), art, bytes(node.name)))
        for child in getattr(node, 'children', []):
            if child and hasattr(child, 'rotation'): walk(child)
    walk(nif.check(raw)[0].roots[0]); return out

z = lambda b: b.rstrip(b'\0').decode('latin1').lower()
def pieces(face):
    """Head, mouth, eyes, hair and beard: each model with its picture and colour."""
    rows, place = [], None; race = faces.book()['RACE', faces.OLD[face.race] if face.old else face.race]; got, index, women, body = [], 0, False, False
    for tag, data in race:
        if tag == 'NAM0': body = True
        if tag == 'NAM1': body = False
        if tag == 'FNAM': women = True
        if tag == 'MNAM': women = False
        if tag == 'INDX': index = data[0]
        if body and women == bool(face.woman) and tag in ('MODL', 'ICON') and index in (0, 2, 6, 7): got.append((index, tag, z(data)))
    model = {i: p for i, t, p in got if t == 'MODL'}; art = {i: p for i, t, p in got if t == 'ICON'}
    eyes = dict(faces.book()['EYES', face.eyes]); art[6] = art[7] = z(eyes['ICON'])
    for i in (0, 2, 6, 7): rows.append((model[i], art[i], None))
    for kind, number in (('HAIR', face.hair), ('HDPT', face.beard)):
        if number: said = dict(faces.book()[kind, number]); rows.append((z(said['MODL']), z(said['ICON']) if 'ICON' in said else None, face.colour))
    return rows

def look(face, size=420, turn=25):
    rows = pieces(face); want = {'meshes\\' + m for m, *_ in rows} | {'meshes\\' + m[:-3] + 'egm' for m, *_ in rows} | {'meshes\\' + m[:-4] + 'nohat.egm' for m, *_ in rows} | {'textures\\' + a for _, a, _ in rows if a}; raw = shapes.taken(want)
    raw |= shapes.taken({art if art.startswith('textures') else 'textures\\' + art for m, a, _ in rows if not a for *_, art, _ in parts(raw['meshes\\' + m])})
    deep, out = np.full((size, size), -1e9), np.full((size, size, 3), 70., np.float32); s = faces.whole(face)[:80]; a = np.radians(turn); r = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    for n, (m, art, tint) in enumerate(rows):
        for places, uv, tri, own, name in parts(raw['meshes\\' + m]):
            if tint and b'hat' in name.lower() and b'nohat' not in name.lower(): continue
            e = raw.get('meshes\\' + m[:-3] + 'egm') or raw.get('meshes\\' + m[:-4] + 'nohat.egm')
            if e: w = faces.ways(e, 'egm'); places = places + np.einsum('k,kpx->px', s, w[:, :len(places)]) if w.shape[1] >= len(places) else places
            if n == 0: middle = (places.max(0) + places.min(0)) / 2
            v = (places - middle) @ r.T; key = 'textures\\' + (art or own.removeprefix('textures\\')); im = np.asarray(Image.open(io.BytesIO(raw[key])).convert('RGBA')).astype(np.float32) if key in raw else np.full((4, 4, 4), 128., np.float32)
            if n == 0: im = im.copy(); im[..., :3] = np.clip(im[..., :3] + cv2.resize(faces.skin(face).astype(np.float32), im.shape[1::-1]), 0, 255)
            if tint: im = im.copy(); im[..., :3] = np.clip(im[..., :3] / 128 * np.array(tint), 0, 255)
            scale = size / 22; px = np.c_[v[:, 0] * scale + size / 2, size * .52 - v[:, 2] * scale]
            for t in tri:
                p, q = px[t], v[t]; c = np.cross(q[1] - q[0], q[2] - q[0]); l = np.linalg.norm(c); area = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
                if not l or abs(area) < 1e-6 or (not tint and c[1] <= 0): continue
                x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int) + 1, size)
                if x1 <= x0 or y1 <= y0: continue
                gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); b1 = ((gx - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (gy - p[0, 1])) / area; b2 = ((p[1, 0] - p[0, 0]) * (gy - p[0, 1]) - (gx - p[0, 0]) * (p[1, 1] - p[0, 1])) / area; b0 = 1 - b1 - b2
                inside = (b0 >= -1e-3) & (b1 >= -1e-3) & (b2 >= -1e-3); d = b0 * q[0, 1] + b1 * q[1, 1] + b2 * q[2, 1]; u = b0[..., None] * uv[t[0]] + b1[..., None] * uv[t[1]] + b2[..., None] * uv[t[2]]
                c4 = im[(u[..., 1] % 1 * im.shape[0]).astype(int) % im.shape[0], (u[..., 0] % 1 * im.shape[1]).astype(int) % im.shape[1]]; inside &= (d > deep[y0:y1, x0:x1]) & ((c4[..., 3] > 110) | (not tint))
                light = .45 + .6 * abs(c @ np.array((-.45, .75, .48))) / l; deep[y0:y1, x0:x1][inside] = d[inside]; out[y0:y1, x0:x1][inside] = c4[inside, :3] * light
    return np.clip(out, 0, 255).astype(np.uint8)[..., ::-1]

if __name__ == '__main__':
    if len(sys.argv) > 2:
        race, woman, bold = int(sys.argv[2], 16), int(sys.argv[3]), float(sys.argv[4]); rows = [(str(k), Face(race, int(sys.argv[5]), woman, k, bold, 0x32D37 if woman else 0x2BFDB, (60, 45, 35), 0, 0x4254)) for k in range(12)]
    else: import folk; rows = [(p.name, p.face) for p in folk.FOLK]
    sheet = []
    for name, face in rows: a = np.hstack([look(face, turn=0), look(face, turn=35)]); cv2.putText(a, name, (8, 26), 0, .8, (80, 220, 255), 2); sheet.append(a)
    wide = 3; sheet += [sheet[0] * 0] * (-len(sheet) % wide); cv2.imwrite(sys.argv[1], np.vstack([np.hstack(sheet[k:k + wide]) for k in range(0, len(sheet), wide)]))
