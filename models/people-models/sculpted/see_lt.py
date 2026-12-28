import sys;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;from make import *;import lt_body as B
A=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=newest('lieutenant'));objs=[o for o in bpy.data.objects if o.type=='MESH'];light()
for o in objs:o.hide_render=True
def clear(os):[bpy.data.objects.remove(o) for o in os]
if 'rest' in A:
    for o in objs:o.hide_render=False
    look('lt_rest',(0,0,1.25),5.4,(0,40,90,180),size=(620,760),spp=32,lens=60)
    for o in objs:o.hide_render=True
if 'idle' in A:
    p=posed(objs,B.J,'mutant','mtidle@0');look('lt_idle',(0,.1,1.1),5.4,(0,40,90,180,-60),size=(560,760),spp=32,lens=60);look('lt_bust',(0,.45,1.9),2.0,(0,35),size=(900,760),spp=48,lens=60,height=.0);clear(p)
if 'back' in A:                                                                                      # the harness from behind, as he bends
    for c in ('mtidle@0','2hraim@1','2hmattackright_a@0.4'):p=posed(objs,B.J,'mutant',c);look('lt_back_'+c.split('@')[0],(0,.15,1.95),2.6,(115,150,180,215),size=(560,560),spp=28,lens=70,height=.35);clear(p)
if 'walk' in A:
    for c in ('mtforward@0.25','2hmattackright_a@0.4','2hraim@1'):p=posed(objs,B.J,'mutant',c);look('lt_'+c.split('@')[0],(0,.1,1.1),5.4,(0,60),size=(560,760),spp=20,lens=60);clear(p)
if 'talk' in A:
    for n,o in (('shut',{'BMP':1}),('rest',{}),('open',{'Aah':1}),('round',{'Oh':1}),('blink',{'BlinkLeft':1,'Ee':1})):p=posed(objs,B.J,'mutant','mtidle@0',o);look('lt_say_'+n,(0,.62,1.9),1.25,(0,35) if n in('open','rest') else (0,),size=(640,640),spp=32,lens=70);clear(p)
