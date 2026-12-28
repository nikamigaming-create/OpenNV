"""Bind and round-trip New Vegas' actual PP lighting texture slots."""
from pathlib import Path
import json,time,hashlib,os
from PIL import Image
time.clock=time.perf_counter
from pyffi.formats.nif import NifFormat as N
root=Path(__file__).resolve().parents[2]
base=root/'local/worlds/work/art'
p=base/'Data/meshes/shatteredamerica/freight_lane_sign.nif'
td=base/'Data/textures/shatteredamerica'
Image.new('RGB',(64,64),(82,74,61)).save(td/'freight_metal.dds',pixel_format='DXT1')
def read(path):
    d=N.Data()
    with path.open('rb') as f:d.read(f)
    assert (d.version,d.user_version,d.user_version_2)==(0x14020007,11,34),'Not FNV static NIF variant'
    return d
d=read(p)
matches={}
def expected(g):
    face=g.name==b'Face / Sandy Valley Freight'
    return (br'textures\shatteredamerica\freight_lane.dds' if face else br'textures\shatteredamerica\freight_metal.dds',br'textures\shatteredamerica\freight_lane_n.dds')
for g in d.get_global_iterator():
    if not isinstance(g,N.NiGeometry):continue
    if g.name in matches:raise ValueError('Geometry names must be unique')
    pp=[x for x in g.properties if isinstance(x,N.BSShaderPPLightingProperty)]
    assert len(pp)==1 and pp[0].texture_set and len(pp[0].texture_set.textures)>1
    diffuse,normal=expected(g)
    pp[0].texture_set.textures[0]=diffuse
    pp[0].texture_set.textures[1]=normal
    matches[g.name]=g.data.num_vertices
assert len(matches)==10 and matches[b'Face / Sandy Valley Freight']==4
tmp=p.with_suffix('.tmp')
with tmp.open('wb') as f:d.write(f)
verified=read(tmp)
for g in verified.get_global_iterator():
    if isinstance(g,N.NiGeometry):
        assert g.data.num_vertices==matches[g.name]
        pp=next(x for x in g.properties if isinstance(x,N.BSShaderPPLightingProperty))
        assert tuple(pp.texture_set.textures)[:2]==expected(g)
os.replace(tmp,p)
report={'target':'New Vegas static, 20.2.0.7 user 11/34','textures_bound_and_reparsed':len(matches),'asset_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'collision':'visual-only roadside sign; no native collision admitted','rendered_in_game':False}
(base/'texture_check.json').write_text(json.dumps(report,indent=2))
print(report)
