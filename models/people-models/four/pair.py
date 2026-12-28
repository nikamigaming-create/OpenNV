"""pair.py <step>: Hakunin's bust in the pose, frame and light of the original's one picture: head bowed and leaning, one lamp from the upper left, blue night round him."""
import sys,pickle,hashlib;sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0])
from kit import *;import hakunin as H;from mathutils import Matrix,Vector
A=sys.argv[sys.argv.index('--')+1:];st=float(A[0]);fresh();light();film_light();text=open(H.__file__,encoding='utf8').read();part=lambda a,b:text[text.index(a):text.index(b)]
def kept(name,made_by,make):
    """What has not changed since the last look."""
    f=OUT/f'_{name}.pkl';k=hashlib.md5(made_by.encode()).hexdigest()
    if f.exists():
        old,s=pickle.loads(f.read_bytes())
        if old==k:return s
    s=make();f.write_bytes(pickle.dumps((k,s)));return s
skin=H.painted('sk').m;mats=H.mats();s=H.sculpt(st);head=[put('head',H.place(s.p),s.q,skin,s.m)];face=part('def crooked','def sculpt')
for p,q,a,l,d in list(kept('crown',face+part('def whole','# Antlers, branch'),lambda:H.crown(1.1)).rows):head.append(put(a,H.place(p),q,mats[a],d))
for k in (1,-1):p,q,m=H.ball(H.V3(*H.EYE)*H.V3(k,1,1),H.ER,(-.03*k,1,.02));head.append(put('eye',H.place(p),q,mats['eye'],m))
T=H.Teeth(H.line,2.8,7.75,(.38,.25,.80),10,6,9,((2,1),(8,0)),3.)
for l in (0,1):
    for k,m in ((T.skin(l),'tooth'),(T.gum(l),'gum')):head.append(put(m,H.place(k.p),k.q,mats[m],k.m))
worn=part('# ---- body','if __name__')+part('ANTLERS=','# ---- body')
for p,q,a,l,d in kept('trim',worn,lambda:H.trim(1.5)).rows:put(a,p,q,mats[a],d)
for n,f,mt in (('chest',lambda:H.body_skin(.42),skin),('hide',lambda:H.hide(.36),mats['hide'])):o=kept(n,worn,f);put(n,o.p,o.q,mt,o.m)
at=Vector((0,-.01,1.56));lean=Matrix.Translation(at)@Matrix.Rotation(math.radians(float(A[2]) if len(A)>2 else -4.5),4,'Y')@Matrix.Rotation(math.radians(-9),4,'X')@Matrix.Translation(-at)      # as the original holds his head
for o in head:o.matrix_world=lean@o.matrix_world
bg=bpy.context.scene.world.node_tree.nodes['Background'];bg.inputs[0].default_value=(.05,.13,.30,1);bg.inputs[1].default_value=.35
for n,where,e,c in (('key',(3.9,1.9,3.0),430,(1.,.93,.74)),('fill',(-3,2.4,1.2),2,(.25,.42,.75)),('rim',(-2.2,-2.6,3.2),110,(.45,.68,1.))):o=bpy.data.objects[n];o['at']=where;o.data.energy=e;o.data.color=c
n=bpy.context.scene.world.node_tree;co=n.nodes.new('ShaderNodeTexCoord');mp=n.nodes.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=(1,1,2.6);no=n.nodes.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=3.2;no.inputs['Detail'].default_value=9;no.inputs['Roughness'].default_value=.58;rp=n.nodes.new('ShaderNodeValToRGB');e=rp.color_ramp.elements;e[0].position=.40;e[0].color=(.012,.055,.20,1);e[1].position=.68;e[1].color=(.55,.72,.80,1)      # a sky of ours: night blue with torn cloud
n.links.new(co.outputs['Generated'],mp.inputs[0]);n.links.new(mp.outputs[0],no.inputs[0]);n.links.new(no.outputs[0],rp.inputs[0]);n.links.new(rp.outputs[0],bg.inputs[0]);lp=n.nodes.new('ShaderNodeLightPath');mt=n.nodes.new('ShaderNodeMath');mt.operation='MULTIPLY_ADD';mt.inputs[1].default_value=.75;mt.inputs[2].default_value=.10;n.links.new(lp.outputs['Is Camera Ray'],mt.inputs[0]);n.links.new(mt.outputs[0],bg.inputs[1])      # it is seen brightly and lights him little
look('pair',(0.0,.10,1.68),.74,(0,),size=(1706,960),spp=24,lens=50,height=.02)
