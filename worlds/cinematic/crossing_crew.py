"""Retarget owned Fallout outfit meshes to the Roadster bench instead of stand-in figures."""
from math import sin, sqrt
from mathutils import Vector, Matrix
import bpy
from crossing_rig import U, empty, parts, piece_as_mesh


def mesh_character(car, materials, sex, x, driver):
    human=bpy.data.collections.new("Original Fallout costume / "+sex)
    bpy.context.scene.collection.children.link(human)
    outfit=parts("crew_"+sex)
    # Bench top and real steering ring are taken from the native Roadster NIF.
    pelvis=Vector((x,.39,.84 if driver else .80))
    scale=.94 if driver else .90
    torso=Matrix.Rotation(-.14 if driver else -.07,3,"X")
    pelvis_rest=Vector((0.,.657,67.77))*U*scale
    def default(p):
        return pelvis+torso@(p-pelvis_rest)
    pointmap={}
    for part in outfit["pieces"]:
        if part["pivots"]:
            pointmap.update({key:Vector(values)*U*scale for key,values in part["pivots"].items()})
    transforms={}
    overrides={}
    key=lambda names: "Bip01 "+names
    def aligned(dest0,dest1,rest0,rest1):
        return (rest1-rest0).rotation_difference(dest1-dest0).to_matrix()
    def two_link(start, target, len_a, len_b, hint):
        d=target-start
        dnorm=d.normalized()
        ds=max(abs(len_a-len_b)+.002,min(len_a+len_b-.005,d.length))
        t0=(ds*ds+len_a*len_a-len_b*len_b)/(2*ds)
        t1=sqrt(max(0,len_a*len_a-t0*t0))
        hk=hint-dnorm*hint.dot(dnorm)
        return start+dnorm*t0+hk.normalized()*t1,start+dnorm*ds
    for a,side in enumerate(("L","R")):
        s=-1 if a==0 else 1
        collar=key(side+" UpperArm")
        pivot=pointmap[collar];fore=pointmap[key(side+" Forearm")];hand=pointmap[key(side+" Hand")]
        shoulder=default(pivot)
        palm=Vector((x+s*.145,1.00-.035*s,1.20)) if driver else Vector((x+s*.177,.75,.94))
        mid,far=two_link(shoulder,palm,(fore-pivot).length,(hand-fore).length,Vector((s*.74,-.19,-.94)))
        r0=aligned(shoulder,mid,pivot,fore)
        r1=aligned(mid,far,fore,hand)
        overrides[side]={"upper":(pivot,shoulder,r0),"lower":(fore,mid,r1),
                         "hand":(hand,far,r1 @ Matrix.Rotation(-.21*s,3,"Y"))}
        thigh=pointmap[key(side+" Thigh")]
        shin=pointmap[key(side+" Calf")]
        foot=pointmap[key(side+" Foot")]
        knee=default(thigh)+Vector((s*.017,(shin-thigh).length*.98,-.049))
        ankle=knee+Vector((s*.017,.06,-(foot-shin).length*.99))
        overrides[side].update({"thigh":(thigh,default(thigh),aligned(default(thigh),knee,thigh,shin)),
                            "shin":(shin,knee,aligned(knee,ankle,shin,foot)),
                            "shoe":(foot,ankle,Matrix.Rotation(.11,3,"X"))})
    head_rest=pointmap.get("Bip01 Head",Vector((0,.35,112.8))*U*scale)
    head_pivot=default(head_rest)
    head_tilt=Matrix.Rotation(.10 if driver else -.034,3,"X")
    head_nod=empty("Courier glance" if driver else "Navigator scans road",car,human)
    head_nod.location=head_pivot
    for t,turn in ((1,0),(94,-.11 if driver else -.21),(140,.09),(173,-.017),(224,.055),
                   (309,-.048),(390,0),(450,.073),(489,-.078 if driver else -.24),
                   (526,.023),(631,.13 if driver else .25),(707,-.032),(762,.01)):
        head_nod.rotation_euler.z=turn
        head_nod.rotation_euler.x=.028*sin(t*.051)
        head_nod.keyframe_insert("rotation_euler",frame=t)
    def deform(bone,p):
        name=bone.replace("Bip01 ","")
        if name=="Head":
            return head_pivot+head_tilt@(p-head_rest)
        side=name[:1]
        cat=None
        if side in ("L","R"):
            n=name[1:].strip()
            if n.startswith(("UpperArm","UpArm")):cat="upper"
            elif n.startswith(("Forearm","ForeTwist")):cat="lower"
            elif n.startswith(("Hand","Finger","Thumb")):cat="hand"
            elif n.startswith("Thigh"):cat="thigh"
            elif n.startswith("Calf"):cat="shin"
            elif n.startswith(("Foot","Toe")):cat="shoe"
        if cat:
            origin,dest,matrix=overrides[side][cat]
            return dest + matrix@(p-origin)
        return default(p)
    gears=["crew_mask"] if driver else ["crew_wrap","crew_breath"]
    resources=["crew_"+sex,"crew_"+sex+"_l","crew_"+sex+"_r","crew_head_"+sex]+gears
    visible=0
    for name in resources:
        headmesh=name.startswith("crew_head")
        headgear=name in gears
        for part in parts(name)["pieces"]:
            if part["name"].lower().startswith(("meat","headmeat","bodymeat","pipboyon")):
                continue
            vectors=[Vector(v)*U*scale for v in part["vertices"]]
            if headmesh:
                low=min(v.z for v in vectors)
                if low < .5:
                    for v in vectors:
                        v+=head_rest
            pos=[]
            for i,v in enumerate(vectors):
                weights=part["skin"][i] if part["skin"] else []
                if headmesh or headgear:
                    # This is intentionally rigid to preserve shape in close-ups.
                    pos.append(head_tilt@(v-head_rest))
                elif weights:
                    total=sum(w for n,w in weights)
                    pos.append(sum((deform(n,v)*w for n,w in weights),Vector())/total if total>1e-5 else default(v))
                else:
                    pos.append(default(v))
            obj=piece_as_mesh(part,pos,"environment",human)
            obj.parent=head_nod if (headmesh or headgear) else car
            if headmesh and not part["materials"][0:1]:
                obj.data.materials.clear();obj.data.materials.append(materials["skin"])
            visible+=1
    if visible<7:
        raise RuntimeError("The kit was not re-assembled")
    return head_nod


def crew(car,materials):
    mesh_character(car,materials,"m",-.28,True)
    mesh_character(car,materials,"f",.286,False)

