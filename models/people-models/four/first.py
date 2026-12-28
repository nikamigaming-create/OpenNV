"""first.py: the first Hakunin from the same camera and light, to be beaten."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *
fresh();light();film_light();bpy.ops.import_scene.gltf(filepath=str(OUT/'hakunin_first.glb'));bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value=.10
for n,at,e in (('key',(3.6,1.9,2.9),260),('fill',(-3,2.4,1.5),3),('rim',(-1.9,-2.6,3.0),110)):o=bpy.data.objects[n];o['at']=at;o.data.energy=e
look('first_near',(0,.17,1.70),.62,(0,),size=(1920,1080),spp=32,lens=47.6,height=-.05)
