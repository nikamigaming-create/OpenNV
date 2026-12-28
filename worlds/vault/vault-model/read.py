"""read.py names...: takes finished models and their compressed textures apart again for back.py."""
import sys, io, numpy as np, os
from build import *
from PIL import Image
OUT = HERE / 'mod'; shown, pics = {}, set(); os.makedirs(HERE / 'out/shown', exist_ok=True)
for name in sys.argv[1:]:
    root = nif.check((OUT / 'meshes' / FOLDER / f'{name}.nif').read_bytes())[0].roots[0]; count = 0
    def walk(node, at):
        global count
        at = at + np.array((node.translation.x, node.translation.y, node.translation.z))
        if type(node).__name__ != 'NiTriShape': [walk(q, at) for q in node.children if q]; return
        d = node.data; tex, rel, own = '', '', ''
        for p in list(node.bs_properties) + list(node.properties):
            if type(p).__name__ == 'BSShaderNoLightingProperty': tex = p.file_name.decode()
            if type(p).__name__ == 'BSShaderPPLightingProperty': tex, rel, own = [x.decode() for x in list(p.texture_set.textures)[:3]]
        e = [(p.emissive_color.r, p.emissive_color.g, p.emissive_color.b) for p in node.properties if type(p).__name__ == 'NiMaterialProperty']; s = lambda x: x.split(chr(92))[-1][:-4]; pics.update(q for q in (s(tex), s(rel), s(own)) if q); k = f'{name} {count}'; count += 1
        for q, x in dict(v=np.array([(q.x, q.y, q.z) for q in d.vertices]), m=np.array([(q.x, q.y, q.z) for q in d.normals]), u=np.array([(q.u, q.v) for q in d.uv_sets[0]]), c=np.array([(q.r, q.g, q.b, q.a) for q in d.vertex_colors]), t=np.array([(q.v_1, q.v_2, q.v_3) for q in d.triangles]), at=at, x=s(tex), n=s(rel), o=s(own), e=np.array(e[0] if e else (1., 1, 1))).items(): shown[f'{k}|{q}'] = x
    walk(root, np.zeros(3))
for p in pics: Image.open(OUT / 'textures' / FOLDER / f'{p}.dds').convert('RGBA' if p.endswith('_n') else 'RGB').save(HERE / f'out/shown/{p}.png', compress_level=1)
np.savez(HERE / 'out/shown.npz', **shown); print(sorted(pics), len(shown) // 11, 'shapes')
