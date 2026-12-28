import bpy, sys, math
from mathutils import Vector
P='D:/code/OpenNV/runtime/assets/classic/props/'
bpy.ops.wm.read_factory_settings(use_empty=True)
name=sys.argv[sys.argv.index('--')+1]
bpy.ops.import_scene.gltf(filepath=P+name+'.glb')
g=lambda v:Vector((v[0],-v[2],v[1]))
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.45,.4,.4,1)
l=bpy.data.lights.new('s','SUN'); l.energy=3; o=bpy.data.objects.new('s',l); o.rotation_euler=(math.radians(60),0,math.radians(-50)); bpy.context.collection.objects.link(o)
for i,v in enumerate(eval(sys.argv[-1])):
    at,eye,fov,roll=v; c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); c.data.sensor_fit='VERTICAL'; c.data.angle=math.radians(fov); c.data.clip_end=2000; c.location=g(eye); q=(g(at)-g(eye)).to_track_quat('-Z','Y'); c.rotation_euler=q.to_euler(); c.rotation_euler.rotate_axis('Z',math.radians(roll)); bpy.context.collection.objects.link(c); sc.camera=c
    sc.render.resolution_x,sc.render.resolution_y=800,450; sc.render.image_settings.file_format='JPEG'; sc.render.filepath='D:/code/OpenNV/local/crew-models/desert/look/cv_%d.jpg'%i; bpy.ops.render.render(write_still=True)
import mathutils
for o in bpy.data.objects:
    if o.type=='MESH' and not o.name.startswith(('piece','pane')): print('OBJ',o.name,[round(x,1) for x in o.matrix_world@Vector(o.bound_box[0])],[round(x,1) for x in o.matrix_world@Vector(o.bound_box[6])],[m.name for m in o.data.materials])
