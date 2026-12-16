"""Original Shattered America terrain and route kit for the new animated trailer."""
from __future__ import annotations
from functools import lru_cache
from math import sin, cos, pi, exp, atan2, sqrt, floor
from pathlib import Path
from random import Random
from mathutils import Vector
from mathutils.noise import noise_vector, noise
import bpy
from crossing_rig import new_mesh, asset_instance, empty

TAU=2*pi
RNG=Random(220839)
ROAD_Z=.058


def clamp(x):
    return max(0.,min(1.,x))


def smooth(x):
    t=clamp(x);return t*t*(3-2*t)


def mix(a,b,f):
    return a+(b-a)*f


def mat(name, color0, color1=None, scale=4., bump=.10, metal=0., rough=.8, shader_attr=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True;m.diffuse_color=(*color0,1)
    n=m.node_tree.nodes;l=m.node_tree.links;b=n["Principled BSDF"]
    b.inputs["Roughness"].default_value=rough
    b.inputs["Metallic"].default_value=metal
    tex=n.new("ShaderNodeTexNoise");tex.inputs["Scale"].default_value=scale
    tex.inputs["Detail"].default_value=3.1;tex.inputs["Roughness"].default_value=.76
    coords=n.new("ShaderNodeTexCoord")
    l.new(coords.outputs["Object"],tex.inputs["Vector"])
    if shader_attr:
        at=n.new("ShaderNodeAttribute");at.attribute_name="geography"
        blend=n.new("ShaderNodeMixRGB");blend.blend_type="MULTIPLY";blend.inputs[0].default_value=.48
        l.new(at.outputs["Color"],blend.inputs[1]);l.new(tex.outputs["Color"],blend.inputs[2])
        coarse=n.new("ShaderNodeTexNoise");coarse.inputs["Scale"].default_value=.38
        coarse.inputs["Detail"].default_value=5.;coarse.inputs["Roughness"].default_value=.71
        l.new(coords.outputs["Object"],coarse.inputs["Vector"])
        palette_noise=n.new("ShaderNodeValToRGB")
        palette_noise.color_ramp.elements[0].position=.18
        palette_noise.color_ramp.elements[0].color=(.17,.13,.10,1)
        palette_noise.color_ramp.elements[1].position=.86
        palette_noise.color_ramp.elements[1].color=(.94,.81,.66,1)
        l.new(coarse.outputs["Fac"],palette_noise.inputs[0])
        mottling=n.new("ShaderNodeMixRGB");mottling.blend_type="MULTIPLY";mottling.inputs[0].default_value=.72
        l.new(blend.outputs[0],mottling.inputs[1]);l.new(palette_noise.outputs[0],mottling.inputs[2]);l.new(mottling.outputs[0],b.inputs["Base Color"])
    elif color1:
        ramp=n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position=.17;ramp.color_ramp.elements[0].color=(*color0,1)
        ramp.color_ramp.elements[1].position=.84;ramp.color_ramp.elements[1].color=(*color1,1)
        l.new(tex.outputs["Fac"],ramp.inputs[0]);l.new(ramp.outputs[0],b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value=(*color0,1)
    if bump:
        q=n.new("ShaderNodeBump")
        q.inputs["Strength"].default_value=bump;q.inputs["Distance"].default_value=.08
        l.new(tex.outputs["Fac"],q.inputs["Height"]);l.new(q.outputs[0],b.inputs["Normal"])
    return m


def palette():
    return {
        'terrain':mat("Dirt strata / blending west through east",(.36,.25,.10),scale=4,bump=.26,shader_attr=True),
        'road':mat("Exposed aggregate & old tyre lanes",(.019,.022,.022),(.106,.101,.091),46,.39,rough=.88),
        'road_worn':mat("Open-edged brittle patch / buried cinder",(.036,.030,.023),(.143,.121,.086),31,.29),
        'gravel':mat("Dirt and spill-stone shoulder",(.068,.049,.032),(.198,.148,.086),29,.36),
        'ivory':mat("Faded curb and mile markings",(.235,.232,.196),(.582,.573,.485),29,.03),
        'gold':mat("Chipped highway yellow",(.181,.097,.026),(.65,.397,.111),19,.08),
        'pitch':mat("Alligator cracks and sealing tar",(.017,.015,.012),(.032,.029,.023),15,.05),
        'steel':mat("Galvanized, mostly oxidized",(.049,.072,.072),(.22,.24,.207),24,.25,.48,.55),
        'rust':mat("Sun-baked steel and iron oxide",(.078,.028,.013),(.349,.104,.044),13,.32,.38,.58),
        'pine1':mat("Evergreen / waxy needles",(.027,.063,.035),(.078,.157,.072),9,.11),
        'pine2':mat("Evergreen / moss and new antler",(.042,.066,.028),(.15,.185,.060),13,.11),
        'bark':mat("Sheared deadwood / bark",(.052,.027,.015),(.161,.095,.049),13,.25),
        'leaf':mat("Shore grass and brush",(.088,.105,.045),(.27,.238,.095),10,.23),
        'concrete':mat("Exposed soot-streaked concrete",(.103,.103,.080),(.38,.373,.319),8,.25),
        'water':mat("Runoff through the low country",(.018,.051,.041),(.085,.131,.107),3,.17,.43,.19),
        'enamel':mat("Patched detour enamel",(.09,.093,.045),(.232,.222,.111),8,.15,.14,.51),
        'canvas':mat("Road-worn harness canvas",(.071,.093,.070),(.22,.247,.168),24,.20),
        'skin':mat("Cinematic driver / skin",(.235,.102,.058),(.339,.168,.091),17,.07),
        'leather':mat("Road-worn leather",(.027,.020,.019),(.093,.056,.036),24,.13),
        'sandbag':mat("Flood works sand bags",(.278,.197,.106),(.429,.332,.202),25,.25),
        'red':mat("Rust-red brake lens",(.24,.024,.016),(.55,.061,.046),15,.04,.14,.34)
    }


def center(y):
    return 22*sin((y-112)/133)+6.4*sin((y+36)/53)+39*exp(-((y-490)/118)**2)-36*exp(-((y-742)/96)**2)


def grade_height(y):
    return 3.4*sin(y/94)+.85*sin(y/35)+22*exp(-((y-392)/139)**2)+10*exp(-((y-1075)/163)**2)


def road_height(x,y):
    return grade_height(y)+ROAD_Z


def creek(x,y):
    offs=x-center(693)
    return y - (693 + .145*offs + 13*sin(offs/39) + 6*sin(offs/21))


def water_level(x):
    return grade_height(693)-2.7+.003*(x-center(693))


def water_width(x):
    offset=x-center(693)
    return 5.1+1.9*sin(offset/13)+1.1*sin(offset/6.8)


LAYBYS=(("parked_coupe",47.,-10.4,.14,2.17,4.52),("flatbed",798.1,23.4,-.42,3.01,6.21))


def ground(x,y):
    of=x-center(y);away=abs(of)
    n=noise(Vector((x*.012,y*.012,9.732)),noise_basis="PERLIN_ORIGINAL")
    n2=noise(Vector((x*.026,y*.024,31.26)),noise_basis="PERLIN_ORIGINAL")
    n3=noise(Vector((x*.006,y*.006,14.9)),noise_basis="PERLIN_ORIGINAL")
    rough=n*12+n2*5
    west=1-smooth((y-215)/185)
    pine=smooth((y-122)/183)*(1-smooth((y-430)/255))
    valley=smooth((y-430)/185)*(1-smooth((y-843)/160))
    east=smooth((y-810)/260)
    westfold=65*exp(-((away-(105+32*sin(y/75)))/68)**2)
    westmass=westfold*(.52+.48*sin(y/59+x*.014)**2)+max(0,n3)*86
    pincut=(.68+.55*sin(y*.010-x*.012)**2)*41+max(0,n3)*74
    valleyfloor=-17*exp(-((away-54)/128)**2)+35*max(0,n3)+10*sin(x*.015-y*.024)**2
    eastfold=15*max(0,n3)+3.8*sin(x*.014-y*.010)**2
    cut=abs(noise(Vector((x*.022,y*.011,19.18)),noise_basis="PERLIN_ORIGINAL"))
    ledges=max(0.,cut-.18)**1.3*(33+12*sin(y/54))
    material=west*(westmass+ledges)+pine*(pincut+ledges*.55)+valley*valleyfloor+east*eastfold
    verge=smooth((away-6.9)/20)*rough*.48
    natural=grade_height(y)-.12+verge+(rough+material)*smooth((away-6.7)/64)
    dist=abs(creek(x,y));w=water_width(x)
    if dist<w+7.3 and 540<y<813:
        amount=smooth((w+7.3-dist)/7.3)
        bed=water_level(x)+.465*(dist-w)+n2*.24
        natural=mix(natural,bed,amount)
    for key,yp,off,yaw,w,l in LAYBYS:
        if abs(y-yp)>l+4 or away<6.22:
            continue
        xx,yy=x-(center(yp)+off),y-yp
        ax=cos(yaw)*xx+sin(yaw)*yy;along=cos(yaw)*yy-sin(yaw)*xx
        v=max(abs(ax)-w,abs(along)-l,0.)
        if v<3.8:
            level=grade_height(yp)-.15
            natural=mix(level,natural,smooth(v/3.8))
    return natural


def point(y,o=0,z=0,road=False):
    x=center(y)+o
    return Vector((x,y,(road_height(x,y) if road else ground(x,y))+z))


def world_terrain(m):
    # Stagger lateral resolution: sub-metre through ditch/apron, multi-metre at ridge.
    xs=sorted(set(list(range(-640,-24,5))+list(range(25,641,5))
                  +[-23,-19,-16,-13,-10,-8,-6.5,-5,0,5,6.5,8,10,13,16,19,23]))
    ys=list(range(-240,1656,5))
    vs=[(center(y)+x,y,ground(center(y)+x,y)) for y in ys for x in xs]
    n=len(xs)
    fs=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ys)-1) for i in range(n-1)]
    obj=new_mesh("ONE CONTINENT / terrain from sorted road offsets",vs,fs,m)
    c=obj.data.color_attributes.new(name="geography",type="FLOAT_COLOR",domain="POINT")
    for i,(x,y,z) in enumerate(vs):
        t=noise(Vector((x*.047,y*.047,85.438)),noise_basis="PERLIN_ORIGINAL")
        u=noise(Vector((x*.017,y*.017,20.438)),noise_basis="PERLIN_ORIGINAL")
        a=clamp(smooth((y-129)/250)+.216*u);b=clamp(smooth((y-458)/250)+.29*u);d=clamp(smooth((y-783)/238)+.404*u)
        r=[mix(.42,.057,a),mix(.13,.149,a),mix(.043,.043,a)]
        r=[mix(v,k,b) for v,k in zip(r,(.201,.147,.061))]
        r=[mix(v,k,d) for v,k in zip(r,(.15,.138,.095))]
        stripes=.78+.25*sin((z+x*.11+y*.044)*.86+u*3.4)
        if y<376:
            r=[v*mix(1,stripes,.46*(1-a)) for v in r]
        dry=smooth((abs(x-center(y))-5.2)/13)
        r=[mix(k,v,dry)*(.70+.48*clamp(t+.47)) for k,v in zip((.177,.118,.058),r)]
        c.data[i].color=(*r,1)
    for p in obj.data.polygons:p.use_smooth=True
    return obj


