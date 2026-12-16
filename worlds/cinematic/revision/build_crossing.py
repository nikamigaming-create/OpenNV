"""Build the replacement narrative trailer for Shattered America on the owned Windows install."""
from pathlib import Path
import argparse, json, math, os, sys
import bpy
from mathutils import Vector

source_dir = Path(__file__).resolve().parent
sys.path[:0] = [str(source_dir), str(source_dir.parent)]

import crossing_rig
from crossing_rig import motion, rig, new_mesh, linear

OUTPUT = Path(os.environ.get("WASTES_CINEMATIC_OUTPUT", crossing_rig.OUTPUT / "revision"))
crossing_rig.INPUT = Path(os.environ.get("WASTES_CINEMATIC_INPUTS", crossing_rig.INPUT))

from crossing_world import Batch, clamp, center, point, road_height, grade_height, smooth, setup
from crossing_crew import Crew
from crossing_effects import regional_effects

FPS=30
SHOT_INFO=[
    (1,108,6,45,"01 / Leaving Goodsprings",35),
    (109,192,72,96,"02 / Roadster and I-15",42),
    (193,312,228,287,"03 / From red rock to pine",32),
    (313,438,632,703,"04 / Low country and river",32),
    (439,529,756,790,"05 / Washout choice",31),
    (530,659,986,1038,"06 / The edge of Springvale",37),
    (660,762,1072,1106,"07 / Capital skyline",26),
]
CHECK_FRAMES=[57,151,267,396,498,602,719]


def configure_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    s=bpy.context.scene
    s.name="Shattered America / Mojave to Capital"
    s.render.engine="BLENDER_EEVEE"
    s.render.fps=FPS
    s.render.resolution_x,s.render.resolution_y=1920,1080
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="JPEG"
    s.render.image_settings.quality=93
    s.render.film_transparent=False
    s.render.use_motion_blur=True
    s.render.motion_blur_shutter=.53
    s.eevee.taa_render_samples=24
    s.frame_end=SHOT_INFO[-1][1]
    s.view_settings.view_transform="AgX"
    s.view_settings.look="AgX - Medium High Contrast"
    s.view_settings.exposure=.14
    return s


