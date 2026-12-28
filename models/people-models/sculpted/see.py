"""see.py <person> <part> ...: how a finished model stands, moves and speaks."""
import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;from make import *;import man
A=sys.argv[sys.argv.index('--')+1:];who=A[0];stance=STANCES.get({'gizmo':'hands_on_desk','harold':'hunched','harold_grown':'hunched'}.get(who));sits=who=='gizmo';idle='dynamicidle_chairsit@0' if sits else 'mtidle@0'
bpy.ops.wm.open_mainfile(filepath=newest(who));objs=[o for o in bpy.data.objects if o.type=='MESH'];light()
for o in objs:o.hide_render=True
def clear(os):[bpy.data.objects.remove(o) for o in os]
def desk():
    old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath='D:/code/OpenNV/runtime/assets/classic/props/gizmo_desk.glb');return [o for o in bpy.data.objects if o not in old]
if 'rest' in A:
    for o in objs:o.hide_render=False
    look(who+'_rest',(0,0,.93),4.4,(0,40,90,180),size=(560,700),spp=28,lens=70)
    for o in objs:o.hide_render=True
if 'body' in A:
    p=posed(objs,man.J,'human',idle,extra=stance)
    if sits:
        look(who+'_seat',(0,.2,.75),4.,(0,40,90,180,-60),size=(520,560),spp=28,lens=70);t=desk();look(who+'_desk',(0,.35,.9),4.2,(0,40,-60),size=(760,620),spp=40,lens=70,height=.5);clear(t);look(who+'_bust',(0,.12,1.12),2.2,(0,40,90),size=(640,640),spp=40,lens=75)
    else:look(who+'_idle',(0,.05,.9),4.4,(0,40,90,180,-60),size=(500,700),spp=28,lens=70);look(who+'_bust',(0,.15,1.5),2.1,(0,40,90,180),size=(600,640),spp=40,lens=75)
    clear(p)
if 'dream' in A:                                                                                     # the close-up of the dream films: 0.8 m, 24 degrees high
    film_light()
    for n,m in (('shut',{}),('open',{'Aah':.45})):p=posed(objs,man.J,'human',idle,m,extra=stance);look(f'{who}_dream_{n}',(0,.2,1.655),.8,(0,),size=(1920,1080),spp=64,lens=47.6);clear(p)
    p=posed(objs,man.J,'human',idle,extra=stance);look(who+'_dream_turned',(0,.2,1.655),.8,(-35,35),size=(960,1080),spp=48,lens=95);clear(p)
    for o in bpy.data.objects:
        if o.get('lamp'):del o['at']
    light()
if 'walk' in A:p=posed(objs,man.J,'human','mtforward@0.25',extra=stance);look(who+'_walk',(0,.05,.9),4.4,(0,60,120),size=(500,700),spp=20,lens=70);clear(p)
if 'talk' in A:
    at=(0,.14,1.22) if sits else (0,.2,1.62)
    for n,o in (('rest',{}),('shut',{'BMP':1}),('open',{'Aah':1}),('round',{'Oh':1}),('wide',{'Ee':1,'BlinkLeft':1,'BlinkRight':1}),('anger',{'Anger':1})):
        p=posed(objs,man.J,'human',idle,o,extra=stance);look(f'{who}_say_{n}',at,.95,(0,40) if n in('open','rest') else (0,),size=(640,640),spp=36,lens=75);clear(p)