class Batch:
    def __init__(self, name, material):
        self.name,self.material=name,material
        self.v=[];self.f=[]
    def mesh(self,vs,fs):
        a=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(a+i for i in f) for f in fs)
    def ribbon(self, coords):
        self.mesh([v for pair in coords for v in pair],[(2*j,2*j+1,2*j+3,2*j+2) for j in range(len(coords)-1)])
    def tube(self,a,b,r0,r1=None,n=7):
        a,b=Vector(a),Vector(b)
        if (b-a).length<.001:
            return
        basis=(b-a).to_track_quat("Z","Y")
        r1=r0 if r1 is None else r1
        v=[p+basis@Vector((cos(TAU*i/n)*r,sin(TAU*i/n)*r,0))
           for p,r in ((a,r0),(b,r1)) for i in range(n)]
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        f += [tuple(reversed(range(n))),tuple(range(n,2*n))]
        self.mesh(v,f)
    def box(self, center_, size, yaw=0):
        pos=Vector(center_)
        x,y,z=[v*.5 for v in size]
        verts=[(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
        c,s=cos(yaw),sin(yaw)
        self.mesh([pos+Vector((c*a-s*b,s*a+c*b,d)) for a,b,d in verts],
                  [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)])
    def object(self, col=None, smooth_shade=False):
        o=new_mesh(self.name,self.v,self.f,self.material,col)
        if smooth_shade:
            for p in o.data.polygons:p.use_smooth=True
        return o


def highways(m):
    def ribbon_span(batch,a,b,xl,xr,z,step=1):
        count=int((b-a)/step+1)
        batch.ribbon([(point(y,xl,z,True),point(y,xr,z,True)) for y in (a+(b-a)*j/count for j in range(count+1))])
    deck=Batch("Asphalt route / cross-continental",m["road"])
    gravel=Batch("Shoulder spread under crumbled west and east margins",m["gravel"])
    yellow=Batch("Brittle painted center markings",m["gold"])
    white=Batch("Variable worn edge marking",m["ivory"])
    cracks=Batch("Variable tar fractures, main travelled mileage",m["pitch"])
    divot=Batch("Frost damaged sections and repair mix",m["road_worn"])
    gravel.ribbon([(point(y,-6.8,-.04,True),point(y,6.8,-.04,True)) for y in range(-180,1470)])
    half=lambda y:4.11+.15*sin(y/17)+.075*sin(y/.82)
    deck.ribbon([(point(y,-half(y),0,True),point(y,half(y),0,True)) for y in range(-180,1470)])
    for s in (-1,1):
        for y in range(-155,1440,13):
            if RNG.random() < .21:continue
            x=s*(3.69+.10*sin(y/17))
            ribbon_span(white,y,y+RNG.uniform(8,12.6),x-.052,x+.052,.003)
        for y in range(-140,1438,7):
            x=s*(3.2+RNG.random()*.76)
            w=RNG.uniform(.11,.91)
            length=RNG.uniform(.35,2.95)
            coords=[]
            for j in range(5):
                yy=y+length*j/4
                xx=x+RNG.uniform(-.13,.13)
                ww=max(.02,w*sin(pi*j/4))
                coords.append((point(yy,xx-ww*.5,.004,True),point(yy,xx+ww*.5,.004,True)))
            divot.ribbon(coords)
    for y in range(-164,1450,10):
        if RNG.random()<.14:continue
        for s in (-.105,.105):
            ribbon_span(yellow,y,y+RNG.uniform(3.2,4.9),s-.037,s+.037,.006)
    for i in range(900):
        y=RNG.uniform(-85,1360);x=RNG.uniform(-3.96,3.96)
        if i%11==0:length=RNG.uniform(1.7,4.2)
        else:length=RNG.uniform(.14,1.16)
        width=RNG.uniform(.009,.027); orient=RNG.uniform(-pi,pi)
        coords=[]
        for j in range(6):
            yy=y+cos(orient)*length*j/5
            xx=x+sin(orient)*length*j/5+(0.05*RNG.uniform(-1,1) if j else 0)
            if abs(xx)>4.09:break
            coords.append((point(yy,xx-width,.008,True),point(yy,xx+width,.008,True)))
        if len(coords)>1:cracks.ribbon(coords)
    for q in (gravel,deck,divot,white,yellow,cracks):q.object()


def signboard(name, y, offset, label, secondary, m, yaw=0.):
    p=point(y,offset)
    c,s=cos(yaw),sin(yaw)
    def local(x,yy,z):return p+Vector((c*x-s*yy,s*x+c*yy,z))
    metal=Batch(name+" / bolts and footings",m["steel"])
    board=Batch(name+" / reclaimed highway enamel",m["enamel"])
    marks=Batch(name+" / pale border",m["ivory"])
    metal.box(local(0,0,.12),(2.95,.38,.26),yaw)
    for x in (-1.25,1.25):
        metal.box(local(x,0,1.48),(.14,.17,2.96),yaw)
        for z in (1.96,2.93):
            metal.tube(local(x,-.125,z),local(x,-.080,z),.037,n=7)
    board.box(local(0,0,2.43),(3.32,.09,1.2),yaw)
    for x in (-1.571,1.571):marks.box(local(x,-.055,2.43),(.025,.018,1.08),yaw)
    for zz in (1.90,2.96):marks.box(local(0,-.055,zz),(3.16,.018,.023),yaw)
    for b in (metal,board,marks):b.object()
    for words,size,z in ((label,.30,2.64),(secondary,.213,2.20)):
        d=bpy.data.curves.new(words,"FONT");d.body=words;d.align_x="CENTER";d.align_y="CENTER";d.size=size
        d.extrude=.001;d.materials.append(m["ivory"])
        o=bpy.data.objects.new(words,d);bpy.context.scene.collection.objects.link(o)
        o.location=local(0,-.065,z);o.rotation_euler=(pi/2,0,yaw)


def build_pine(index,rng,m):
    c=bpy.data.collections.new("ORIGINAL CONIFER / "+str(index+1))
    trunk=Batch("Whorled aromatic trunk and branches",m["bark"])
    color=m["pine1" if index%2==0 else "pine2"]
    needles=Batch("Needle fronds / irregular radial and drooping mass",color)
    h=rng.uniform(9.,16.2);lean=rng.uniform(-.47,.51)
    for j in range(10):
        b0=j/10;b1=(j+1)/10
        trunk.tube((lean*b0,0,h*b0),(lean*b1,0,h*b1),.28*(1-b0)**.85,.28*(1-b1)**.85+.01,7)
    for j in range(8):
        alt=(j+3)/11.
        for k in range(rng.randint(4,7)):
            a=k*TAU/6+rng.uniform(-.36,.36)+j*.96
            length=h*(1-alt)**.77*rng.uniform(.14,.29)
            start=Vector((lean*alt,0,h*alt))
            d=Vector((cos(a),sin(a),0))
            tip=start+d*length+Vector((0,0,rng.uniform(-.69,.14)))
            trunk.tube(start,tip,.073*(1-alt)+.022,.013,5)
            for segment in range(1,5):
                p=start.lerp(tip,segment/4)
                width=(.64-.075*segment)*length
                for n in range(4):
                    aa=a+TAU*n/4+rng.uniform(-.18,.18)
                    shift=Vector((cos(aa),sin(aa),0))*width*.5
                    z=rng.uniform(.29,.78)*(1.-segment/6)
                    v=[p-d*.25,p+shift+Vector((0,0,-.17)),p+d*.61+Vector((0,0,-.22)),
                       p-shift+Vector((0,0,-.19)),p+Vector((0,0,z))]
                    needles.mesh(v,[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)])
    trunk.object(c,True)
    needles.object(c)
    return c


