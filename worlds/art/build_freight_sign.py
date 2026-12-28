"""Original 3D editable road sign. Export native Fallout New Vegas NIF without installing plug-ins."""
from pathlib import Path
import math, sys, bpy, json
root=Path(__file__).resolve().parents[2]
base=root/'local/worlds/work/art'
source=base/'Sandy_Valley_Freight_Sign.blend'
out=base/'Data/meshes/shatteredamerica/freight_lane_sign.nif'
out.parent.mkdir(parents=True,exist_ok=True)
addons=Path(sys.argv[sys.argv.index('--')+1])
sys.path.insert(0,str(addons))
import io_scene_nifly as nifly
nifly.register()
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
# Model in native world units on a rigid roadside marker, front faces -Y.
def steel(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=(*color,1)
    n.inputs['Metallic'].default_value=.52;n.inputs['Roughness'].default_value=.70
    return m
frame=steel('Scaled dull steel',(.28,.24,.17))
paint=steel('Original painted enamel',(.34,.39,.27))
nodes=paint.node_tree.nodes; links=paint.node_tree.links
for tail,target in [('','Base Color'),('_n',None)]:
    node=nodes.new('ShaderNodeTexImage')
    path=base/'Data/textures/shatteredamerica'/f'freight_lane{tail}.dds'
    node.image=bpy.data.images.load(str(path))
    node.image.pack()
    if target:links.new(node.outputs['Color'],nodes.get('Principled BSDF').inputs[target])
    else:
        node.image.colorspace_settings.name='Non-Color'
        normal=nodes.new('ShaderNodeNormalMap')
        links.new(node.outputs['Color'],normal.inputs['Color']);links.new(normal.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
def block(name,pos,dim,mat,r):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=bpy.context.object;o.name=name;o.dimensions=dim;o.data.materials.append(mat)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b=o.modifiers.new('Rolled edge','BEVEL');b.width=r;b.segments=2
    return o
block('Steel post left',(-52,0,42),(6.5,7.4,84),frame,1.2)
block('Steel post right',(52,0,42),(6.5,7.4,84),frame,1.2)
block('Rolled enamel sign back',(0,-3,85),(138,4.0,69.7),frame,1.4)
for x in (-52,52):
    block('Back support angle',(x,-.70,83),(8,3.7,59),frame,.7)
verts=[(-67,-5.06,51),(67,-5.06,51),(67,-5.06,119),(-67,-5.06,119)]
m=bpy.data.meshes.new('Original face and planar UV');m.from_pydata(verts,[],[(0,1,2,3)]);m.update()
layer=m.uv_layers.new(name='UVMap')
for i,uv in enumerate([(0,0),(1,0),(1,1),(0,1)]):layer.data[i].uv=uv
o=bpy.data.objects.new('Face / Sandy Valley Freight',m);bpy.context.collection.objects.link(o);o.data.materials.append(paint)
for y in (54,115):
    for x in (-62,62):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10,ring_count=5,radius=1,location=(x,-5.32,y))
        o=bpy.context.object;o.name='Rounded steel mounting rivet';o.scale=(1.25,.44,1.25);o.data.materials.append(frame)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(source))
status=bpy.ops.export_scene.pynifly(filepath=str(out),target_game='FONV',intuit_defaults=False,blender_xf=False,export_modifiers=True,export_animations=False,write_bodytri=False)
if 'CANCELLED' in status or not out.is_file():raise RuntimeError(f'Native export failed: {status}')
from io_scene_nifly.pyn.pynifly import NifFile
n=NifFile(str(out))
print('FREIGHT_SIGN_NIF',n.game,[(s.name,len(s.verts),len(s.tris)) for s in n.shapes],flush=True)
if n.game not in {'FONV','FO3','FALLOUTNV','FALLOUT3'}:raise RuntimeError(f'Wrong NIF profile: {n.game}')
if len(n.shapes)<5 or any(not s.tris for s in n.shapes):raise RuntimeError('NIF missing geometry')
(base/'export_check.json').write_text(json.dumps({'target':n.game,'blender':list(bpy.app.version),'pynifly':list(nifly.bl_info['version']),'triangles':sum(len(s.tris) for s in n.shapes),'mesh_groups':len(n.shapes),'runtime_placed':False,'collision':'unverified'},indent=2))