def world_lighting(s):
    world=bpy.data.worlds.new("Wastes / along-the-road sky")
    world.use_nodes=True
    s.world=world
    n,l=world.node_tree.nodes,world.node_tree.links
    bg=n["Background"]
    sky=n.new("ShaderNodeTexSky")
    enum={v.identifier for v in sky.bl_rna.properties["sky_type"].enum_items}
    for choice in ("MULTIPLE_SCATTERING","NISHITA","SINGLE_SCATTERING","HOSEK_WILKIE","PREETHAM"):
        try:
            sky.sky_type=choice
            break
        except TypeError:
            pass
    if hasattr(sky,"sun_disc"):sky.sun_disc=False
    if hasattr(sky,"sun_elevation"):sky.sun_elevation=math.radians(23)
    if hasattr(sky,"sun_rotation"):sky.sun_rotation=math.radians(-60)
    if hasattr(sky,"air_density"):sky.air_density=1.18
    if hasattr(sky,"dust_density"):sky.dust_density=1.75
    if hasattr(sky,"sun_direction"):sky.sun_direction=(.64,.34,.48)
    uv=n.new("ShaderNodeTexCoord")
    tex=n.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value=13.5
    tex.inputs["Detail"].default_value=4.0
    tex.inputs["Roughness"].default_value=.7
    scale=n.new("ShaderNodeVectorMath");scale.operation="MULTIPLY";scale.inputs[1].default_value=(.92,1.06,5.04)
    l.new(uv.outputs["Normal"],scale.inputs[0]);l.new(scale.outputs[0],tex.inputs[0])
    ramp=n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position=.50
    ramp.color_ramp.elements[0].color=(0,0,0,1)
    ramp.color_ramp.elements[1].position=.73
    ramp.color_ramp.elements[1].color=(.43,.43,.43,1)
    l.new(tex.outputs["Fac"],ramp.inputs[0])
    mix=n.new("ShaderNodeMixRGB");mix.blend_type="MIX"
    mix.inputs[2].default_value=(2.7,2.45,2.16,1)
    l.new(ramp.outputs[0],mix.inputs[0]);l.new(sky.outputs["Color"],mix.inputs[1])
    sep=n.new("ShaderNodeSeparateXYZ");l.new(uv.outputs["Normal"],sep.inputs[0])
    absz=n.new("ShaderNodeMath");absz.operation="ABSOLUTE";l.new(sep.outputs["Z"],absz.inputs[0])
    custom=n.new("ShaderNodeValToRGB")
    custom.color_ramp.elements[0].position=.015
    custom.color_ramp.elements[0].color=(.93,.54,.27,1)
    custom.color_ramp.elements[1].position=.66
    custom.color_ramp.elements[1].color=(.046,.115,.205,1)
    l.new(absz.outputs[0],custom.inputs[0])
    clouds=n.new("ShaderNodeMixRGB")
    l.new(ramp.outputs[0],clouds.inputs[0]);l.new(custom.outputs[0],clouds.inputs[1])
    clouds.inputs[2].default_value=(.73,.57,.45,1)
    l.new(clouds.outputs[0],bg.inputs["Color"])
    bg.inputs["Strength"].default_value=.63
    sunset=((.91,.55,.31,1),(.80,.53,.30,1),(.63,.78,.82,1),(.63,.73,.81,1),
            (.53,.67,.72,1),(.68,.54,.37,1),(.72,.53,.32,1))
    dusk=((.07,.16,.27,1),(.075,.17,.29,1),(.073,.24,.36,1),(.11,.22,.35,1),
          (.10,.21,.29,1),(.10,.15,.22,1),(.086,.11,.17,1))
    for (a,b,*_),c,t in zip(SHOT_INFO,sunset,dusk):
        for i,el in enumerate(custom.color_ramp.elements):
            path=custom.path_from_id()+f'.color_ramp.elements[{i}].color'
            for frame in (a,b):
                el.color=c if i==0 else t
                world.node_tree.keyframe_insert(path,frame=frame)
    def sun(name,power,color,xyz):
        d=bpy.data.lights.new(name,"SUN");d.energy=power;d.color=color;d.angle=.13
        o=bpy.data.objects.new(name,d);s.collection.objects.link(o)
        o.rotation_euler=Vector(xyz).to_track_quat("Z","Y").to_euler()
        return o
    d=sun("Day start / desert warmth",2.85,(1,.74,.50),(-.67,-.22,.43))
    fill=sun("Cool opposing bounced fill",.44,(.69,.82,1),(1,.61,.93))
    bounced=sun("Even skylight scatter",.62,(.75,.82,.92),(.13,.035,.97))
    bounced.data.angle=.34
    if hasattr(bounced.data,"use_shadow"):
        bounced.data.use_shadow=True
    if hasattr(fill.data,"use_shadow"):
        fill.data.use_shadow=False
    # Region lights are staged as geography and story, not a fixed global orange LUT.
    keys=(
        (3.68,(1,.65,.34),(-.71,-.44,.42),.22),
        (4.11,(1,.76,.54),(.58,-.48,.45),.26),
        (3.16,(1,.78,.48),(.54,.29,.46),.36),
        (3.23,(1,.83,.64),(-.56,-.31,.64),.41),
        (2.72,(.94,.86,.72),(-.51,-.37,.64),.32),
        (2.61,(1,.71,.44),(.74,-.46,.37),.37),
        (2.91,(1,.70,.43),(.84,-.30,.29),.42),
    )
    for (a,b,*_), (p,c,v,q) in zip(SHOT_INFO,keys):
        for frame in (a,b):
            d.rotation_euler=Vector(v).to_track_quat("Z","Y").to_euler()
            d.keyframe_insert("rotation_euler",frame=frame)
            d.data.energy=p;d.data.color=c
            d.data.keyframe_insert("energy",frame=frame);d.data.keyframe_insert("color",frame=frame)
            fill.data.energy=q;fill.data.keyframe_insert("energy",frame=frame)
    dsign=bpy.data.lights.new("Mojave sign reserved golden bounce","AREA")
    dsign.energy=370.;dsign.color=(1.,.79,.51);dsign.shape="DISK";dsign.size=6.1
    sg=bpy.data.objects.new("Mojave sign reserved golden bounce",dsign)
    s.collection.objects.link(sg);p=point(36,6.8,1.65)
    sg.location=p+Vector((2.6,-5.2,4.7))
    sg.rotation_euler=(p-sg.location).to_track_quat("-Z","Y").to_euler()