def landscape_flora(m):
    pines=[build_pine(i,Random(11937+i*127),m) for i in range(6)]
    grass=Batch("Hand-dressed shoulder grasses and smoke-dried clumps",m["leaf"])
    for j in range(1720):
        y=RNG.uniform(91,1235)
        x=center(y)+RNG.choice((-1,1))*RNG.uniform(8.3,214)
        a=(.72 if 189<y<525 else .29 if 780<y<1072 else .14)
        if RNG.random()>a or (592<y<752 and abs(x-center(y)) <22) or (y>1030 and abs(x-center(y)) <28):continue
        if 540<y<813 and abs(creek(x,y)) <water_width(x)+5.9:continue
        o=empty("Forest stand / placed to grade");o.instance_type="COLLECTION";o.instance_collection=RNG.choice(pines)
        f=RNG.uniform(.39,1.48)
        o.scale=(f,f,f*RNG.uniform(.89,1.2));o.location=(x,y,ground(x,y)-.16);o.rotation_euler[2]=RNG.uniform(0,TAU)
    for j in range(6900):
        y=RNG.uniform(-68,1280)
        ofs=RNG.choice((-1.,1.))*RNG.uniform(5.33,42.);x=center(y)+ofs
        if 592<y<744 and abs(ofs)<10:continue
        z=ground(x,y)
        count=RNG.randrange(4,10)
        h=RNG.uniform(.11,.50)*(1 if y>235 else .63)
        for i in range(count):
            a=RNG.uniform(0,TAU);u,v=cos(a),sin(a);r=RNG.uniform(.02,.11)
            px,py=x+RNG.uniform(-.12,.12),y+RNG.uniform(-.12,.12)
            v0=Vector((px-v*r,py+u*r,z-.02));v1=Vector((px+v*r,py-u*r,z-.02))
            top=Vector((px+u*h*.78,py+v*h*.78,z+h*RNG.uniform(.48,1.4)))
            grass.mesh((v0,v1,(v0+top)*.5+Vector((0,0,h*.06)),top),( (0,1,2),(1,3,2) ))
    grass.object()
    for j in range(87):
        y=RNG.uniform(-36,339);x=RNG.choice((-1,1))*RNG.uniform(7.4,62)
        asset_instance("agave","Native Mojave succulent",point(y,x,-.02),RNG.uniform(0,TAU),RNG.uniform(.82,3.04))
    for j in range(64):
        y=RNG.uniform(-95,343);x=RNG.choice((-1,1))*RNG.uniform(12.9,144)
        if 45<y<118 and x>0 and x<34:continue
        key=RNG.choice(("canyon_a","canyon_b","rubble_west"))
        q=RNG.uniform(.38,3.4)*(.83+abs(x)/125)
        asset_instance(key,"Mojave exposed canyon formation",point(y,x,-.85-1.59*q),RNG.uniform(0,TAU),(q,q,q*RNG.uniform(.78,1.61)))
    for j in range(26):
        y=RNG.uniform(276,633);x=RNG.choice((-1,1))*RNG.uniform(10,94)
        key=RNG.choice(("canyon_a","canyon_b","rubble_west"))
        q=RNG.uniform(.38,1.7)*(.83+abs(x)/145)
        asset_instance(key,"Shared geology at changing treeline",point(y,x,-.78-q*.93),RNG.uniform(0,TAU),(q,q,q*.92))
    for j in range(176):
        y=RNG.choice((RNG.uniform(-14,130),RNG.uniform(198,348),RNG.uniform(650,817)))
        x=RNG.choice((-1,1))*RNG.uniform(6.12,34)
        q=RNG.uniform(.135,.47)
        asset_instance(RNG.choice(("canyon_a","canyon_b","rubble_west")),"Fractured shoulder shale",point(y,x,-q*.91),RNG.uniform(0,TAU),(q,q,q*.64))


