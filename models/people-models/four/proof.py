"""grey.py <step> <view> ...: Hakunin's painted head from the camera of the film, without waiting for the full build."""
import sys,pickle,hashlib;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;import hakunin_closer as H
A=sys.argv[sys.argv.index('--')+1:];st=float(A[0]);fresh();light();film_light();text=open(H.__file__,encoding='utf8').read();part=lambda a,b:text[text.index(a):text.index(b)]
def kept(name,made_by,make):
    """What has not changed since the last look."""
    f=OUT/f'_closer_{name}.pkl';k=hashlib.md5(made_by.encode()).hexdigest()
    if f.exists():
        old,s=pickle.loads(f.read_bytes())
        if old==k:return s
    s=make();f.write_bytes(pickle.dumps((k,s)));return s
skin=H.painted('sk').m;mats=H.mats();s=H.sculpt(st);put('head',H.place(s.p),s.q,skin,s.m);dark=bpy.data.materials.new('dark');dark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.035,.032,.024,1)
face=part('line=','def sculpt');G=kept('crown',face+part('def on_skull','def antlers'),lambda:H.crown(1.1))
for p,q,a,l,d in list(G.rows):put(a,H.place(p),q,mats[a],d)
worn=part('# ---- body','if __name__')+part('ANTLERS=','# ---- body')
for p,q,a,l,d in kept('trim',worn,lambda:H.trim(1.5)).rows:put(a,p,q,mats[a],d)
for n,f,mt in (('chest',lambda:H.body_skin(.42),skin),('hide',lambda:H.hide(.36),mats['hide'])):o=kept(n,worn,f);put(n,o.p,o.q,mt,o.m)
for k in (1,-1):p,q,m=H.ball(H.V3(*H.EYE)*H.V3(k,1,1),H.ER,(-.03*k,1,.02));put('eye',H.place(p),q,mats['eye'],m)
T=H.Teeth(H.line,2.45,8.45,(.38,.25,.80),10,6,9,((2,1),(8,0)),3.)
for l in (0,1):k=T.skin(l);put('teeth',H.place(k.p),k.q,mats['tooth'],k.m);k=T.gum(l);put('gum',H.place(k.p),k.q,mats['gum'],k.m)
if 'night' in A:                                                                                    # lit from the left of the picture, the other half nearly black
    bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value=.10
    for n,at,e in (('key',(3.6,1.9,2.9),260),('fill',(-3,2.4,1.5),3),('rim',(-1.9,-2.6,3.0),110)):o=bpy.data.objects[n];o['at']=at;o.data.energy=e
if 'film' in A:look('grey_film',(0,.17,1.69),.8,(0,),size=(1920,1080),spp=40,lens=47.6)
if 'near' in A:look('closer_near',(0,.17,1.70),.62,(0,),size=(1920,1080),spp=20,lens=47.6,height=-.05)          # as near and as low as the original stands
if 'side' in A:look('grey_side',(0,.1,1.68),1.05,(-38,38,90),size=(640,720),spp=20,lens=62)