def only_route_ribbon(s,car,m):
    # A repeated red cord tugs in the wind, in frame through the crossing.
    d=bpy.data.curves.new("Tied ribbon","CURVE");d.dimensions="3D";d.bevel_depth=.018;d.bevel_resolution=1
    o=bpy.data.objects.new("Courier's red route ribbon",d);s.collection.objects.link(o);o.parent=car
    d.materials.append(m["red"]);q=d.splines.new("POLY");q.points.add(5)
    for j, p in enumerate(q.points):
        p.co=(-.645+j*.03,1.35-j*.075,1.482-j*.05,1)
        for t in range(1,763,2):
            p.co.z=1.482-j*.024+j*.015*math.sin(t*.38-j*.69)+j*.010*math.sin(t*.21+j*.33)
            p.keyframe_insert("co",frame=t)
    return o


def camera(s,name,lens):
    data=bpy.data.cameras.new(name)
    data.lens=lens;data.sensor_width=36;data.clip_end=2300;data.clip_start=.15
    obj=bpy.data.objects.new(name,data);s.collection.objects.link(obj)
    return obj


def shot_sample(index,a,b,ya,yb):
    def trajectory(f):
        t=clamp((f-a)/(b-a))
        return ya+(yb-ya)*(.91*t+.09*smooth(t))
    def rx(y):
        # Tight enough to pass the washed-out siding, without passing between props.
        extra=-.59*math.exp(-((y-775.0)/8.9)**2) if index==4 else 0.
        return center(y)+1.85+extra
    def sample(f):
        # Position is extended very slightly outside clip start/end for stable steering.
        t=(f-a)/(b-a)
        y=trajectory(f)
        if t<0:y=ya+(yb-ya)*.91*t
        if t>1:y=yb+(yb-ya)*.91*(t-1)
        dx=(rx(y+.025)-rx(y-.025))/.05
        yaw=-math.atan(dx)
        slope=(grade_height(y+.05)-grade_height(y-.05))/.10
        return rx(y),y,yaw,road_height,math.atan(slope*math.cos(yaw))
    return sample