def landmarks(m):
    # Genuine regional kits stay at their respective ends; the connector structures are original.
    asset_instance("goodsprings","GOODSPrings original sign",point(36,6.8,-.02),0.06,1.11)
    asset_instance("i15","I-15 original route shield",point(89,-6.8,-.02),.04,1.08)
    asset_instance("gasstop","Goodsprings original gas station",point(63,-28.4,-.87),-.12,1.0)
    asset_instance("primm","Primm original highway sign",point(140,8.3,-.02),pi/2-.12,1.)
    asset_instance("springvale","Springvale Elementary original blade",point(1018,7.55,2.16),pi/2,1.41)
    panel=Batch("Springvale painted weather board",m["concrete"])
    panel.box(point(1018,7.55,2.68)+Vector((0,.077,0)),(3.83,.095,1.16))
    panel.object()
    post=Batch("Recovered sign arms / Springvale",m["rust"])
    for a in (-1.,1.):
        post.tube(point(1018,7.55)+Vector((a*1.5,0,0)),point(1018,7.55)+Vector((a*1.5,0,2.75)),.083,.063)
    post.object()
    asset_instance("dc_capitol","Capital skyline / worn dome original asset",(114,1318,-5.5),-.22,.74)
    asset_instance("dc_monument","Capital skyline / original Washington Monument",(7,1374,-6.),0.,.59)
    asset_instance("dc_brick","Capitol Post / original Capital Wasteland building",point(1120,-29.5,-2.92),.44,.78)
    asset_instance("dc_gnr","Native Washington rubble frontage",point(1232,120,-8.7),.12,.63)
    asset_instance("dc_angles","Walled Pennsylvania avenue / native profile",point(1251,50,-5.2),-.92,.93)
    asset_instance("dc_ruin","Dark industrial collapse",point(1195,-69,-3.6),.59,1.30)
    asset_instance("dc_row","Severed urban frontage",point(1184,37.0,-2.2),.14,1.00)
    asset_instance("dc_center","Foreground stone corner building",point(1083,-33,-3.9),-.34,.72)
    asset_instance("dc_row","Weathered looking toward Capitol district",point(1236,64.0,-6.8),.31,.90)
    for j in range(12):
        y=RNG.uniform(918,1207);x=RNG.choice((-1,1))*RNG.uniform(23,94)
        asset_instance("dc_house","Capital approach & Springvale ruin",point(y,x,-1.01),RNG.choice((0.,pi,.5*pi))+.16*RNG.uniform(-1,1),RNG.uniform(.83,1.2))
    for j in range(43):
        y=RNG.uniform(915,1270);x=RNG.choice((-1,1))*RNG.uniform(6.6,87)
        q=RNG.uniform(.34,1.12)
        asset_instance(RNG.choice(("dc_chunk","dc_rubble")),"Capital masonry collapse",point(y,x,-.38),RNG.uniform(0,TAU),(q,q,q*.73))
    for j,y in enumerate((196,406,601,837)):
        signboard("Original route semaphore #"+str(j+1),y,5.95,
                  ("CISTERN WELLS","HIGH COUNTRY","RIVER CROSSING","CAPITAL ROAD")[j],
                  ("FREIGHT BYPASS","CHAIN UP AHEAD","SERVICE TRACK","NIGHT ACCESS")[j],m,-.19)
    signboard("Original Springvale / eastern gate",1108,-6.6,"CAPITAL WASTELAND","SPRINGVALE / EAST",m,.12)
    signboard("Road detour boarded out",783,14.1,"ROAD OUT","MAIN ROUTE  <—",m,-.30)
    lots=Batch("Road dust in the scavenger stopping bays",m["road_worn"])
    pad_rng=Random(3308)
    for key,y,offset,yaw,w,l in LAYBYS:
        a=point(y,offset)
        z=grade_height(y)-.15
        edges=[(0,0),(w*.70,-l*.92),(w,-l*.41),(w*1.12,l*.48),(w*.66,l),
            (-w*.63,l*.98),(-w*1.06,l*.40),(-w,-l*.44),(-w*.52,-l)]
        pts=[]
        for j,(dx,dy) in enumerate(edges):
            xx=a.x+cos(yaw)*dx-sin(yaw)*dy
            yy=a.y+sin(yaw)*dx+cos(yaw)*dy
            pts.append((xx,yy,ground(xx,yy)+.014+pad_rng.uniform(.002,.006)))
        lots.mesh(pts,((0,i,1+i%(len(pts)-1)) for i in range(1,len(pts))))
        asset_instance(key, "Recovered " + key, (a.x,a.y,z+.015),yaw,1.)
    lots.object()


