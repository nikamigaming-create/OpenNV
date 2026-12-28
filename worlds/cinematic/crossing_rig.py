"""Actual Roadster NIF meshes and a metered four-wheel cinematic rig (Blender only)."""
from __future__ import annotations
from functools import lru_cache
import json, math
from pathlib import Path
from mathutils import Vector, Matrix
import bpy

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "local/worlds/work/cinematic"
INPUT = OUTPUT / "crossing_inputs"
U = .0142875  # Game world units to metres.
ROADSTER_SOURCE = "5e18254addd710b15ce17f52d781730f3df04f701a6e185e7d1b52286c6b8d9a"


def new_mesh(name, verts, faces, material=None, collection=None):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    m.update()
    o = bpy.data.objects.new(name, m)
    (collection or bpy.context.scene.collection).objects.link(o)
    if material:
        m.materials.append(material)
    return o


def empty(name, parent=None, collection=None):
    o = bpy.data.objects.new(name, None)
    (collection or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    return o


@lru_cache
def image(rel, linear):
    image = bpy.data.images.load(str(INPUT / rel), check_existing=True)
    if linear:
        image.colorspace_settings.name = "Non-Color"
    return image


@lru_cache
def parts(asset):
    return json.loads((INPUT / (asset + ".json")).read_text(encoding="utf-8"))


@lru_cache
def fallout_mat(textures, alpha, kind):
    m = bpy.data.materials.new("FALLOUT / " + (textures[0] or kind))
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    n, l = m.node_tree.nodes, m.node_tree.links
    if kind == "rubber":
        b.inputs["Roughness"].default_value = .82
    elif kind == "vehicle":
        b.inputs["Roughness"].default_value = .63
        b.inputs["Metallic"].default_value = .22
    else:
        b.inputs["Roughness"].default_value = .77
    for slot, tex in zip(("base", "normal", "glow"), textures):
        if not tex:
            continue
        t = n.new("ShaderNodeTexImage")
        t.image = image(tex, slot == "normal")
        if slot == "base":
            l.new(t.outputs["Color"], b.inputs["Base Color"])
            if alpha:
                l.new(t.outputs["Alpha"], b.inputs["Alpha"])
                m.surface_render_method = "DITHERED"
        elif slot == "normal":
            normal = n.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = .50
            # Bethesda normals use DirectX tangent handedness; Blender is OpenGL.
            split = n.new("ShaderNodeSeparateColor")
            join = n.new("ShaderNodeCombineColor")
            invert = n.new("ShaderNodeMath")
            invert.operation = "SUBTRACT"
            invert.inputs[0].default_value = 1
            l.new(t.outputs["Color"], split.inputs[0])
            l.new(split.outputs[0], join.inputs[0])
            l.new(split.outputs[1], invert.inputs[1])
            l.new(invert.outputs[0], join.inputs[1])
            l.new(split.outputs[2], join.inputs[2])
            l.new(join.outputs[0], normal.inputs["Color"])
            l.new(normal.outputs["Normal"], b.inputs["Normal"])
        else:
            l.new(t.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = .50
    if not textures[0]:
        b.inputs["Base Color"].default_value = (.105, .092, .074, 1)
    return m


def piece_as_mesh(piece, points, kind, owner):
    name = piece["name"]
    tex = tuple((piece["materials"] + [None]*3)[:3])
    o = new_mesh(name, points, piece["faces"], fallout_mat(tex, piece["alpha"], kind), owner)
    if piece["uv"]:
        uv = o.data.uv_layers.new(name="NIF UV0")
        for polygon in o.data.polygons:
            polygon.use_smooth = True
            for index in polygon.loop_indices:
                uv.data[index].uv = piece["uv"][o.data.loops[index].vertex_index]
    return o


@lru_cache
def asset_collection(asset):
    pack = parts(asset)
    col = bpy.data.collections.new("LOCAL LIBRARY / " + asset)
    # Unlinked source collection, only its instances will appear.
    for p in pack["pieces"]:
        piece_as_mesh(p, [tuple(t*U for t in v) for v in p["vertices"]], "environment", col)
    return col


def asset_instance(asset, name, on_ground, yaw=0, scale=1):
    col = asset_collection(asset)
    z0 = min(v[2] for p in parts(asset)["pieces"] for v in p["vertices"])*U
    s = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    o = empty(name)
    o.instance_type = "COLLECTION"
    o.instance_collection = col
    o.location = (*on_ground[:2], on_ground[2] - z0*s[2])
    o.rotation_euler.z = yaw
    o.scale = s
    return o


def wheel_footprint(tread, spin, tilt_x=0., heading=0.):
    r = Matrix.Rotation(spin, 3, "X")
    if tilt_x or heading:
        r = Matrix.Rotation(tilt_x, 3, "X") @ Matrix.Rotation(heading, 3, "Z") @ r
    return min((r @ v).z for v in tread)


def rig():
    p = parts("roadster")
    proof = json.loads((INPUT / "provenance.json").read_text(encoding="utf-8"))["meshes"]["roadster"]
    if proof["sha256"] != ROADSTER_SOURCE or len(p["pieces"]) != 28:
        raise RuntimeError("Wrong installed source for Roadster rig")
    root = empty("ACTUAL ROADSTER / distance-driven rig")
    root["Source"] = proof["source"]
    root["SHA256"] = proof["sha256"]
    root["axes"] = "+Y forward / +Z up / +X outgoing axle"
    group = bpy.data.collections.new("ROADSTER / LOCAL UHMATT")
    bpy.context.scene.collection.children.link(group)
    # Chassis coordinates are offset so +Y travel is parameterized at the rear axle.
    rear = sum(v[1] for k,v in p["wheels"].items() if "Foot" in k) / 2
    front = sum(v[1] for k,v in p["wheels"].items() if "Hand" in k) / 2
    midpoint = (rear + front)*.5
    wheels = {}
    for bone, point in p["wheels"].items():
        front_w = "Hand" in bone
        side = "R" if "Right" in bone else "L"
        tag = ("front" if front_w else "rear")+" "+side
        c = Vector(point)*U
        steer = empty(tag + " / hub + steer", root, group)
        spin = empty(tag + " / axial roll", steer, group)
        hub = Vector((c.x,c.y-rear*U,c.z))
        steer.location = hub
        steer.rotation_mode = "XYZ"
        spin.rotation_mode = "XYZ"
        wheels[bone] = {"steer": steer, "spin": spin, "origin": c, "hub": hub, "front": front_w, "tag": tag, "tread": [], "tread_mesh": None}
    for item in p["pieces"]:
        w = wheels.get(item["bone"])
        if w:
            pos = [Vector(v)*U - w["origin"] for v in item["vertices"]]
            kind = "rubber" if ("Wheel02" in item["name"] or "Wheel01002" in item["name"]) else "vehicle"
            mesh = piece_as_mesh(item, pos, kind, group)
            mesh.parent = w["spin"]
            if kind == "rubber":
                w["tread"].extend(pos)
                w["tread_mesh"] = mesh
        else:
            pos = [Vector((v[0], v[1]-rear, v[2]))*U for v in item["vertices"]]
            mesh = piece_as_mesh(item, pos, "vehicle", group)
            mesh.parent = root
    for w in wheels.values():
        if not w["tread"] or not w["tread_mesh"]:
            raise RuntimeError("Missing a native tread mesh")
        w["radius"] = max(math.hypot(v.y,v.z) for v in w["tread"])
        w["spin"]["radius_m"] = w["radius"]
    return root, wheels, (midpoint-rear)*U


def linear(obj):
    act = obj.animation_data.action
    for slot in act.slots:
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag:
                    for f in bag.fcurves:
                        for point in f.keyframe_points:
                            point.interpolation = "LINEAR"


def motion(root, wheels, sample, start, end):
    """
    sample(frame) returns (rear-axle x/y, unwrapped heading, road z at x/y,
    longitudinal grade). For forward +Y and axle +X, roll is negative. A
    wheel at the bottom then moves -Y, cancelling the hub's +Y velocity.
    """
    dt = .005
    def setup(frame, wheel):
        x,y,yaw,road,grade = sample(frame)
        u,v,_ = wheel["hub"]
        cos, sin = math.cos(yaw),math.sin(yaw)
        wx, wy = x+cos*u-sin*v, y+sin*u+cos*v
        return Vector((wx,wy,road(wx,wy))), yaw, grade

    state = {k: {"prev": None,"turn": 0.,"travel": 0.,"min_delta":float("inf"),"max_delta":0.,"max_stance":0.,"frames":[]}
             for k in wheels}
    # Retain exact keyframes over a 180-degree shutter, including direction/steer.
    n = (end-start)*2
    for i in range(n+1):
        frame = start+i*.5
        x,y,heading,road,grade = sample(frame)
        root.location = (x,y,road(x,y))
        root.rotation_euler = (grade,0,heading)
        root.keyframe_insert("location", frame=frame)
        root.keyframe_insert("rotation_euler", frame=frame)
        for key,w in wheels.items():
            st = state[key]
            p,yaw,grade = setup(frame,w)
            va,_,_ = setup(frame-dt,w)
            vb,_,_ = setup(frame+dt,w)
            v = vb-va
            yawv = math.atan2(-v.x,v.y) if v.length > 1e-6 else yaw
            steer = math.atan2(math.sin(yawv-yaw),math.cos(yawv-yaw)) if w["front"] else 0.
            if st["prev"] is not None:
                delta = p-st["prev"]
                direction = Vector((-math.sin(yawv), math.cos(yawv),0))
                sign = 1 if delta.dot(direction) >= 0 else -1
                d = sign*delta.length
                turn_before = st["turn"]
                st["turn"] -= d/w["radius"]
                st["travel"] += d
                st["min_delta"] = min(st["min_delta"], d)
                st["max_delta"] = max(st["max_delta"], abs(st["turn"]-turn_before))
            st["prev"] = p
            hub = w["hub"].copy()
            # Actual mesh support, not the bounding box or mode radius.
            # Grade removes the transverse road-plane component, so ignore its
            # pitch when measuring tire support in the wheel/road frame.
            support = wheel_footprint(w["tread"], st["turn"], 0, steer)
            target = -support
            pitch = Matrix.Rotation(grade,3,"X")
            base = pitch @ Vector((hub.x,hub.y,0))
            hub.z = (p.z - root.location.z - base.z + target) / max(.85,math.cos(grade))
            st["max_stance"] = max(st["max_stance"], abs(hub.z-w["hub"].z))
            w["steer"].location = hub
            w["steer"].rotation_euler.z = steer
            w["steer"].keyframe_insert("location",frame=frame)
            w["steer"].keyframe_insert("rotation_euler",frame=frame)
            w["spin"].rotation_euler.x = st["turn"]
            w["spin"].keyframe_insert("rotation_euler", frame=frame)
            st["frames"].append((frame,tuple(p),round(st["turn"],9),round(support,9),round(steer,9)))
    linear(root)
    for w in wheels.values():
        linear(w["steer"])
        linear(w["spin"])
    result = {}
    for k,w in wheels.items():
        st = state[k]
        result[w["tag"]] = {"radius_m":w["radius"],"distance_m":st["travel"],"rotations":-st["turn"]/(2*math.pi),
                            "end_slip_m": abs(st["travel"]+w["radius"]*st["turn"]),
                            "max_motion_radians_per_frame":2*st["max_delta"],
                            "minimum_half_frame_distance_m":st["min_delta"],
                            "max_stance_change_m":st["max_stance"],
                            "samples":st["frames"]}
    return result