def animate(s,car,wheels,people):
    receipts={}
    for index,(a,b,ya,yb,name,lens) in enumerate(SHOT_INFO):
        sample=shot_sample(index,a,b,ya,yb)
        people.animate_shot(sample, a, b)
        cam=camera(s,name,lens)
        for frame in range(a,b+1):
            q=(frame-a)/(b-a)
            x,y,yaw,road,_=sample(frame)
            carloc=Vector((x,y,road(x,y)))
            if index==0:
                # Wide rear-side approach; roadside sign lives on the screen edge first.
                pos=carloc+Vector((-9.1+5.4*q,-16.0+4*q,5.5-1.12*q))
                target=carloc+Vector((.5,11.6-q*6.3,2.52))
            elif index==1:
                # Track the driver's side above the bulkhead to keep the steering
                # ring, both wrists and the passenger's independent pose in view.
                pos=carloc+Vector((-5.7+q*1.10,-.70+q*2.60,2.13+q*.27))
                target=carloc+Vector((.025,.96+q*.16,1.19))
            elif index==2:
                # Rise above the lead tire to reveal the pine-country fold behind red rock.
                pos=carloc+Vector((-7.7-6.64*q,-12.5-3.1*q,3.5+3.9*q))
                target=carloc+Vector((1.95+.94*q,7.1+2.2*q,2.1+2.5*q))
            elif index==3:
                # Aerial moves independently of the car; river valley opens behind it.
                pos=carloc+Vector((63.0-22.0*q,-41.0-10.2*q,38.7+6.8*q))
                target=carloc+Vector((-5.+7.3*q,54.3+9.*q,1.9))
            elif index==4:
                # Film the land split clearly, not just a generic drive-by.
                pos=carloc+Vector((-7.12-4.*q,-16.0-5.4*q,6.4+1.7*q))
                target=carloc+Vector((10.1+7.*q,21.4+5.*q,3.35))
            elif index==5:
                # Springvale road at wheel height and up through ruined suburbia.
                pos=carloc+Vector((6.9-2.1*q,-10.1-2.1*q,3.5+1.92*q))
                target=carloc+Vector((-1.7+1.79*q,8.3+5.*q,3.1))
            else:
                # Washington Monument and broken Capitol dome in the wide behind the car.
                pos=carloc+Vector((-6.88+5.1*q,-18.6-12*q,6.6+6.9*q))
                target=carloc+Vector((6.4+2.8*q,49.0+9.*q,.8+2.2*q))
            cam.location=pos
            cam.rotation_euler=(target-pos).to_track_quat("-Z","Y").to_euler()
            cam.keyframe_insert("location",frame=frame);cam.keyframe_insert("rotation_euler",frame=frame)
        linear(cam)
        marker=s.timeline_markers.new(name,frame=a)
        marker.camera=cam
        # Guarantee camera motion doesn't average across a jump between distant places.
        proof=motion(car,wheels,sample,a,b)
        animated=[car]+[w[k] for w in wheels.values() for k in ("steer","spin")]
        for edge,shift in ((a,-.491),(b,.491)):
            s.frame_set(edge)
            for obj in animated:
                obj.keyframe_insert("location",frame=edge+shift)
                obj.keyframe_insert("rotation_euler",frame=edge+shift)
        for obj in animated:linear(obj)
        proof2={}
        for w in wheels.values():
            k=w["tag"]; last=None
            error=0.;edelta=0.;not_in_contact=0.;wrong_sign=0
            for f in range(a,b+1):
                s.frame_set(f)
                tw=w["tread_mesh"];wx=w["spin"].matrix_world.translation; r=w["spin"].matrix_world.to_3x3()
                axis=r@Vector((1,0,0)); up=r@Vector((0,0,1))
                z=min((tw.matrix_world@v.co).z-road_height(*((tw.matrix_world@v.co)[:2])) for v in tw.data.vertices)
                not_in_contact=max(not_in_contact,abs(z))
                if last is not None:
                    p_prev,r_prev=last
                    ang=math.atan2(axis.dot(r_prev.cross(up)),r_prev.dot(up))
                    dist=(wx-p_prev).length
                    if ang>=0:wrong_sign+=1
                    error=max(error,abs(dist+proof[k]["radius_m"]*ang))
                    edelta=max(edelta,abs(ang))
                last=(wx.copy(),up.copy())
            metrics={k2:v2 for k2,v2 in proof[k].items() if k2!="samples"}
            metrics.update({"evaluated_max_roll_residual_mm":1000*error,
                            "evaluated_road_error_mm":1000*not_in_contact,
                            "evaluated_wrong_roll_frames":wrong_sign})
            # Interpolated contacts checked independently against evaluated kit.
            # Curve adds a changing steering frame; 0.03m is a tight visual tolerance.
            if wrong_sign or error>.033 or not_in_contact>.045:
                raise AssertionError((name,k,metrics))
            proof2[k]=metrics
        receipts[name]=proof2
    (OUTPUT/"qa"/"crossing_shot_motion.json").write_text(json.dumps(receipts,indent=2),encoding="utf-8")


