"""The opening: a camera follows the Long Haul across a clockwork America while scrap cities crank up out of it and fall apart.

Runs inside Blender, on nothing but shapes made here:
  blender -b --factory-startup -P wastes/classic/opening.py -- map.json <folder for frames> <first> <last> [width]
``map.json`` is written by opening_film.py, which also makes the sound and puts the film together.
"""
import json,math,random,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector,Euler,Matrix

FPS=24
# place: its name, how big it is built, first beat of its rise, first beat of its fall. All stand up together for the last view.
PLACES={
 'v13':('VAULT 13',.30,4.5,9.0),'shady':('SHADY SANDS',.36,4.9,9.4),'v15':('VAULT 15',.24,5.3,9.6),'raiders':('RAIDERS',.24,5.7,9.8),'mbase':('MILITARY BASE',.32,6.0,9.5),'bros':('BROTHERHOOD',.28,6.6,11.2),
 'junk':('JUNKTOWN',.36,6.9,11.7),'necro':('NECROPOLIS',.36,7.7,12.1),'hub':('THE HUB',.42,8.0,12.5),'bone':('THE BONEYARD',.62,9.6,15.0),'cath':('THE CATHEDRAL',.40,10.2,13.75),'glow':('THE GLOW',.34,10.8,14.4),
 'arroyo':('ARROYO',.34,14.5,18.6),'klam':('KLAMATH',.28,14.9,18.9),'den':('THE DEN',.32,15.2,19.2),'redding':('REDDING',.30,16.0,19.9),'modoc':('MODOC',.28,16.4,20.0),'gecko':('GECKO',.32,16.9,20.6),'vcity':('VAULT CITY',.40,16.7,20.9),
 'sierra':('SIERRA ARMY BASE',.26,18.0,21.6),'hills':('BROKEN HILLS',.28,18.3,21.8),'reno':('NEW RENO',.56,18.2,22.2),'ncr':('NCR',.44,19.9,23.4),'navarro':('NAVARRO',.28,21.0,24.6),'frisco':('SAN FRANCISCO',.62,21.3,26.0),'enclave':('THE OIL RIG',.42,22.2,24.75),
 'dc':('CAPITAL WASTELAND',.90,26.9,33.7),'gnr':('GALAXY NEWS RADIO',.30,28.0,33.3),'rivet':('RIVET CITY',.38,28.3,33.5),'citadel':('THE CITADEL',.34,28.2,33.4),'megaton':('MEGATON',.42,29.2,32.35),'v101':('VAULT 101',.26,29.4,33.0),'tenpenny':('TENPENNY TOWER',.34,29.8,33.6),'paradise':('PARADISE FALLS',.28,30.0,33.2),'raven':('RAVEN ROCK',.28,30.4,33.4),'dave':('REPUBLIC OF DAVE',.24,28.6,33.0),
 'coal':('COAL COUNTRY',.42,32.9,35.8),'arch':('GREAT RIVERS',.90,33.5,36.8),'ozark':('THE OZARKS',.40,34.4,37.2),'plains':('HIGH PLAINS',.90,35.0,38.4),'desert':('HIGH DESERT',.44,36.6,39.6),'river':('COLORADO RIVER',.32,37.4,41.0),
 'vegas':('NEW VEGAS',.95,38.8,99.),'good':('GOODSPRINGS',.32,38.4,43.8),'primm':('PRIMM',.36,38.2,43.6),'novac':('NOVAC',.38,37.8,43.4),'hoover':('HOOVER DAM',.40,38.0,43.9),'black':('BLACK MOUNTAIN',.28,38.6,44.0),'helios':('HELIOS ONE',.32,38.2,43.5),'fort':('THE FORT',.30,38.8,44.1),'nellis':('NELLIS',.30,39.6,44.2)}
TIMES={k:(v[2],v[3]) for k,v in PLACES.items()}
FINALE,END=45.4,54.0
# second, looking at (place or x,y), height of the look, distance, compass the camera stands at, degrees up
VIEWS=[(0,(-.2,.2),0,21.5,180,62),(2.9,(-1.2,.2),0,17.,186,50),(5.9,'shady',.10,1.35,198,24),(8.1,'junk',.10,1.25,172,22),(10.0,'hub',.12,1.25,165,21),(12.0,'bone',.20,1.45,182,18),(13.9,'cath',.20,1.75,212,21),
       (16.3,'den',.10,1.45,186,24),(18.1,'vcity',.12,1.35,204,22),(20.1,'reno',.18,1.30,182,18),(21.7,'ncr',.12,1.25,168,21),(23.4,'frisco',.16,1.80,160,18),(25.1,'enclave',.22,1.85,142,20),
       (28.7,'dc',.30,2.9,160,17),(30.6,'dc',.34,2.8,190,20),(32.3,'megaton',.14,1.75,196,19),(33.8,'megaton',.20,2.3,205,24),(35.5,'arch',.34,2.5,168,20),(37.2,'plains',.30,2.5,160,20),
       (39.5,'novac',.12,1.75,160,20),(41.3,'vegas',.42,3.2,160,17),(43.2,'vegas',.62,3.3,186,15),(45.2,'vegas',.66,3.4,200,20),(49.2,(-.2,-1.4),.1,22.5,184,50),(51.2,(-.3,-1.9),.2,24.2,180,42),(54.0,(-.3,-2.0),.2,23.2,178,40)]
# second, where (place, lost city or x,y), size: the bombs that fell in these stories, and the war that came before them all.
NUKES=[(1.0,'SEATTLE',1.),(1.15,'NEW YORK',1.1),(1.3,'CHICAGO',1.1),(1.45,'WASHINGTON',1.2),(1.55,'HOUSTON',1.),(1.7,'LOS ANGELES',1.2),(1.8,'DENVER',1.),(1.95,'ATLANTA',1.),(2.05,'BOSTON',.9),(2.15,'SAN FRANCISCO',1.),(2.3,'DALLAS',1.),(2.4,'MINNEAPOLIS',.9),(2.5,'PITTSBURGH',.9),(2.65,'MIAMI',.9),(2.7,'DETROIT',.9),(2.8,'SALT LAKE',.9),(2.95,'NEW ORLEANS',.9),(3.1,'PHOENIX',.9),
       (9.35,'mbase',.42),(13.6,'cath',.62),(24.6,'enclave',.66),(32.2,'megaton',.72)]
# Mr. House's missiles meeting what was meant for Las Vegas: second, x, y, height from the tower.
SAVES=[(41.5,-.9,.5,1.5),(41.75,.8,.7,1.75),(42.0,-.35,.9,2.0),(42.2,1.1,.1,1.4),(42.45,.25,.8,2.1),(42.7,-1.2,.2,1.75)]

def smooth(t):t=max(0,min(1,t));return t*t*(3-2*t)

