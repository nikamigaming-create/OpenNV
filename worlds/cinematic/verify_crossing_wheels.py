"""Native geometry wheel acceptance. Produces an internal camera sheet, not a trailer."""
from pathlib import Path
import json, math, sys
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from crossing_rig import OUTPUT, empty, new_mesh, rig, motion

qa=OUTPUT / "qa"
qa.mkdir(exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine="BLENDER_EEVEE"
scene.eevee.taa_render_samples=16
scene.render.resolution_x,scene.render.resolution_y=1280,720
scene.render.resolution_percentage=75
scene.render.image_settings.file_format="JPEG"
scene.render.fps=60
scene.render.use_motion_blur=False
scene.frame_end=97
scene.view_settings.view_transform="AgX"

def material(name,rgb):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);return m


road=material("Road plane",(.12,.14,.14))
white=material("Metered road reference",(.68,.64,.51))
new_mesh("Road", [(-8,-6,0),(8,-6,0),(8,24,0),(-8,24,0)],[(0,1,2,3)],road)
for i in range(-5,24):
    for x in (-1.66,1.66):
        new_mesh("one metre witnesses",[(x-.17,i-.014,.003),(x+.17,i-.014,.003),(x+.17,i+.014,.003),(x-.17,i+.014,.003)],[(0,1,2,3)],white)
world=bpy.data.worlds.new("QA ambient")
world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(.48,.64,.81,1)
scene.world=world
sun=bpy.data.lights.new("QA sun",'SUN')
sun.energy=2.5;sun.angle=.15
o=bpy.data.objects.new("QA sun",sun);scene.collection.objects.link(o);o.rotation_euler=(.50,-.65,-.4)

def sample(f):
    s=(f-1)/60
    # Measured 4.8 m/s. Starts slow, accelerates, then settles.
    y=2.4*s + 1.033*s*s
    return 0.,y,0.,lambda x,y: 0.,0.

root,wheels,middle=rig()
proof=motion(root,wheels,sample,1,97)
stats={"source":root["SHA256"],"frames":0,"maximum_tread_contact_error_m":{},"maximum_roll_travel_residual_m":{},"maximum_axis_drift_deg":{},"max_visual_rotation_deg_per_60fps":{}}
last={}
for i in range(193):
    f=1+i*.5
    scene.frame_set(int(f),subframe=f-int(f))
    stats["frames"]+=1
    for w in wheels.values():
        axis=w["spin"].matrix_world.to_3x3()@Vector((1,0,0))
        pivot=w["spin"].matrix_world.to_translation()
        point=w["spin"].matrix_world.to_3x3()@Vector((0,0,1))
        tread=w["tread_mesh"]
        err=abs(min((tread.matrix_world@v.co).z for v in tread.data.vertices))
        k=w["tag"]
        a=math.degrees(math.acos(min(1.,max(-1.,axis.normalized().x))))
        stats["maximum_tread_contact_error_m"][k]=max(err,stats["maximum_tread_contact_error_m"].get(k,0))
        stats["maximum_axis_drift_deg"][k]=max(a,stats["maximum_axis_drift_deg"].get(k,0))
        if k in last:
            prev_point,prev_pivot=last[k]
            dangle=math.atan2(axis.dot(prev_point.cross(point)),prev_point.dot(point))
            dadvance=(pivot-prev_pivot).y
            assert dadvance>0 and dangle<0, (f,k,dadvance,dangle)
            res=abs(dadvance+w["radius"]*dangle)
            stats["maximum_roll_travel_residual_m"][k]=max(res,stats["maximum_roll_travel_residual_m"].get(k,0))
            stats["max_visual_rotation_deg_per_60fps"][k]=max(math.degrees(abs(dangle))*2,stats["max_visual_rotation_deg_per_60fps"].get(k,0))
        last[k]=(point,pivot)
assert max(stats["maximum_tread_contact_error_m"].values())<.0001,stats
assert max(stats["maximum_roll_travel_residual_m"].values())<.0001,stats
assert max(stats["maximum_axis_drift_deg"].values())<.01,stats
assert max(stats["max_visual_rotation_deg_per_60fps"].values())<22.,stats
for entry in proof.values():
    entry.pop("samples")
stats["four_wheel_checks"]=proof
(qa/"roadster_wheel_acceptance.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
print("ROADSTER_WHEEL_PASS",json.dumps(stats),flush=True)

d=bpy.data.cameras.new("Measured axle pass")
d.type="ORTHO";d.ortho_scale=7.45
cam=bpy.data.objects.new("Axle view",d);scene.collection.objects.link(cam);scene.camera=cam
for side,label in [(-1,"L"),(1,"R")]:
    for f in (13,22,31):
        scene.frame_set(f)
        _,y,*_=sample(f)
        look=Vector((0,y+middle,.85))
        cam.location=(side*9,y+middle,.98)
        cam.rotation_euler=(look-cam.location).to_track_quat("-Z","Y").to_euler()
        scene.render.filepath=str(qa/f"wheel_{label}_{f:02}.jpg")
        bpy.ops.render.render(write_still=True)