def add_ground_shadows(car,wheels):
    # Road contact is visible even when a canyon wall occludes the key sun.
    # Procedurally shaded elliptical decals sit on the tangent road plane.
    def mat(name,opacity):
        m=bpy.data.materials.new(name);m.use_nodes=True
        m.surface_render_method="BLENDED"
        nt=m.node_tree; bs=nt.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value=(.0075,.0055,.004,1)
        bs.inputs["Roughness"].default_value=1
        uv=nt.nodes.new("ShaderNodeTexCoord")
        radius=nt.nodes.new("ShaderNodeVectorMath");radius.operation="DISTANCE"
        radius.inputs[1].default_value=(.5,.5,0.)
        r=nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.interpolation="EASE"
        r.color_ramp.elements[0].position=.11
        r.color_ramp.elements[0].color=(opacity,opacity,opacity,1)
        r.color_ramp.elements[1].position=.49
        r.color_ramp.elements[1].color=(0,0,0,1)
        nt.links.new(uv.outputs["UV"],radius.inputs[0])
        nt.links.new(radius.outputs["Value"],r.inputs[0])
        nt.links.new(r.outputs["Color"],bs.inputs["Alpha"])
        return m
    def decal(name,x,y,w,l,z,m):
        vs=[(x+i*w*.5,y+j*l*.5,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        obj=new_mesh(name,vs,[(0,1,2,3)],m)
        u=obj.data.uv_layers.new(name="Soft occlusion falloff")
        for i,uv in enumerate(((0,0),(1,0),(1,1),(0,1))):
            u.data[i].uv=uv
        obj.parent=car
    body=mat("Body / static near-road ambient occlusion",.53)
    small=mat("Tread / contact ambient occlusion",.81)
    decal("Soft under-body ambient contact" ,0.,1.10,3.09,5.31,.009,body)
    for d in wheels.values():
        h=d["hub"]
        ww=.53 if d["front"] else .71
        ll=.63 if d["front"] else .87
        decal(d["tag"]+" / soft ground contact",h.x,h.y,ww,ll,.013,small)


def main():
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser();p.add_argument("--preflight",action="store_true")
    opts=p.parse_args(args)
    scene=configure_scene()
    (OUTPUT/"qa").mkdir(parents=True, exist_ok=True)
    materials, foundation_proof=setup()
    (OUTPUT/"qa"/"crossing_foundations.json").write_text(json.dumps(foundation_proof, indent=2), encoding="utf-8")
    # The edit crosses continent-scale time, so do not leak the Capital skyline
    # into a previous state's horizon on this physically compressed art stage.
    for obj in tuple(scene.objects):
        if not obj.get("capital_only") and (obj.instance_type!="COLLECTION" or obj.location.y<910):
            continue
        obj.hide_render=True
        obj.keyframe_insert("hide_render",frame=529)
        obj.hide_render=False
        obj.keyframe_insert("hide_render",frame=530)
    print("CROSSING / terrain and field art built",flush=True)
    car,wheels,_=rig()
    add_ground_shadows(car,wheels)
    people=Crew(car,materials)
    only_route_ribbon(scene,car,materials)
    world_lighting(scene)
    animate(scene,car,wheels,people)
    (OUTPUT/"qa"/"crossing_crew.json").write_text(json.dumps(people.finish(), indent=2), encoding="utf-8")
    effects=regional_effects(scene,wheels,[(a,b) for a,b,*_ in SHOT_INFO])
    bpy.context.preferences.filepaths.save_version=0
    scene.frame_set(57)
    bpy.ops.wm.save_as_mainfile(
        filepath=str(OUTPUT/"Shattered_America_Crossing_Revision.blend"), relative_remap=False,
    )
    count=len(bpy.data.objects)
    print(f"CROSSING_SOURCE_READY {count} objects, {len(SHOT_INFO)} coverage shots",flush=True)
    if opts.preflight:
        scene.render.resolution_percentage=50
        scene.eevee.taa_render_samples=14
        for t in CHECK_FRAMES:
            scene.frame_set(t)
            for effect in effects:
                effect.hide_render = t in (57, 602, 719)
            scene.render.filepath=str(OUTPUT/"qa"/f"crossing_frame_{t:04}.jpg")
            bpy.ops.render.render(write_still=True)

if __name__=="__main__":
    main()