class Stage:
    def __init__(self,said):
        self.said=said;self.parts=[];self.gears=[];self.chips=[];self.dust=[];self.rng=random.Random(1950);self.k={k:v[1] for k,v in PLACES.items()};self.puffs=[];self.shots=[];self.spots=said['spots'];self.mats={}
        s=bpy.context.scene;self.s=s
        for o in list(bpy.data.objects):bpy.data.objects.remove(o)
        for e in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE'):
            try:s.render.engine=e;break
            except TypeError:pass
        w=s.world or bpy.data.worlds.new('w');s.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.012,.030,.020,1);w.node_tree.nodes['Background'].inputs[1].default_value=.9
        s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in [i.identifier for i in s.view_settings.bl_rna.properties['look'].enum_items] else 'None'
        ee=s.eevee
        for k,v in (('taa_render_samples',24),('use_shadows',True),('use_raytracing',False),('use_gtao',True)):
            if hasattr(ee,k):setattr(ee,k,v)
    # -- surfaces
    def mat(self,name):
        if name in self.mats:return self.mats[name]
        m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;n=t.nodes;b=next(x for x in n if x.type=='BSDF_PRINCIPLED');L=t.links.new;glow={'green':((.03,.9,.16),1.5),'amber':((1,.27,.015),1.7),'hot':((1,.62,.22),1.5),'red':((.9,.012,.004),1.15),'faint':((.05,.55,.16),.55),'sea':((.03,.35,.12),.28),'acid':((.25,1,.05),3.)}
        if name in glow:
            c,k=glow[name];b.inputs['Base Color'].default_value=(0,0,0,1);b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=k
        elif name=='puff':
            # Smoke lit from inside: the object's colour says how hot it still is.
            i=n.new('ShaderNodeObjectInfo');co=n.new('ShaderNodeTexCoord');z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=2.4;z.inputs['Detail'].default_value=7;r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.47;r.color_ramp.elements[1].position=.66;r.color_ramp.elements[0].color=(.05,.022,.012,1);r.color_ramp.elements[1].color=(1,1,1,1);x=n.new('ShaderNodeMixRGB');x.blend_type='MULTIPLY';x.inputs[0].default_value=1
            L(co.outputs['Object'],z.inputs[0]);L(z.outputs[0],r.inputs[0]);L(i.outputs['Color'],x.inputs[1]);L(r.outputs[0],x.inputs[2]);L(x.outputs[0],b.inputs['Emission Color']);b.inputs['Emission Strength'].default_value=1;b.inputs['Base Color'].default_value=(.13,.10,.08,1);b.inputs['Roughness'].default_value=1
            u=n.new('ShaderNodeBump');u.inputs['Strength'].default_value=1.;u.inputs['Distance'].default_value=.25;L(z.outputs[0],u.inputs['Height']);L(u.outputs[0],b.inputs['Normal'])
        elif name=='dust':
            for x in list(n):n.remove(x)
            out=n.new('ShaderNodeOutputMaterial');mix=n.new('ShaderNodeMixShader');clear=n.new('ShaderNodeBsdfTransparent');body=n.new('ShaderNodeBsdfDiffuse');body.inputs[0].default_value=(.42,.30,.18,1);co=n.new('ShaderNodeTexCoord');g=n.new('ShaderNodeTexGradient');g.gradient_type='SPHERICAL';z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=2.6;z.inputs['Detail'].default_value=6;i=n.new('ShaderNodeObjectInfo');a=n.new('ShaderNodeMath');a.operation='MULTIPLY';c=n.new('ShaderNodeMath');c.operation='MULTIPLY'
            L(co.outputs['Object'],g.inputs[0]);L(co.outputs['Object'],z.inputs[0]);L(g.outputs[1],a.inputs[0]);L(z.outputs[0],a.inputs[1]);L(a.outputs[0],c.inputs[0]);L(i.outputs['Alpha'],c.inputs[1]);L(c.outputs[0],mix.inputs[0]);L(clear.outputs[0],mix.inputs[1]);L(body.outputs[0],mix.inputs[2]);L(mix.outputs[0],out.inputs[0])
            for k,v in (('surface_render_method','BLENDED'),('blend_method','BLEND')):
                try:setattr(m,k,v);break
                except (AttributeError,TypeError):pass
        else:
            dark,light,metal,rough,scale={'rust':((.05,.022,.012),(.42,.15,.045),.55,.62,7.),'iron':((.030,.034,.034),(.17,.18,.17),.85,.42,9.),'brass':((.10,.055,.018),(.60,.37,.12),.95,.32,8.),'plaster':((.13,.095,.065),(.62,.52,.38),0,.9,6.),'land':((.008,.020,.013),(.030,.066,.042),.6,.5,1.3),'floor':((.003,.007,.005),(.007,.015,.010),.4,.55,.8),'wall':((.055,.038,.028),(.34,.24,.15),.15,.8,6.)}[name]
            co=n.new('ShaderNodeTexCoord');z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=scale;z.inputs['Detail'].default_value=9;r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.36;r.color_ramp.elements[1].position=.66;r.color_ramp.elements[0].color=(*dark,1);r.color_ramp.elements[1].color=(*light,1)
            L(co.outputs['Object'],z.inputs[0]);L(z.outputs[0],r.inputs[0]);L(r.outputs[0],b.inputs['Base Color']);b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=rough
            u=n.new('ShaderNodeBump');u.inputs['Strength'].default_value=.35;u.inputs['Distance'].default_value=.02;L(z.outputs[0],u.inputs['Height']);L(u.outputs[0],b.inputs['Normal'])
            if name=='wall':
                # A few of the windows still have a light behind them.
                sep=n.new('ShaderNodeSeparateXYZ');add=n.new('ShaderNodeMath');com=n.new('ShaderNodeCombineXYZ');w=n.new('ShaderNodeTexBrick');lit=n.new('ShaderNodeTexWhiteNoise');lit.noise_dimensions='2D';sc=n.new('ShaderNodeVectorMath');sc.operation='SCALE';sc.inputs['Scale'].default_value=1.;snap=n.new('ShaderNodeVectorMath');snap.operation='SNAP';snap.inputs[1].default_value=(.05,.045,1);gt=n.new('ShaderNodeMath');gt.operation='GREATER_THAN';gt.inputs[1].default_value=.70;mul=n.new('ShaderNodeMath');mul.operation='MULTIPLY';inv=n.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;dim=n.new('ShaderNodeMixRGB');dim.inputs[2].default_value=(.006,.008,.006,1)
                L(co.outputs['Object'],sep.inputs[0]);L(sep.outputs[0],add.inputs[0]);L(sep.outputs[1],add.inputs[1]);L(add.outputs[0],com.inputs[0]);L(sep.outputs[2],com.inputs[1]);w.offset=0;w.inputs['Scale'].default_value=1;w.inputs['Mortar Size'].default_value=.013;w.inputs['Mortar Smooth'].default_value=0;w.inputs['Brick Width'].default_value=.05;w.inputs['Row Height'].default_value=.045
                L(com.outputs[0],w.inputs[0]);L(com.outputs[0],snap.inputs[0]);L(snap.outputs[0],lit.inputs[0]);L(lit.outputs[0],gt.inputs[0]);L(w.outputs[1],inv.inputs[1]);L(inv.outputs[0],mul.inputs[0]);L(gt.outputs[0],mul.inputs[1]);L(inv.outputs[0],dim.inputs[0]);L(r.outputs[0],dim.inputs[1]);L(dim.outputs[0],b.inputs['Base Color']);e=n.new('ShaderNodeMath');e.operation='MULTIPLY';e.inputs[1].default_value=2.6;L(mul.outputs[0],e.inputs[0]);L(e.outputs[0],b.inputs['Emission Strength']);b.inputs['Emission Color'].default_value=(1,.55,.16,1)
        self.mats[name]=m;return m
    # -- shapes
    def thing(self,name,verts,faces,mat,flat=True):
        me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();me.materials.append(self.mat(mat));o=bpy.data.objects.new(name,me);self.s.collection.objects.link(o)
        if not flat:
            for p in me.polygons:p.use_smooth=True
        return o
    def frustum(self,w,d,h,mat,top=1.,n=4,turn=None):
        """A box, a drum or a spike standing on its own floor."""
        turn=math.pi/4 if turn is None and n==4 else turn or 0;k=math.sqrt(2) if n==4 else 1;ring=lambda s,z:[(w/2*k*s*math.cos(turn+math.tau*i/n),d/2*k*s*math.sin(turn+math.tau*i/n),z) for i in range(n)]
        return self.thing('p',ring(1,0)+ring(max(top,.001),h),[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],mat)
    def dome(self,r,h,mat,n=20,m=6,gone=.0):
        v=[(r*math.cos(math.pi/2*j/m)*math.cos(math.tau*i/n),r*math.cos(math.pi/2*j/m)*math.sin(math.tau*i/n),h*math.sin(math.pi/2*j/m)) for j in range(m+1) for i in range(n)]
        return self.thing('p',v,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m) for i in range(n) if self.rng.random()>=gone],mat)
    def rod(self,a,b,w,mat):
        a,b=Vector(a),Vector(b);o=self.frustum(w,w,(b-a).length,mat);o['rest']=0;return o,a,(b-a).to_track_quat('Z','Y').to_euler()
    def gear(self,r,teeth,h,mat):
        v=[];n=teeth*4
        for z in (0,h):
            for i in range(n):q=r*(1.10 if i%4 in (1,2) else .95);a=math.tau*(i+.0)/n;v.append((q*math.cos(a),q*math.sin(a),z))
            for i in range(n):a=math.tau*i/n;v.append((r*.72*math.cos(a),r*.72*math.sin(a),z))
        f=[]
        for i in range(n):
            j=(i+1)%n;f+=[(2*n+i,2*n+j,3*n+j,3*n+i),(i,j,2*n+j,2*n+i),(n+j,n+i,3*n+i,3*n+j)]
        return self.thing('gear',v,f,mat)
    def text(self,s,size,mat,deep=.02):
        c=bpy.data.curves.new('t','FONT');c.body=s;c.size=size;c.extrude=deep;c.align_x='CENTER';c.space_character=1.12
        try:c.font=bpy.data.fonts.load(self.said['font'],check_existing=True)
        except RuntimeError:pass
        c.materials.append(self.mat(mat));o=bpy.data.objects.new('t',c);self.s.collection.objects.link(o);return o
    def line(self,pts,w,mat,z=.0):
        c=bpy.data.curves.new('l','CURVE');c.dimensions='3D';c.bevel_depth=w;c.bevel_resolution=0;s=c.splines.new('POLY');s.points.add(len(pts)-1)
        for p,q in zip(s.points,pts):p.co=(q[0],q[1],q[2] if len(q)>2 else z,1)
        c.materials.append(self.mat(mat));o=bpy.data.objects.new('l',c);self.s.collection.objects.link(o);return o
    # -- putting pieces into a city. x, y, z from its middle; ``step`` orders the crank.
    def add(self,city,o,at,rot=(0,0,0),step=0.,tall=None,spin=None):
        c=self.spots[city];k=self.k[city];o.scale=(k,k,k);self.parts.append(dict(o=o,city=city,k=k,at=Vector((c[0]+at[0]*k,c[1]+at[1]*k,at[2]*k)),rot=Euler(rot),step=step*(.75 if k<.5 else 1),drop=((tall if tall else 1.5)+at[2]+.15)*k,lean=self.rng.choice((-1,1))*self.rng.uniform(.6,1.5),roll=self.rng.uniform(-.9,.9),late=self.rng.random(),seed=self.rng.random()*99,spin=spin));return o
    def tower(self,city,x,y,w,d,h,n,mat='wall',top=1.,step=0.,ruin=True,yaw=0):
        """Storeys stacked by somebody in a hurry, with struts holding them up."""
        r=self.rng;z=0
        for i in range(n):
            k=1+(top-1)*i/n;last=i==n-1;hh=h/n*r.uniform(.86,1.12);o=self.frustum(w*k*(.72 if last and ruin else 1),d*k*(.8 if last and ruin else 1),hh,mat if i%3!=2 else r.choice((mat,'rust')),top=(1+(top-1)*(i+1)/n)/k)
            self.add(city,o,(x+r.uniform(-1,1)*.035*w,y+r.uniform(-1,1)*.035*d,z),(r.uniform(-.025,.025),r.uniform(-.025,.025),yaw+r.uniform(-.05,.05)),step+i*.16)
            if i<n-1:self.add(city,self.frustum(w*k*1.1,d*k*1.1,.012,'iron'),(x,y,z+hh-.006),(0,0,yaw+r.uniform(-.06,.06)),step+i*.16+.05)
            z+=hh*.985
        if ruin:
            for _ in range(5):q=(x+r.uniform(-.3,.3)*w,y+r.uniform(-.3,.3)*d,z-.03);o,a,e=self.rod(q,(q[0]+r.uniform(-.05,.05),q[1]+r.uniform(-.05,.05),q[2]+r.uniform(.06,.17)),.008,'iron');self.add(city,o,a,e,step+n*.16)
        for s in (-1,1):o,a,e=self.rod((x+s*w*1.05,y-d*.75,0),(x+s*w*.42,y-d*.52,h*.5),.014,'rust');self.add(city,o,a,e,step+.1)
        return z
    def shack(self,city,x,y,step=0.,size=1.):
        r=self.rng;w,d,h=(r.uniform(.08,.14)*size,r.uniform(.07,.11)*size,r.uniform(.05,.09)*size);yaw=r.uniform(0,math.pi);self.add(city,self.frustum(w,d,h,r.choice(('rust','wall','plaster'))),(x,y,0),(0,0,yaw),step);self.add(city,self.frustum(w*1.25,d*1.25,.01,'iron'),(x,y,h),(r.uniform(-.2,.2),r.uniform(-.12,.12),yaw),step+.12)
    def ground(self):
        said=self.said;c=said['coast'];n=len(c)
        me=bpy.data.meshes.new('land');bm=bmesh.new();top=[bm.verts.new((x,y,0)) for x,y in c];low=[bm.verts.new((x,y,-.12)) for x,y in c];f=bm.faces.new(top)
        if f.calc_area() and f.normal.z<0:f.normal_flip()
        for i in range(n):bm.faces.new((top[i],top[(i+1)%n],low[(i+1)%n],low[i]))
        bmesh.ops.triangulate(bm,faces=[f]);bm.to_mesh(me);bm.free();me.materials.append(self.mat('land'));self.s.collection.objects.link(bpy.data.objects.new('land',me))
        self.thing('floor',[(-60,-60,-.1),(60,-60,-.1),(60,60,-.1),(-60,60,-.1)],[(0,1,2,3)],'floor')
        for k in range(-24,25):self.line([(k,-24),(k,24)],.0035,'sea',-.097);self.line([(-24,k),(24,k)],.0035,'sea',-.097)
        self.line(c+[c[0]],.016,'green',.004)
        for s in said['states']:self.line(s,.0042,'faint',.002)
        for i,s in enumerate(said['ranges']):
            r=random.Random(i)
            for (x0,y0),(x1,y1) in zip(s,s[1:]):
                m=max(1,int(math.hypot(x1-x0,y1-y0)/.17))
                for j in range(m):
                    x,y=x0+(x1-x0)*j/m+r.uniform(-.09,.09),y0+(y1-y0)*j/m+r.uniform(-.09,.09)
                    if min(math.hypot(x-q[0],y-q[1]) for q in self.spots.values())<.62:continue
                    h=r.uniform(.08,.24);o=self.frustum(h*1.5,h*1.3,h,'iron',.03,n=r.choice((4,5,6)),turn=r.random()*6);o.location=(x,y,-.004);o.rotation_euler=(0,0,r.random()*6)
        # What is left of everywhere else: black stumps with a few embers, so no stretch of the flight is empty.
        rr=random.Random(2077);blocks=[self.frustum(1,1,1,m,top=k) for m,k in (('iron',.7),('wall',.86),('rust',.55),('iron',.9))]
        for b in blocks:b.hide_render=True
        ember=self.frustum(1,1,1,'amber');ember.hide_render=True;all_=[(x,y,1.) for _,x,y in said['dead']]+[(x,y,.72) for x,y in said['ruins']]
        for x,y,k in all_:
            if min(math.hypot(x-u,y-v)-.62*self.k[c] for c,(u,v) in self.spots.items())<.16:continue
            for i in range(13):
                a,d=rr.random()*6.283,rr.random()**.7*.21*k;w=rr.uniform(.022,.05)*k;h=rr.uniform(.03,.22)*k*(1.25-d/(.21*k)*.8);o=bpy.data.objects.new('stump',(ember if i>10 else rr.choice(blocks)).data);self.s.collection.objects.link(o);o.location=(x+d*math.cos(a),y+d*math.sin(a),0)
                o.scale=(w*.4,w*.4,.012) if i>10 else (w,w*rr.uniform(.6,1.),h);o.rotation_euler=(rr.uniform(-.16,.16),rr.uniform(-.16,.16),rr.random()*3)
        for name,x,y in said['dead']:
            for q in (.07,.045):self.line([(x+q*math.cos(math.tau*i/20),y+q*math.sin(math.tau*i/20)) for i in range(21)],.0035,'faint',.003)
        self.roads=[]
        for pts,a,b in said['roads']:o=self.line(pts,.026 if len(pts)>90 else .011,'amber',.003);self.roads.append((o,a,b))
        self.names=[]
        for city,(x,y) in self.spots.items():
            q=self.k[city];sea=-.085 if city=='enclave' else 0
            for r,t,h,m,k in ((.56,26,.034,'brass',1.),(.33,16,.038,'iron',-1.7)):
                o=self.gear(r*q,t,h*q,m);o.location=(x,y,-.012*q+sea);self.gears.append((o,city,k))
            hub=self.frustum(.46*q,.46*q,.012,'rust',n=24,turn=0);hub.location=(x,y,-.002+sea)
            seen=min((v for v in VIEWS if v[0]>TIMES[city][0]),key=lambda v:v[0]);az=math.radians(seen[4]);name=PLACES[city][0];size=max(.052,.165*q)*(1 if len(name)<13 else .74);far=.60*q+size*.55
            o=self.text(name,size,'hot',.002);o.location=(x+math.sin(az)*far,y+math.cos(az)*far,.025+size*.52);o.rotation_euler=(math.radians(52),0,math.pi-az);self.names.append((o,city))
        self.big=[]
        for name,x,y,size in (('FALLOUT 2',-10.75,3.1,.86),('FALLOUT 1',-10.35,-.75,.86),('NEW VEGAS',-5.2,-2.75,.80),('CAPITAL WASTELAND',9.75,.35,.80)):
            for j,w in enumerate(name.split(' ') if len(name)>10 else [name]):o=self.text(w,size,'hot',.02);o.location=(x,y-j*size*.95,.03);self.big.append(o)
    def cities(self):
        r=self.rng;add,F=self.add,self.frustum
        # Washington: the dome with a bite out of it, and the split obelisk in its scaffold.
        add('dc',F(.62,.24,.10,'plaster'),(-.02,.10,0),(0,0,.0),.0)
        for i in range(11):add('dc',F(.018,.018,.10,'plaster',n=8),(-.31+.058*i,-.05,0),(r.uniform(-.05,.05),r.uniform(-.05,.05),0),.2+.05*i)
        add('dc',F(.66,.10,.022,'plaster'),(-.02,-.05,.10),(.02,.01,0),.75)
        add('dc',F(.26,.26,.10,'plaster',n=18),(-.02,.10,.10),(0,.03,0),.6)
        for i in range(12):a=math.tau*i/12;add('dc',F(.013,.013,.09,'plaster',n=6),(-.02+.125*math.cos(a),.10+.125*math.sin(a),.19),(0,0,0),.75+.03*i)
        add('dc',F(.28,.28,.018,'iron',n=20),(-.02,.10,.28),(.02,-.02,0),1.05);add('dc',self.dome(.135,.17,'plaster',gone=.22),(-.02,.10,.295),(0,.04,0),1.2);add('dc',self.dome(.118,.15,'rust',n=9,m=4,gone=.35),(-.02,.10,.295),(0,0,0),1.15);add('dc',F(.03,.03,.11,'iron',.4,n=8),(-.02,.10,.455),(0,.09,0),1.45)
        z=0
        for i in range(7):k=1-.055*i;add('dc',F(.095*k,.095*k,.145,'plaster' if i!=4 else 'rust',.945),(.30+(.014 if i>4 else 0),-.22,z),(0,(.05 if i>4 else 0)+r.uniform(-.012,.012),r.uniform(-.04,.04)),.5+.17*i);z+=.144
        add('dc',F(.065,.065,.07,'plaster',.02),(.325,-.22,z),(0,.06,0),1.8)
        for sx in (-1,1):
            for sy in (-1,1):o,a,e=self.rod((.30+sx*.085,-.22+sy*.085,0),(.30+sx*.065,-.22+sy*.065,.62),.010,'rust');add('dc',o,a,e,.9)
        for k in range(1,6):add('dc',F(.17-.006*k,.17-.006*k,.007,'iron'),(.30,-.22,.11*k),(r.uniform(-.05,.05),r.uniform(-.05,.05),0),.8+.12*k)
        self.tower('dc',-.36,-.20,.13,.11,.36,4,step=.7);self.tower('dc',.10,.36,.12,.12,.44,5,step=.5);self.tower('dc',-.27,.36,.15,.10,.27,3,step=.3)
        # The rivers: the great arch, one plate at a time from both feet, and a bridge that stops half way.
        n=17
        for i in range(n):
            q=lambda t:Vector((.36*math.cos(math.pi*(1-t)),0,.80*math.sin(math.pi*t)**.86));a,b=q(i/n),q((i+1)/n);w=.075-.035*math.sin(math.pi*(i+.5)/n);o=F(w,w,(b-a).length*1.04,'iron' if i%4 else 'rust')
            if i==10:continue
            add('arch',o,a,((b-a).to_track_quat('Z','Y')).to_euler(),.25+.15*min(i,n-1-i))
        for i in range(7):add('arch',F(.11,.10,.016,'rust'),(-.45+.108*i,-.25,.10-(0 if i<5 else .05*(i-4))),(0,.0 if i<5 else .5,r.uniform(-.05,.05)),.4+.13*i);i%2 or add('arch',F(.025,.07,.10,'plaster'),(-.45+.108*i,-.25,0),(0,0,0),.3+.13*i)
        self.tower('arch',-.12,.26,.12,.10,.42,4,step=.4);self.tower('arch',.16,.28,.11,.11,.30,3,step=.6)
        for x,y in ((-.38,.18),(.40,.14),(.05,-.36),(-.2,-.38)):self.shack('arch',x,y,.6)
        # The plains: a wind pump that still turns, silos, a tank on legs.
        for sx in (-1,1):
            for sy in (-1,1):o,a,e=self.rod((-.18+sx*.08,sy*.08,0),(-.18+sx*.015,sy*.015,.62),.012,'rust');add('plains',o,a,e,.3)
        for k in range(1,5):add('plains',F(.165-.032*k,.165-.032*k,.007,'iron'),(-.18,0,.12*k),(0,0,0),.3+.1*k)
        for i in range(12):
            o=self.thing('p',[(.03,-.006,0),(.19,-.032,.012),(.19,.032,-.012),(.03,.006,0)],[(0,1,2,3),(3,2,1,0)],'iron');add('plains',o,(-.18,-.035,.63),(math.pi/2,0,0),1.0+.05*i,spin=math.tau*i/12)
        for i,(x,h) in enumerate(((.10,.40),(.24,.48),(.38,.36))):add('plains',F(.13,.13,h,'plaster' if i!=1 else 'rust',n=16),(x,.16,0),(r.uniform(-.04,.04),r.uniform(-.05,.05),0),.4+.2*i);add('plains',self.dome(.068,.06,'iron',n=14,m=3,gone=.12*i),(x,.16,h),(0,0,0),.75+.2*i)
        for sx in (-1,1):
            for sy in (-1,1):o,a,e=self.rod((.22+sx*.09,-.20+sy*.09,0),(.22+sx*.055,-.20+sy*.055,.30),.012,'rust');add('plains',o,a,e,.6)
        add('plains',F(.19,.19,.13,'rust',n=14),(.22,-.20,.30),(.05,.03,0),.95);add('plains',F(.21,.21,.07,'iron',.05,n=14),(.22,-.20,.43),(.05,.03,0),1.1)
        for i in range(5):add('plains',F(.013,.013,.26,'rust',n=5),(-.46+.22*i,-.40,0),(r.uniform(-.12,.12),r.uniform(-.14,.14),0),.5+.12*i);add('plains',F(.085,.010,.010,'rust'),(-.46+.22*i,-.40,.225),(0,0,0),.6+.12*i)
        self.shack('plains',-.36,.24,.4,1.4);self.shack('plains',-.10,.34,.5,1.3)
        # Vegas: the tall one with its saucer, and lights that never learned the war was over.
        z=0
        for i in range(8):k=1-.055*i;add('vegas',F(.17*k,.17*k,.142,'plaster' if i%3 else 'wall',.945,n=10),(0,.08,z),(0,r.uniform(-.012,.012),r.uniform(-.05,.05)),.2+.15*i);add('vegas',F(.185*k,.185*k,.010,'amber' if i%2 else 'iron',n=10),(0,.08,z+.137),(0,0,0),.28+.15*i);z+=.142
        add('vegas',F(.15,.15,.07,'rust',2.5,n=22),(0,.08,z),(0,.03,0),1.5,spin='slow');add('vegas',F(.385,.385,.020,'red',n=28),(0,.08,z+.07),(0,.03,0),1.6);add('vegas',F(.40,.40,.055,'plaster',n=22),(0,.08,z+.09),(0,.03,0),1.68);add('vegas',F(.34,.34,.075,'rust',.22,n=22),(0,.08,z+.145),(0,.03,0),1.78);add('vegas',F(.022,.022,.26,'iron',.1,n=6),(0,.08,z+.215),(0,.07,0),1.95)
        for x,y,w,h,c in ((-.32,.05,.17,.34,'red'),(.31,.10,.18,.40,'green'),(-.20,-.28,.15,.22,'amber'),(.24,-.26,.16,.26,'red')):
            self.tower('vegas',x,y,w,w*.8,h,3,step=.6)
            for k in range(3):add('vegas',F(w*1.14,.012,.012,c),(x,y-w*.44,h*(.25+.26*k)),(0,r.uniform(-.05,.05),0),1.1+.12*k)
            add('vegas',F(.05,.014,.17,'iron'),(x+w*.62,y-w*.45,0),(0,.05,0),.9);add('vegas',F(.10,.02,.085,c),(x+w*.62,y-w*.45,.17),(0,.10,0),1.3)
        for i in range(9):add('vegas',F(.02,.02,.05,'hot',n=6),(-.44+.11*i,-.42,0),(0,0,0),.6+.08*i)
        # The Boneyard: what is left of the big towers, and the freeway that used to go somewhere.
        for x,y,w,h,m,s in ((-.05,.16,.17,.86,7,.2),(.17,.20,.15,.62,5,.4),(-.25,.22,.14,.70,6,.3),(.33,.02,.13,.44,4,.6),(-.38,.02,.14,.36,3,.7),(.05,-.10,.12,.30,3,.8)):self.tower('bone',x,y,w,w*.85,h,m,step=s,top=.92,yaw=r.uniform(-.2,.2))
        for i in range(9):
            if i==5:continue
            down=i in (4,6);add('bone',F(.104,.115,.020,'plaster'),(-.46+.108*i,-.30,.155-(.055 if down else 0)),(0,(.55 if i==4 else -.6) if down else r.uniform(-.03,.03),0),.4+.12*i)
            if i%2==0 and not down:add('bone',F(.032,.05,.155,'plaster',1.3),(-.46+.108*i,-.30,0),(0,0,0),.3+.12*i)
        for x,y in ((-.44,-.18),(-.16,-.20),(.20,-.19),(.45,-.16),(.40,.30)):
            h=r.uniform(.16,.24);add('bone',F(.017,.017,h,'rust',.6,n=6),(x,y,0),(r.uniform(-.1,.1),r.uniform(-.12,.12),0),.9)
            for i in range(6):o,a,e=self.rod((x,y,h),(x+.075*math.cos(i*1.05),y+.075*math.sin(i*1.05),h-.03),.010,'iron');add('bone',o,a,e,1.15)
        # Reno: the arch over the street, casinos leaning on one another.
        for sx in (-1,1):self.tower('reno',sx*.30,-.18,.055,.055,.34,3,'rust',step=.3,ruin=False)
        for i in range(9):t=(i-4)/4;add('reno',F(.074,.030,.10,'iron'),(.30*t,-.18,.335+.075*(1-t*t)),(0,.24*t,0),.8+.06*abs(i-4))
        o=self.text('NEW RENO',.098,'red',.006);add('reno',o,(0,-.204,.40),(math.pi/2,0,0),1.35)
        for i in range(13):t=(i-6)/6;add('reno',F(.014,.014,.014,'hot',n=6),(.31*t,-.20,.445+.075*(1-t*t)),(0,0,0),1.4+.03*i)
        for x,y,w,h,c in ((-.32,.12,.20,.40,'amber'),(-.08,.24,.18,.52,'green'),(.17,.16,.19,.36,'red'),(.38,.12,.14,.28,'amber')):
            self.tower('reno',x,y,w,w*.75,h,3,step=.5)
            for k in range(2):add('reno',F(w*1.1,.011,.012,c),(x,y-w*.41,h*(.4+.32*k)),(0,r.uniform(-.05,.05),0),1.1+.12*k)
        for x,y in ((-.44,-.30),(.44,-.28),(-.12,-.40),(.18,-.38)):self.shack('reno',x,y,.7)
        # San Francisco: the bridge, the beached tanker, and roofs that turn up at the corners.
        for sx in (-.24,.24):
            for sy in (-.045,.045):self.tower('frisco',sx,-.26+sy,.030,.030,.58,4,'rust',step=.3,ruin=False)
            for k in range(1,5):add('frisco',F(.034,.115,.020,'rust'),(sx,-.26,.12*k),(0,0,0),.4+.14*k)
        for i in range(13):
            if i==7:continue
            add('frisco',F(.078,.085,.014,'rust'),(-.47+.079*i,-.26,.17-(.05 if i in (6,8) else 0)),(0,{6:.45,8:-.45}.get(i,r.uniform(-.02,.02)),0),.6+.07*i)
        for sy in (-.045,.045):
            sag=lambda x:.19+.36*((abs(x)/.24) if abs(x)<=.24 else max(0,1-(abs(x)-.24)/.26))**1.7
            for i in range(16):
                a,b=-.48+.06*i,-.42+.06*i;o,q,e=self.rod((a,-.26+sy,sag(a)),(b,-.26+sy,sag(b)),.008,'iron');add('frisco',o,q,e,1.1+.03*i)
        add('frisco',F(.44,.13,.085,'rust',1.08),(.06,.02,0),(.09,.03,.18),.5);add('frisco',F(.09,.10,.11,'plaster'),(.20,.045,.085),(.09,.03,.18),.9);add('frisco',F(.035,.035,.09,'red',n=10),(.215,.05,.19),(.09,.03,.18),1.1)
        for x,y,k in ((-.30,.20,1.),(.02,.30,1.25),(.34,.27,.9)):
            for i in range(4):add('frisco',F(.13*k*(1-.16*i),.13*k*(1-.16*i),.075*k,'plaster'),(x,y,.105*k*i),(0,0,.1),.4+.2*i);add('frisco',F(.21*k*(1-.16*i),.21*k*(1-.16*i),.034*k,'red' if i==3 else 'rust',.42),(x,y,.105*k*i+.072*k),(0,0,.1),.5+.2*i)
        for city,(x,y) in self.spots.items():
            for i in range(26 if self.k[city]>.5 else 12):
                s=r.uniform(.010,.028)*max(.55,self.k[city]);o=F(s,s*r.uniform(.5,1.4),s*.7,r.choice(('rust','iron','plaster')));self.chips.append((o,city,r.uniform(0,math.tau),r.uniform(.25,.85),r.uniform(.8,1.9),r.random(),i%2))
            for i in range(7 if self.k[city]>.5 else 5):
                o=self.thing('dust',[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[(0,1,2,3)],'dust');o.visible_shadow=False;self.dust.append((o,city,math.tau*i/(7 if self.k[city]>.5 else 5)+r.random(),r.uniform(.30,.55),r.uniform(.34,.6)))
        self.small()
    def small(self):
        """The rest of the places, each by the one thing everybody remembers of it."""
        r=self.rng;add,F=self.add,self.frustum;ring=lambda n,q,a0=0:[(q*math.cos(a0+math.tau*i/n),q*math.sin(a0+math.tau*i/n),a0+math.tau*i/n) for i in range(n)]
        def rock(c,x,y,w,h,step=0,mat='rust'):add(c,F(w,w*r.uniform(.7,1.),h,mat,r.uniform(.25,.5),n=r.choice((5,6,7)),turn=r.random()*6),(x,y,-.02),(0,0,r.random()*6),step)
        def vault(c,step=0):
            rock(c,-.22,.20,.55,.62,step);rock(c,.24,.22,.50,.50,step+.1);rock(c,0,.30,.6,.78,step+.05);add(c,F(.50,.18,.44,'iron',.9),(0,.02,0),(0,0,0),step+.3);o=self.gear(.19,11,.07,'brass');add(c,o,(.0,-.10,.23),(math.pi/2,0,0),step+.8,spin='slow');add(c,F(.12,.03,.12,'amber'),(.0,-.185,.17),(0,0,0),step+1.)
        def wall(c,n,q,h,mat,step=0,gate=0,thick=.03):
            for i,(x,y,a) in enumerate(ring(n,q,-math.pi/2)):
                if i==gate:continue
                add(c,F(thick,math.tau*q/n*1.04,h*r.uniform(.8,1.15),mat if i%4 else 'rust'),(x,y,0),(r.uniform(-.06,.06),r.uniform(-.1,.1),a),step+.05*i)
        def hut(c,x,y,w,step,mat='plaster'):add(c,F(w,w*.9,w*.62,mat,.9),(x,y,0),(0,0,r.random()),step);add(c,self.dome(w*.42,w*.30,mat,n=12,m=3),(x,y,w*.60),(0,0,0),step+.15)
        def tent(c,x,y,w,step,mat='red'):
            o=self.thing('p',[(-w,-w*.7,0),(w,-w*.7,0),(w,w*.7,0),(-w,w*.7,0),(-w,0,w*.9),(w,0,w*.9)],[(0,1,5,4),(2,3,4,5),(1,2,5),(3,0,4)],mat);add(c,o,(x,y,0),(0,0,r.random()*3),step)
        def mast(c,x,y,h,step):
            for a in range(3):o,p,e=self.rod((x+.07*math.cos(a*2.09),y+.07*math.sin(a*2.09),0),(x,y,h),.012,'rust');add(c,o,p,e,step)
            for i in range(1,5):add(c,F(.10*(1-i/5.5),.10*(1-i/5.5),.008,'iron',n=3),(x,y,h*i/5.2),(0,0,0),step+.1*i)
            add(c,F(.03,.03,.03,'red',n=8),(x,y,h),(0,0,0),step+.6)
        def dish(c,x,y,q,h,step):add(c,F(.05,.05,h,'iron',.7),(x,y,0),(0,0,0),step);add(c,F(q*.3,q*.3,q*.42,'plaster',3.3,n=16),(x,y,h),(.55,.3,0),step+.3);o,p,e=self.rod((x,y,h),(x+.15*q,y-.42*q,h+.75*q),.014,'iron');add(c,o,p,e,step+.45)
        def rows(c,n,step=0,h=(.12,.30)):
            for i in range(n):
                for y in (-.17,.20):
                    if r.random()<.85:self.tower(c,-.38+.76*i/(n-1),y+r.uniform(-.03,.03),.15,.13,r.uniform(*h),2,r.choice(('wall','plaster')),step=step+.08*i)
        vault('v13');vault('v15');vault('v101')
        wall('shady',16,.44,.15,'plaster')
        for x,y,w in ((-.18,.10,.20),(.14,.16,.23),(.20,-.12,.17),(-.10,-.16,.16)):hut('shady',x,y,w,.6)
        add('shady',F(.10,.10,.06,'plaster',n=10),(.02,-.02,0),(0,0,0),.9)
        for x,y,_ in ring(7,.30):tent('raiders',x,y,.10,.4,'rust')
        add('raiders',F(.05,.05,.05,'amber',.1,n=6),(0,0,0),(0,0,0),.9);mast('raiders',.0,.10,.45,.5)
        rock('mbase',-.20,.25,.7,.55);rock('mbase',.28,.28,.6,.42,.1);add('mbase',F(.44,.22,.20,'iron',.85),(0,.0,0),(0,0,0),.4);add('mbase',F(.20,.02,.13,'acid'),(0,-.115,0),(0,0,0),.8);wall('mbase',14,.48,.10,'iron',.3);mast('mbase',.33,-.12,.5,.6)
        add('bros',F(.40,.30,.10,'iron',.85),(0,.05,0),(0,0,0),.2);add('bros',F(.18,.14,.05,'plaster',.8),(0,.05,.10),(0,0,0),.5);add('bros',F(.12,.02,.06,'amber'),(0,-.10,.01),(0,0,0),.8);wall('bros',14,.46,.09,'iron',.1);dish('bros',.24,.24,.26,.14,.6);mast('bros',-.28,.22,.42,.5)
        for i,(x,y,a) in enumerate(ring(17,.44,-math.pi/2)):
            if i==0:continue
            for z in range(1+i%3):add('junk',F(.075,.15,.048,r.choice(('rust','iron','rust')),.86),(x,y,.05*z),(r.uniform(-.1,.1),r.uniform(-.1,.1),a+r.uniform(-.3,.3)),.05*i+.14*z)
        self.tower('junk',-.09,-.45,.06,.06,.26,2,'rust',step=.4,ruin=False);self.tower('junk',.09,-.45,.06,.06,.26,2,'rust',step=.4,ruin=False);add('junk',F(.26,.03,.06,'iron'),(0,-.45,.25),(0,.05,0),.9);self.tower('junk',-.18,.12,.22,.16,.26,2,step=.6);self.tower('junk',.18,.14,.24,.18,.36,3,step=.7);add('junk',F(.17,.02,.05,'red'),(.18,.04,.30),(0,.04,0),1.2);self.tower('junk',.02,-.14,.16,.12,.18,2,step=.8)
        for i in range(9):x,y=r.uniform(-.4,.4),r.uniform(-.38,.4);self.tower('necro',x,y,.13,.12,r.uniform(.16,.46),3,step=.1*i,yaw=r.uniform(-.4,.4))
        for x,y in ((-.1,-.05),(.25,-.28)):add('necro',F(.12,.12,.012,'acid',n=12),(x,y,.012),(0,0,0),.7)
        rows('hub',5);dish('hub',.0,.42,.2,.10,.9)
        for sx in (-1,1):
            for sy in (-1,1):o,p,e=self.rod((sx*.07,.02+sy*.07,0),(sx*.045,.02+sy*.045,.40),.012,'rust');add('hub',o,p,e,.6)
        add('hub',F(.17,.17,.12,'rust',n=14),(0,.02,.40),(.04,0,0),1.);add('hub',F(.19,.19,.07,'iron',.05,n=14),(0,.02,.52),(.04,0,0),1.1)
        add('cath',F(.34,.50,.30,'wall'),(0,.06,0),(0,0,0),.1);o=self.thing('p',[(-.17,-.25,0),(.17,-.25,0),(.17,.25,0),(-.17,.25,0),(0,-.25,.22),(0,.25,.22)],[(0,1,4),(2,3,5),(1,2,5,4),(3,0,4,5)],'iron');add('cath',o,(0,.06,.30),(0,0,0),.4)
        for x,y,h in ((-.18,-.20,.62),(.18,-.20,.70),(-.18,.30,.40),(.18,.30,.40)):self.tower('cath',x,y,.10,.10,h*.62,3,step=.3,ruin=False);add('cath',F(.12,.12,h*.55,'iron',.02),(x,y,h*.60),(r.uniform(-.05,.05),0,0),.9)
        add('cath',F(.13,.012,.13,'red',n=12),(0,-.20,.22),(0,0,0),1.1);add('cath',F(.08,.015,.13,'amber'),(0,-.20,0),(0,0,0),1.)
        for x,y,a in ring(13,.36):rock('glow',x,y,.22,r.uniform(.10,.22),.2)
        add('glow',F(.54,.54,.014,'acid',n=26),(0,0,.010),(0,0,0),.4);self.tower('glow',-.06,.05,.20,.18,.26,2,step=.6);add('glow',F(.36,.03,.03,'rust'),(.10,-.06,.34),(0,.25,.4),1.)
        # -- the second one
        for sx in (-.20,.20):add('arroyo',F(.20,.20,.34,'plaster',.86),(sx,.18,0),(0,0,0),.1);add('arroyo',F(.17,.17,.26,'plaster',.7,n=8),(sx,.17,.33),(0,0,0),.4);[add('arroyo',F(.04,.02,.03,'amber'),(sx+q,.085,.44),(0,0,0),.9) for q in (-.04,.04)]
        add('arroyo',F(.30,.16,.42,'plaster',.8),(0,.24,0),(0,0,0),.3);add('arroyo',F(.12,.02,.18,'amber'),(0,.15,0),(0,0,0),1.)
        for x,y in ((-.34,-.12),(.32,-.16),(-.08,-.34),(.14,-.30)):tent('arroyo',x,y,.10,.7,'rust')
        for x,y in ((-.3,.1),(-.05,.26),(.26,.18),(.30,-.16),(-.26,-.24)):self.shack('klam',x,y,.2,1.9)
        add('klam',F(.36,.11,.12,'iron',.6),(.03,-.06,0),(.2,.1,.5),.8);add('klam',F(.62,.03,.012,'iron'),(.03,-.06,.15),(.1,.2,1.1),1.);rows('den',4,h=(.10,.20));add('den',F(.05,.05,.07,'amber',.2,n=6),(0,0,0),(0,0,0),.8)
        for sx in (-1,1):
            for sy in (-1,1):o,p,e=self.rod((sx*.15,.10+sy*.12,0),(sx*.03,.10+sy*.03,.56),.02,'rust');add('redding',o,p,e,.2)
        add('redding',F(.18,.03,.18,'iron',n=14),(0,.10,.52),(math.pi/2,0,0),.9);rock('redding',-.30,.24,.4,.3,.1);rock('redding',.32,.26,.4,.34,.2);[self.shack('redding',x,y,.5,1.8) for x,y in ((-.3,-.18),(.28,-.2),(.0,-.32))]
        for c,x,y in (('modoc',-.12,.12),('ozark',.26,.22)):add(c,F(.30,.24,.20,'red' if 0 else 'rust'),(x,y,0),(0,0,.2),.2);add(c,F(.32,.26,.16,'iron',.25),(x,y,.20),(0,0,.2),.5)
        add('modoc',F(.12,.12,.42,'plaster',n=14),(.22,.16,0),(0,.04,0),.5);add('modoc',self.dome(.062,.06,'iron',n=12,m=3),(.22,.16,.42),(0,0,0),.8);[self.shack('modoc',x,y,.6,1.6) for x,y in ((.24,-.20),(-.26,-.22))]
        for i in range(5):k=1-.09*i+.022*i*i;add('gecko',F(.40*k,.40*k,.12,'plaster',(1-.09*(i+1)+.022*(i+1)**2)/k,n=20),(-.08,.12,.118*i),(0,0,0),.15*i)
        add('gecko',F(.28,.28,.02,'acid',n=20),(-.08,.12,.60),(0,0,0),1.1);self.tower('gecko',.28,.04,.18,.16,.26,2,step=.5);[self.shack('gecko',x,y,.6,1.6) for x,y in ((-.24,-.28),(.12,-.32))];add('gecko',F(.10,.10,.010,'acid',n=10),(.08,-.16,.012),(0,0,0),1.)
        wall('vcity',22,.46,.19,'plaster',0,0,.05)
        for x,y,w in ((-.16,.12,.24),(.16,.16,.26),(.02,-.12,.19),(.25,-.12,.15),(-.25,-.12,.15)):hut('vcity',x,y,w,.6)
        add('vcity',F(.10,.03,.17,'green'),(0,-.46,0),(0,0,0),1.2)
        rock('sierra',0,.30,.8,.5);add('sierra',F(.40,.24,.16,'iron',.9),(0,.02,0),(0,0,0),.3);add('sierra',F(.14,.02,.10,'red'),(0,-.105,0),(0,0,0),.8);dish('sierra',.28,-.08,.22,.12,.7);rock('hills',-.24,.22,.5,.42);rock('hills',.26,.26,.5,.36,.1);[self.shack('hills',x,y,.4,1.9) for x,y in ((-.16,-.08),(.16,-.02),(.02,-.28),(.32,-.24))]
        wall('ncr',20,.47,.20,'plaster',0,0,.05);[self.tower('ncr',sx*.10,-.46,.08,.08,.32,2,step=.4,ruin=False) for sx in (-1,1)];add('ncr',F(.26,.04,.07,'red'),(0,-.46,.30),(0,0,0),1.)
        for x,y,w,h in ((-.18,.14,.20,.34),(.12,.18,.26,.42),(.22,-.10,.16,.24),(-.18,-.14,.18,.20)):self.tower('ncr',x,y,w,w*.8,h,3,step=.6,ruin=False)
        o,p,e=self.rod((.12,.18,.40),(.12,.18,.72),.012,'iron');add('ncr',o,p,e,1.2);add('ncr',F(.16,.008,.09,'red'),(.205,.18,.62),(0,0,0),1.35)
        add('navarro',F(.34,.20,.14,'plaster'),(-.10,.10,0),(0,0,0),.2);add('navarro',F(.40,.24,.018,'red'),(-.10,.08,.14),(0,0,0),.4);add('navarro',F(.30,.10,.10,'iron',.6),(.22,-.16,.03),(0,0,.6),.6);[add('navarro',F(.24,.03,.010,'iron'),(.22+q,-.16+q*.5,.15),(0,0,a),.8,spin='slow') for q,a in ((-.12,.3),(.12,1.4))];mast('navarro',.30,.24,.55,.5)
        for sx in (-1,1):
            for sy in (-1,1):add('enclave',F(.08,.08,.36,'rust',n=10),(sx*.26,sy*.20,-.20),(0,0,0),.1)
        add('enclave',F(.70,.56,.07,'iron'),(0,0,.15),(0,0,0),.4);self.tower('enclave',-.18,.10,.20,.18,.26,2,'iron',step=.7,ruin=False);self.tower('enclave',.20,.12,.14,.14,.20,2,'rust',step=.8,ruin=False);[add('enclave',F(.05,.03,.03,'amber'),(-.26+.13*i,-.285,.17),(0,0,0),1.) for i in range(5)]
        for a in range(4):o,p,e=self.rod((.02+.09*math.cos(a*1.57+.8),-.08+.09*math.sin(a*1.57+.8),.22),(.02,-.08,.74),.014,'rust');add('enclave',o,p,e,.9)
        for p in self.parts:
            if p['city']=='enclave':p['at'].z-=.06
        for i in range(4):add('enclave',F(.13*(1-i/5),.13*(1-i/5),.008,'iron'),(.02,-.08,.30+.10*i),(0,0,.8),1.+.08*i)
        # -- the third
        self.tower('gnr',0,.10,.34,.22,.30,3,step=.2);mast('gnr',.02,.10,.95,.6);add('gnr',F(.24,.02,.07,'amber'),(0,-.03,.20),(0,.03,0),1.1)
        add('rivet',F(.92,.22,.16,'rust',1.1),(0,0,0),(.05,.04,.25),.1);add('rivet',F(1.0,.27,.02,'iron'),(0,0,.16),(.05,.04,.25),.4);self.tower('rivet',.16,.11,.16,.10,.30,3,'iron',step=.7,ruin=False)
        for p in self.parts[-14:]:
            if p['city']=='rivet' and p['step']>.45:p['at'].z+=.17*self.k['rivet']
        for i in range(4):add('rivet',F(.10,.05,.03,'iron',.6),(-.36+.15*i,-.10,.18),(0,0,.6),1.)
        for x,y,a in ring(5,.27,math.pi/2):add('citadel',F(.14,.40,.17,'plaster'),(x,y,0),(0,0,a),.2);add('citadel',F(.10,.30,.10,'wall'),(x*.62,y*.62,0),(0,0,a),.5)
        add('citadel',F(.03,.03,.42,'rust'),(0,0,0),(0,0,0),.8);add('citadel',F(.34,.03,.03,'rust'),(.08,0,.42),(0,.05,.5),1.)
        for i,(x,y,a) in enumerate(ring(18,.42,-math.pi/2)):
            if i:add('megaton',F(.035,.17,r.uniform(.18,.34),r.choice(('rust','iron','rust'))),(x,y,0),(r.uniform(-.1,.1),r.uniform(-.14,.14),a),.05*i)
        for i,(x,y,a) in enumerate(ring(9,.27)):self.shack('megaton',x,y,.4+.05*i,1.5)
        add('megaton',F(.09,.09,.10,'iron',.7,n=10),(0,0,.0),(0,0,0),.7);add('megaton',F(.09,.09,.09,'iron',.2,n=10),(0,0,.10),(0,.1,0),.9);add('megaton',F(.20,.20,.010,'acid',n=16),(0,0,.010),(0,0,0),.6)
        for sx in (-1,1):o,p,e=self.rod((sx*.10-.20,.26,0),(sx*.05-.20,.26,.44),.014,'rust');add('megaton',o,p,e,.9)
        add('megaton',F(.18,.18,.13,'rust',n=14),(-.20,.26,.43),(.05,.06,0),1.2)
        z=0
        for i in range(6):k=1-.06*i;add('tenpenny',F(.26*k,.26*k,.15,'wall'),(0,.08,z),(0,0,r.uniform(-.03,.03)),.2+.14*i);z+=.15
        add('tenpenny',F(.10,.10,.18,'iron',.05),(0,.08,z),(0,0,0),1.2);wall('tenpenny',16,.44,.12,'plaster',.1)
        wall('paradise',14,.44,.15,'rust',.1);add('paradise',F(.12,.12,.10,'plaster',n=10),(0,.05,0),(0,0,0),.4);add('paradise',F(.19,.17,.22,'red',.75,n=10),(0,.05,.10),(0,0,0),.6);add('paradise',self.dome(.09,.12,'plaster',n=12,m=4),(0,.05,.31),(0,0,0),.8);o,p,e=self.rod((.09,.05,.28),(.21,.03,.42),.03,'plaster');add('paradise',o,p,e,.9);[self.shack('paradise',x,y,.5,1.5) for x,y in ((-.26,.12),(.28,-.10))]
        rock('raven',-.22,.18,.6,.62);rock('raven',.22,.22,.6,.76,.1);rock('raven',.02,.34,.6,.92,.05);add('raven',F(.20,.10,.16,'iron'),(0,-.10,0),(0,0,0),.6);add('raven',F(.11,.02,.10,'red'),(0,-.155,0),(0,0,0),.9);mast('raven',.32,-.12,.45,.6)
        add('dave',F(.28,.20,.16,'plaster'),(0,.08,0),(0,0,0),.2);add('dave',F(.32,.24,.12,'rust',.3),(0,.08,.16),(0,0,0),.5);o,p,e=self.rod((.26,-.12,0),(.26,-.12,.55),.014,'iron');add('dave',o,p,e,.7);add('dave',F(.17,.008,.10,'red'),(.35,-.12,.43),(0,0,0),.9);wall('dave',12,.44,.06,'rust',.1)
        # -- the road
        for sx in (-1,1):
            for sy in (-1,1):o,p,e=self.rod((-.14+sx*.13,.06+sy*.13,0),(-.14+sx*.03,.06+sy*.03,.62),.02,'rust');add('coal',o,p,e,.2)
        o=self.gear(.10,10,.03,'iron');add('coal',o,(-.14,.04,.62),(math.pi/2,0,0),.8,spin=0.);o,p,e=self.rod((-.12,.06,.55),(.34,.16,.06),.035,'rust');add('coal',o,p,e,.9);rock('coal',.34,.20,.34,.20,.4,'iron');[self.shack('coal',x,y,.5,1.7) for x,y in ((.22,-.20),(-.28,-.26))]
        add('ozark',F(.20,.32,.20,'plaster'),(-.14,.02,0),(0,0,0),.2);add('ozark',F(.23,.35,.16,'iron',.12),(-.14,.02,.20),(0,0,0),.4);self.tower('ozark',-.14,-.17,.10,.10,.32,2,'plaster',step=.4,ruin=False);add('ozark',F(.12,.12,.30,'iron',.02),(-.14,-.17,.31),(0,.05,0),.8);[add('ozark',F(.13,.13,.30,'iron',.02,n=7),(x,y,.05),(0,0,0),.6) for x,y in ((.36,-.05),(.12,-.36),(-.38,.28),(.05,.36))]
        add('desert',F(.44,.17,.13,'iron',.95),(-.04,.06,0),(0,0,0),.2);add('desert',F(.48,.20,.016,'red'),(-.04,.06,.13),(0,0,0),.5);add('desert',F(.36,.01,.05,'amber'),(-.04,-.03,.05),(0,0,0),.8);add('desert',F(.025,.025,.52,'rust'),(.32,-.04,0),(0,.05,0),.5);add('desert',F(.24,.02,.12,'amber'),(.32,-.05,.46),(0,.1,0),.9);[add('desert',F(.03,.03,.09,'iron',n=8),(x,-.24,0),(0,0,0),.6) for x in (-.16,-.02)]
        for i in range(8):
            if i!=5:add('river',F(.125,.12,.02,'iron'),(-.44+.125*i,0,.16),(0,r.uniform(-.03,.03),0),.1*i);i%2 or add('river',F(.03,.10,.16,'rust'),(-.44+.125*i,0,0),(0,0,0),.1*i)
        rock('river',-.36,.26,.36,.42);rock('river',.38,-.24,.36,.34,.1)
        # -- the fourth
        for x,y in ((-.26,.14),(.02,.20),(.28,.12),(-.12,-.20),(.22,-.24)):self.shack('good',x,y,.3,2.)
        add('good',F(.30,.16,.17,'plaster'),(-.06,-.02,0),(0,0,0),.2);add('good',F(.30,.02,.06,'amber'),(-.06,-.11,.18),(0,0,0),.8)
        for sx in (-1,1):
            for sy in (-1,1):o,p,e=self.rod((.36+sx*.07,-.06+sy*.07,0),(.36+sx*.045,-.06+sy*.045,.34),.012,'rust');add('good',o,p,e,.5)
        add('good',F(.16,.16,.13,'rust',n=14),(.36,-.06,.34),(0,0,0),.9)
        track=[(.42*math.cos(a)*(1 if i%2 else 1),.30*math.sin(a),.16+.30*abs(math.sin(a*1.5))**1.5) for i,a in enumerate(math.tau*q/22 for q in range(23))]
        for i in range(22):
            o,p,e=self.rod(track[i],track[i+1],.018,'red');add('primm',o,p,e,.5+.05*i);o,p,e=self.rod((track[i][0],track[i][1],0),track[i],.010,'plaster');add('primm',o,p,e,.3+.05*i)
        self.tower('primm',0,0,.24,.18,.30,2,step=.2,ruin=False);add('primm',F(.20,.02,.06,'amber'),(0,-.10,.22),(0,0,0),1.)
        # Everybody's favourite dinosaur.
        green='green';add('novac',F(.17,.15,.16,'plaster',.9),(.12,.06,0),(0,0,0),.2);add('novac',F(.20,.18,.26,'iron',.7,n=8),(.12,.06,.14),(.12,0,0),.4);add('novac',F(.13,.12,.16,'iron',.8,n=8),(.12,.02,.38),(.2,0,0),.7);add('novac',F(.13,.22,.09,'iron',.8),(.12,-.06,.52),(.1,0,0),.9);add('novac',F(.10,.17,.03,'plaster',.8),(.12,-.08,.485),(.25,0,0),1.);o,p,e=self.rod((.12,.10,.14),(.14,.44,.03),.07,'iron');add('novac',o,p,e,.6);[add('novac',F(.022,.012,.022,'amber'),(.12+q,-.10,.60),(0,0,0),1.1) for q in (-.045,.045)]
        add('novac',F(.46,.13,.13,'plaster'),(-.20,.22,0),(0,0,.3),.3);add('novac',F(.13,.40,.13,'plaster'),(-.36,-.06,0),(0,0,.1),.4);add('novac',F(.24,.02,.07,'red'),(-.14,-.34,.16),(0,0,0),1.);o,p,e=self.rod((-.14,-.33,0),(-.14,-.33,.17),.02,'iron');add('novac',o,p,e,.8)
        for i in range(13):a=math.pi*(.12+.76*i/12);x,y=.46*math.cos(a),.42-.52*math.sin(a);add('hoover',F(.12,.07,.44*(.8+.2*math.sin(a)),'plaster',.75),(x,y,0),(0,0,a-math.pi/2),.09*abs(i-6))
        for x in (-.14,-.05,.05,.14):add('hoover',F(.045,.045,.56,'plaster',.8,n=8),(x,.06,0),(0,0,0),.8)
        rock('hoover',-.44,.12,.36,.56);rock('hoover',.44,.12,.36,.60,.1);add('hoover',F(.44,.24,.01,'green'),(0,-.30,.012),(0,0,0),.6)
        rock('black',0,.10,.9,.34);dish('black',-.18,.06,.30,.44,.5);dish('black',.16,.12,.34,.46,.6);mast('black',.02,.28,.85,.7)
        self.tower('helios',0,.10,.10,.10,.62,4,'iron',step=.2,ruin=False);add('helios',F(.15,.15,.10,'hot',n=12),(0,.10,.62),(0,0,0),1.1)
        for q,n in ((.26,9),(.40,14)):
            for x,y,a in ring(n,q):add('helios',F(.075,.05,.008,'iron'),(x,.10+y*.9,.05),(-.5,0,a-math.pi/2),.5+.03*n)
        for i,(x,y,a) in enumerate(ring(9,.33)):tent('fort',x,y,.095,.06*i)
        tent('fort',0,.06,.20,.6);wall('fort',18,.47,.11,'rust',.1);o,p,e=self.rod((0,.06,.16),(0,.06,.56),.014,'brass');add('fort',o,p,e,.9);add('fort',F(.15,.008,.13,'red'),(.08,.06,.42),(0,0,0),1.)
        for x in (-.24,.10):
            for i in range(5):a=math.pi*i/4;add('nellis',F(.11,.34,.02,'iron'),(x+.13*math.cos(a),.12,.13*math.sin(a)),(0,-a+math.pi/2,0),.2+.1*i)
        add('nellis',F(.52,.09,.10,'iron',.7),(.02,-.24,.03),(0,0,.2),.6);add('nellis',F(.10,.62,.02,'iron'),(.05,-.24,.10),(0,0,.2),.8);[add('nellis',F(.10,.02,.10,'red'),(-.22,-.29,.10),(0,0,.2),1.)]
    def bombs(self):
        ico=[]
        for d in (2,3):
            bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=d,radius=1);me=bpy.data.meshes.new('puff');bm.to_mesh(me);bm.free();me.materials.append(self.mat('puff'));[setattr(p,'use_smooth',True) for p in me.polygons];ico.append(me)
        r=random.Random(77);dead=dict((n,(x,y)) for n,x,y in self.said['dead'])
        def puff(me):o=bpy.data.objects.new('puff',me);self.s.collection.objects.link(o);return o
        for t0,where,size in NUKES:
            at=self.spots.get(where) or dead[where];big=t0>5;set_=[]
            for i in range(15 if big else 10):set_.append((puff(ico[big]),'cap',math.tau*i/(15 if big else 10)+r.random()*.3,r.uniform(.75,1.2)))
            for i in range(7 if big else 4):set_.append((puff(ico[big]),'top',math.tau*i/(7 if big else 4),r.uniform(.8,1.15)))
            for i in range(8 if big else 5):set_.append((puff(ico[big]),'stem',i/(8 if big else 5),r.uniform(.8,1.2)))
            for i in range(14 if big else 8):set_.append((puff(ico[0]),'skirt',math.tau*i/(14 if big else 8)+r.random()*.3,r.uniform(.7,1.3)))
            flash=puff(ico[0]);hoop=self.line([(math.cos(math.tau*i/48),math.sin(math.tau*i/48),0) for i in range(49)],.012,'hot');self.puffs.append((t0,at,size,set_,flash,hoop,-.09 if where=='enclave' else 0))
        for t0,x,y,z in SAVES:v=self.spots['vegas'];set_=[(puff(ico[1]),r.uniform(-1,1),r.uniform(-1,1),r.uniform(-1,1)) for _ in range(6)];trail=self.line([(v[0]+.05,v[1]+.08,1.2),(v[0]+x*.5,v[1]+y*.4,z*.86),(v[0]+x,v[1]+y,z)],.007,'hot');far=self.line([(v[0]+x*2.4,v[1]+y*2.5,z+2.2),(v[0]+x,v[1]+y,z)],.006,'red');self.shots.append((t0,Vector((v[0]+x,v[1]+y,z)),set_,puff(ico[0]),trail,far))
        l=bpy.data.lights.new('blast','POINT');l.color=(1,.62,.28);l.shadow_soft_size=.3;self.blast=bpy.data.objects.new('blast',l);self.s.collection.objects.link(self.blast)
    def boom(self,t):
        warm=lambda k,a=1.:(5.2*k*a,1.75*k**1.5*a,.22*k**2.2*a,1);best=0;self.blast.data.energy=0
        for t0,at,size,set_,flash,hoop,floor in self.puffs:
            q=t-t0;life=7.5 if t0>5 else 4.55-t0;on=0<=q<life
            for o in (flash,hoop):o.hide_render=not on or q>(.55 if o is flash else 1.5)
            if not on:
                for o,*_ in set_:o.hide_render=True
                continue
            up=1-math.exp(-q*1.15);h=(.18+.80*up)*size;heat=math.exp(-q*.85);thin=min(1,(life-q)/(3.3 if t0>5 else .7));shut=1 if t0>5 else thin;h*=shut;wide=(.07+.20*(1-math.exp(-q*1.5)))*size*shut;roll=q*1.6
            for o,kind,a,k in set_:
                o.hide_render=thin<.02
                if kind=='cap':x,y=at[0]+wide*math.cos(a+q*.1),at[1]+wide*math.sin(a+q*.1);p=(x,y,floor+h+.03*size*math.sin(roll+a*2));w=(.05+.105*(1-math.exp(-q*1.8)))*size*k;c=warm(heat*(.75+.25*math.sin(a*3+q)),1.2)
                elif kind=='top':p=(at[0]+wide*.45*math.cos(a),at[1]+wide*.45*math.sin(a),floor+h+.075*size);w=(.05+.12*(1-math.exp(-q*1.8)))*size*k;c=warm(heat*.8)
                elif kind=='stem':p=(at[0]+.012*size*math.sin(a*20+q),at[1],floor+h*a*.98);w=(.045+.035*abs(a-.45)+.02*min(1,q))*size*k;c=warm(heat*(.55+.5*a),1.1)
                else:d=(.08+(.34 if t0>5 else .20)*(1-math.exp(-q*1.3)))*size*shut;p=(at[0]+d*math.cos(a),at[1]+d*math.sin(a),floor+.02*size);w=(.03+(.05 if t0>5 else .075)*min(1,q))*size*k;c=warm(heat*.35)
                o.location=p;o.scale=(w*thin,)*3;o.rotation_euler=(roll*.6+a,a*2,q*.3);o.color=c
            f=max(0,1-q/.55);flash.location=(at[0],at[1],floor+.1*size);flash.scale=(.34*size*(1-f*f*.6),)*3;flash.color=(14*f,11*f,7*f,1);d=(.1+1.1*q**.6)*size;hoop.location=(at[0],at[1],.02+floor);hoop.scale=(d,d,1)
            e=math.exp(-q*2.2)*size
            if e>best:best=e;self.blast.location=(at[0],at[1],floor+.5*size);self.blast.data.energy=(60 if t0>5 else 160)*e
        for t0,at,set_,flash,trail,far in self.shots:
            q=t-t0;trail.hide_render=not -.55<q<.12;far.hide_render=not -.7<q<.0;trail.data.bevel_factor_end=max(.001,min(1,(q+.55)/.5));trail.data.bevel_factor_start=max(0,min(.99,(q+.35)/.5));far.data.bevel_factor_end=max(.001,min(1,(q+.7)/.7));far.data.bevel_factor_start=max(0,min(.99,(q+.55)/.7));flash.hide_render=not 0<=q<.3;flash.location=at;f=max(0,1-q/.3);flash.scale=(.17,)*3;flash.color=(14*f,10*f,6*f,1)
            for o,x,y,z in set_:o.hide_render=not 0<=q<2.2;w=.10*(1-math.exp(-q*4))*max(0,1-q/2.2);d=.11*(1-math.exp(-q*3));o.location=at+Vector((x*d,y*d,z*d));o.scale=(max(.0001,w),)*3;o.color=warm(math.exp(-q*1.6),1.2)
    def title(self):
        self.letters=[]
        for i,(c,x) in enumerate(zip('T4WVR',(-4.6,-2.45,.35,3.05,5.15))):
            o=self.text(c,3.1,'plaster',.16);b=self.text(c,3.1,'amber',.10);b.data.offset=.028
            self.letters.append((o,b,Vector((x-.3,-6.35,-.05)),FINALE+1.5+.28*i,self.rng.uniform(-.05,.05)))
        o=self.text('TALE OF FOUR WASTELANDS',.62,'hot',.02);o.data.space_character=1.3;self.sub=o
    def lights(self):
        for kind,at,rot,power,color,size in (('SUN',None,(math.radians(58),0,math.radians(-52)),5.2,(1,.70,.42),.05),('SUN',None,(math.radians(62),0,math.radians(128)),1.2,(.35,.85,.62),.2)):
            l=bpy.data.lights.new('l',kind);l.energy=power;l.color=color;l.angle=size;o=bpy.data.objects.new('l',l);o.rotation_euler=rot;self.s.collection.objects.link(o)
        c=bpy.data.cameras.new('c');c.lens=38;c.clip_start=.02;c.dof.use_dof=True;c.dof.aperture_fstop=.55;self.cam=bpy.data.objects.new('c',c);self.s.collection.objects.link(self.cam);self.s.camera=self.cam
    # -- the clock
    def up(self,city,t,wait):
        """How far a piece is out of the ground, and how far it has fallen apart."""
        a,b=TIMES[city];t=t;grow=lambda k:0 if k<=0 else 1 if k>=1 else 1+(1.9*(k-1)**3+.9*(k-1)**2)
        if t<b:return grow((t-a-wait*.95)/.62),0.
        if t<FINALE:return 1.,max(0,(t-b-wait*.18)/.95)
        return grow((t-FINALE-.1-wait*.8)/.7),0.
    def pose(self,t):
        for p in self.parts:
            up,down=self.up(p['city'],t,p['step']+.0);k=max(0,down-.25*p['late']);n=p['k'];o=p['o'];q=p['at'].copy();e=p['rot'].copy();shake=(1-abs(2*min(1,up)-1))*.05
            idle=.009*math.sin(t*5.1+p['seed'])*(1 if up>=1 else 0)*(.4+p['at'].z/n*1.6);q.z-=(1-up)*p['drop'];q.x+=n*shake*.25*math.sin(t*61+p['seed']);e.y+=idle+shake*math.sin(t*47+p['seed']*3);e.x+=shake*.7*math.sin(t*53+p['seed'])
            if k>0:
                f=min(1.6,k);e.x+=p['lean']*f*f*.9;e.y+=p['roll']*f*f;q.x+=p['roll']*.22*f*(.3*n+q.z);q.y-=p['lean']*.16*f*(.3*n+q.z);q.z-=1.25*f*f*(.5*n+p['at'].z)+.25*n*max(0,f-.7)
            if p['spin'] is not None:e.rotate_axis('Z',(p['spin'] if p['spin']!='slow' else 0)+t*(1.7 if p['spin']!='slow' else .5))
            o.location=q;o.rotation_euler=e;o.hide_render=up<=0 or k>1.55
        for o,city,k in self.gears:
            a,b=TIMES[city];w=0
            for x0,x1 in ((a-.3,a+2.6),(b,b+1.3),(FINALE,FINALE+2.8)):w+=max(0,min(t,x1)-x0)
            o.rotation_euler=(0,0,k*w*.9+.02*math.sin(t*9)*k)
        for o,city,a,far,v,late,which in self.chips:
            t0=TIMES[city][which]+.35+late*(1.5 if not which else .4);s=t-t0;x,y=self.spots[city];n=max(.55,self.k[city]);z=(v*s-2.6*s*s)*n;far*=n;o.hide_render=not (0<s<1.4 and z>-.02);o.location=(x+math.cos(a)*far*(.35+s*.6),y+math.sin(a)*far*(.35+s*.6),z);o.rotation_euler=(s*9+a,s*7,a)
        for o,city,a,far,size in self.dust:
            best=0;age=0;n=self.k[city];far*=n;size*=n
            for t0,long,amount in ((TIMES[city][0]+.2,2.6,.55),(TIMES[city][1]+.25,2.4,1.),(FINALE+.2,2.4,.35)):
                s=(t-t0)/long
                if 0<s<1:best=amount*min(1,s*5)*(1-s)**1.2;age=s
            x,y=self.spots[city];o.hide_render=best<.004;o.color=(1,1,1,min(1,best*1.5));o.location=(x+math.cos(a)*far*(.6+age*.7),y+math.sin(a)*far*(.6+age*.7),.05*n+age*.22*n);o.scale=(size*(.7+age*1.1),)*3;o.rotation_euler=self.cam.rotation_euler
        for o,b,at,t0,lean in self.letters:
            k=max(0,min(1,(t-t0)/.75));u=1+(1.9*(k-1)**3+.9*(k-1)**2);s=(1-abs(2*k-1))*.02*math.sin(t*50)
            for q,dy in ((o,0),(b,.03)):q.location=at+Vector((0,dy,(u-1)*3.4));q.rotation_euler=(math.pi/2+s,lean*(1-k)+.004*math.sin(t*4+at.x),lean*.25);q.hide_render=k<=0
        for o,city in self.names:
            a,b=TIMES[city];o.hide_render=not (a+.35<t<min(b+.6,FINALE-.2))
        for i,o in enumerate(self.big):o.hide_render=t<FINALE+2.6+.12*i
        self.boom(t)
        k=smooth((t-FINALE-3.3)/.8);self.sub.location=(.0,-7.35-.2*(1-k),-.06+.03*k);self.sub.rotation_euler=(math.radians(24)*k,0,0);self.sub.hide_render=k<=0
        for o,a,b in self.roads:o.data.bevel_factor_end=max(.0001,min(1,(t-a)/(b-a)));o.hide_render=t<a
        i=max(0,min(len(VIEWS)-2,next((n for n in range(len(VIEWS)-1) if VIEWS[n+1][0]>t),len(VIEWS)-2)))
        def at(n):
            _,w,z,d,az,el=VIEWS[max(0,min(len(VIEWS)-1,n))];x,y=self.spots[w] if isinstance(w,str) else w;return Vector((x,y,z,)),d,az,el
        T=lambda n:VIEWS[max(0,min(len(VIEWS)-1,n))][0]
        def curve(get):
            """Hermite through the stops with slopes from both neighbours, flat where it would overshoot."""
            p=[get(at(i+n)) for n in (-1,0,1,2)];x=[T(i+n) for n in (-1,0,1,2)];h=x[2]-x[1];u=max(0,min(1,(t-x[1])/h));s=(p[2]-p[1])/h;l=(p[1]-p[0])/(x[1]-x[0]) if x[1]>x[0] else 0;r=(p[3]-p[2])/(x[3]-x[2]) if x[3]>x[2] else 0
            m0=0 if l*s<=0 else 2*l*s/(l+s);m1=0 if r*s<=0 else 2*r*s/(r+s);return p[1]*(2*u**3-3*u*u+1)+h*m0*(u**3-2*u*u+u)+p[2]*(3*u*u-2*u**3)+h*m1*(u**3-u*u)
        look=Vector([curve(lambda v,k=k:v[0][k]) for k in range(3)]);far,az,el=(curve(lambda v,k=k:v[k]) for k in (1,2,3));hop=0
        j=VIEWS[i+1]
        if VIEWS[i][1]!=j[1] and isinstance(j[1],str):u=(t-VIEWS[i][0])/(j[0]-VIEWS[i][0]);hop=math.sin(math.pi*u)**2*.35*(at(i+1)[0]-at(i)[0]).length**.6
        az,el=math.radians(az),math.radians(el);far+=hop;self.cam.location=look+Vector((math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el)))*far+Vector((.006*math.sin(t*2.3),.005*math.sin(t*1.7),.004*math.sin(t*2.9)));self.cam.rotation_euler=(look-self.cam.location).to_track_quat('-Z','Y').to_euler();self.cam.data.dof.focus_distance=far;self.cam.data.dof.aperture_fstop=2.8

def main():
    said,out,first,last,*w=sys.argv[sys.argv.index('--')+1:];st=Stage(json.loads(Path(said).read_text()));st.lights();st.ground();st.cities();st.bombs();st.title();s=st.s;w=int(w[0]) if w else 1920
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=w,w*9//16,100;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96;step=1
    frames=[int(f) for f in first.split(',')] if ',' in first else range(int(first),int(last))
    print('pieces',len(st.parts),flush=True)
    for f in frames:
        p=Path(out)/f'{f:05}.jpg'
        if p.is_file():continue
        st.pose(f/FPS);s.render.filepath=str(p);bpy.ops.render.render(write_still=True)
main()