def roadside(m):
    wood=Batch("Old telegraph stock, cribs and stream fencing",m["bark"])
    rust=Batch("Bridge cross bracing / shotgun splice rails",m["rust"])
    iron=Batch("Exposed electric wire and salvaged rail",m["steel"])
    concrete=Batch("Abutments, broken traffic walls and safety blocks",m["concrete"])
    sand=Batch("Stacked flood bags and abandoned weather steps",m["sandbag"])
    water=Batch("River below the old span",m["water"])
    detour=Batch("Cutaway track beyond break",m["gravel"])
    for s in (-1,1):
        for y in range(682,708,2):
            a=point(y,s*4.95,.06,True)
            rust.box(a+Vector((0,0,.53)),(.15,.15,1.06))
            for ht in (.36,.91):
                b=point(y+2,s*4.95,.06+ht,True)
                rust.tube(a+Vector((0,0,ht)),b,.052,n=7)
            for h in (.38,.96):
                rust.tube(a+Vector((0,0,h)),point(y+2,s*4.95,.06+1.32-h,True),.036,n=6)
            if y%4==2:
                pier=point(y,s*2.85,-1.9,True)
                concrete.box(pier,(.73,1.22,3.73))
    banks=[]
    for off in range(-195,197,2):
        x=off+center(693)
        y=693+.145*off+13*sin(off/39)+6*sin(off/21)
        w=water_width(x)+3.2
        z=water_level(x)
        banks.append(((x,y-w,z),(x,y+w,z)))
    water.ribbon(banks)
    beams=Batch("Original load-bearing river span",m["steel"])
    for yy in range(680,709,2):
        for o in (-4.64,4.64):
            a=point(yy,o,-.49,True);b=point(yy+2,o,-.49,True)
            beams.tube(a,b,.17,.17,5)
            beams.tube(point(yy,o,-1.98,True),point(yy+2,o,-1.98,True),.103,.103,5)
            beams.tube(a,point(yy+2,o,-1.98,True),.092,.092,5)
    beams.object()
    for y in range(-8,1192,32):
        if RNG.random()<.13:continue
        s=-1 if y<404 else 1
        off=s*RNG.uniform(8.1,9.2)
        p=point(y,off)
        h=RNG.uniform(5.6,7.95)
        lean=RNG.uniform(-.45,.23)
        tip=p+Vector((lean,0,h))
        wood.tube(p,tip,.145,.092,9)
        wood.box(tip+Vector((0,0,-.20)),(2.72,.15,.13))
        for x in (-1.17,-.63,.63,1.17):
            iron.tube(tip+Vector((x,0,-.37)),tip+Vector((x,0,.02)),.076,.035,6)
        if y%96 not in (24,56) and y<1170:
            t=point(y+32,off,h)
            for x in (-1.13,.65,1.13):
                points=[tip.lerp(t,i/8)+Vector((x,0,-1.52*sin(pi*i/8))) for i in range(9)]
                for a,b in zip(points,points[1:]):iron.tube(a,b,.012,n=5)
    for y in range(736,806):
        m_=smooth((y-737)/45)
        offs=3.55+16*m_
        v=[point(y,offs-1.94,.027),point(y,offs+1.81,.032)]
        vv=[point(y+1,offs-1.94,.027),point(y+1,offs+1.81,.032)]
        detour.ribbon((v,vv))
        if y>775 and y%5==0:
            wood.tube(point(y,offs+2.9),point(y,offs+2.9,.72),.092,.079,6)
            wood.tube(point(y,offs+2.9,.55),point(y+5,offs+2.9,.55),.062,.054,6)
    for sx in (15.3,17,18.8,20.3,21.9):
        p=point(804,sx,.22)
        concrete.box(p,(1.19,.65,.54),.15)
        rust.box(p+Vector((0,-.35,.08)),(1.13,.025,.12),.15)
    for y,x in [(801,24),(805,23),(800,15),(798,21)]:
        p=point(y,x,.12)
        for z in (.08,.25,.41):
            sand.box(p+Vector((RNG.uniform(-.17,.17),RNG.uniform(-.17,.17),z)),(.81,.42,.19),RNG.uniform(-.29,.29))
    for y in range(1033,1135,6):
        s=RNG.choice([-1,1])
        if RNG.random()>.36:
            p=point(y,s*5.62,.22)
            concrete.box(p,(.55,5.42,.49),RNG.uniform(-.029,.029))
            for j in range(4):
                iron.tube(p+Vector((.2,-1.72+j,.25)),p+Vector((-.14,-1.5+j,.64)),.027,n=5)
    for b in (wood,concrete,rust,iron,sand,water,detour):
        b.object()


def setup():
    m=palette()
    world_terrain(m["terrain"])
    highways(m)
    landscape_flora(m)
    landmarks(m)
    roadside(m)
    return m







