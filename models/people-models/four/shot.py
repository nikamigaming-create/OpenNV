"""shot.py <version> <step> <picture>: Hakunin's bust in the one fixed frame, pose and light of the original's picture. Nothing here is tuned to flatter a version."""
import sys,pickle,hashlib,importlib;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;from mathutils import Matrix,Vector
A=sys.argv[sys.argv.index('--')+1:];H=importlib.import_module(A[0]);st=float(A[1]);fresh();light();text=open(H.__file__,encoding='utf8').read();part=lambda a,b:text[text.index(a):text.index(b)]
def kept(name,made_by,make):
    """What has not changed since the last look."""
    f=OUT/f'_{A[0]}_{name}.pkl';k=hashlib.md5(made_by.encode()).hexdigest()
    if f.exists():
        old,s=pickle.loads(f.read_bytes())
        if old==k:return s
    s=make();f.write_bytes(pickle.dumps((k,s)));return s
skin=H.painted('sk').m;mats=H.mats();form=part('line=','def sculpt');s=kept('head',f'{st}'+form+part('def sculpt','def vein'),lambda:H.sculpt(st));head=[put('head',H.place(s.p),s.q,skin,s.m)]
rows=list(kept('crown',form+part('def whole' if 'def whole' in text else 'def on_skull','# His horns' if '# His horns' in text else '# Antlers, branch'),lambda:H.crown(1.1)).rows)
if hasattr(H,'horns'):rows+=kept('horns',part('# His horns','# Antlers, branch'),lambda:H.horns(1.)).rows
for p,q,a,l,d in rows:head.append(put(a,H.place(p),q,mats[a],d))
for k in (1,-1):p,q,m=H.ball(H.V3(*H.EYE)*H.V3(k,1,1),H.ER,(-.03*k,1,.02));head.append(put('eye',H.place(p),q,mats['eye'],m))
T=H.Teeth(H.line,2.45,8.45,(.38,.25,.80),10,6,9,((2,1),(8,0)),3.)
for l in (0,1):
    for k,m in ((T.skin(l),'tooth'),(T.gum(l),'gum')):head.append(put(m,H.place(k.p),k.q,mats[m],k.m))
worn=part('# ---- body','if __name__')+part('ANTLERS=','# ---- body')
for p,q,a,l,d in kept('trim',worn,lambda:H.trim(1.5)).rows:put(a,p,q,mats[a],d)
for n,f,mt in (('chest',lambda:H.body_skin(.42),skin),('hide',lambda:H.hide(.36),mats['hide'])):o=kept(n,worn,f);put(n,o.p,o.q,mt,o.m)
at=Vector((0,-.01,1.56));turn_=Matrix.Translation(at)@Matrix.Rotation(math.radians(-4),4,'Z')@Matrix.Rotation(math.radians(-4),4,'X')@Matrix.Translation(-at)      # turned a little to our left, the chin a little down
for o in head:o.matrix_world=turn_@o.matrix_world
sc=bpy.context.scene;bg=sc.world.node_tree.nodes['Background'];n=sc.world.node_tree;lp=n.nodes.new('ShaderNodeLightPath');mix=n.nodes.new('ShaderNodeMix');mix.data_type='RGBA';mix.inputs[6].default_value=(.006,.007,.010,1);mix.inputs[7].default_value=(.085,.090,.125,1);n.links.new(lp.outputs['Is Camera Ray'],mix.inputs[0]);n.links.new(mix.outputs[2],bg.inputs[0]);bg.inputs[1].default_value=1.
for name,where,e,c in (('key',(3.1,2.9,3.7),520,(1.,.93,.78)),('fill',(-2.6,3.,1.0),3,(.75,.80,1.)),('rim',(-3.6,-1.2,2.0),16,(1.,.22,.12))):o=bpy.data.objects[name];o['at']=where;o.data.energy=e;o.data.color=c      # one warm lamp from the upper left; a breath of red on the far edge
look(A[2],(-.005,.08,1.664),1.51,(0,),size=(1552,800),spp=40,lens=90)
