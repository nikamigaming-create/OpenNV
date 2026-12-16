"""Verify a matched Blender approach and render matched close inspection stills."""

import argparse
import hashlib
import json
from pathlib import Path
from struct import pack
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

FRAMES = range(520, 763)
HOUSE_PREFIX = "Springvale parcel "
ROADSTER = "ACTUAL ROADSTER / distance-driven rig"
ROAD = ("Asphalt route / cross-continental", "Shoulder spread under crumbled west and east margins")
CLOSE_VIEWS = ((7, 560, 1), (9, 690, -1))


def pose(obj):
    return [round(value, 6) for row in obj.matrix_world for value in row]


def mesh_hash(obj):
    fingerprint = hashlib.sha256()
    for vertex in obj.data.vertices:
        fingerprint.update(pack("<3f", *vertex.co))
    for polygon in obj.data.polygons:
        fingerprint.update(pack("<I", len(polygon.vertices)))
        fingerprint.update(pack(f"<{len(polygon.vertices)}I", *polygon.vertices))
    return fingerprint.hexdigest()


def bounds(obj):
    points = [vertex.co for mesh in obj.instance_collection.objects for vertex in mesh.data.vertices]
    limits = [(min(v[i] for v in points), max(v[i] for v in points)) for i in range(3)]
    return [obj.matrix_world @ Vector((x, y, z)) for x in limits[0] for y in limits[1] for z in limits[2]]


def enters_frustum(scene, camera, corners):
    projected = [world_to_camera_view(scene, camera, corner) for corner in corners]
    if all(p.z < camera.data.clip_start or p.z > camera.data.clip_end for p in projected):
        return False
    return all(min(p[i] for p in projected) <= 1 and max(p[i] for p in projected) >= 0 for i in (0, 1))


def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    s = bpy.context.scene
    s.frame_set(530)
    houses = [s.objects[f"{HOUSE_PREFIX}{index:02d}"] for index in range(1, 13)]
    for house in houses:
        up = house.matrix_world.to_3x3() @ Vector((0, 0, 1))
        assert abs(up.x) + abs(up.y) < 1e-6 and up.z > 0, house.name
    extents = {h.name: bounds(h) for h in houses}
    sample = []
    visibility = {h.name: [] for h in houses}
    for frame in FRAMES:
        s.frame_set(frame)
        camera = s.camera
        sample.append((frame, camera.name, camera.data.lens, camera.data.clip_start, camera.data.clip_end,
                       pose(camera), pose(s.objects[ROADSTER])))
        for house in houses:
            assert house.hide_render == (frame < 530), (house.name, frame)
            if not house.hide_render and enters_frustum(s, camera, extents[house.name]):
                visibility[house.name].append(frame)
    roads = {name: mesh_hash(s.objects[name]) for name in ROAD}
    return sample, roads, {name: runs(frames) for name, frames in visibility.items()}


def runs(frames):
    spans = []
    for frame in frames:
        if spans and frame == spans[-1][1] + 1:
            spans[-1][1] = frame
        else:
            spans.append([frame, frame])
    return spans


def close_poses(baseline):
    bpy.ops.wm.open_mainfile(filepath=str(baseline))
    s = bpy.context.scene
    cameras = []
    for number, _, side in CLOSE_VIEWS:
        p = s.objects[f"{HOUSE_PREFIX}{number:02d}"].location
        eye = Vector((p.x + side * 15, p.y - 12.5, p.z + 3.9))
        target = Vector((p.x + side * .8, p.y - 5.8, p.z + 1.65))
        cameras.append((eye, (target - eye).to_track_quat("-Z", "Y").to_euler()))
    return cameras


def close_stills(path, cameras, label, output):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    s = bpy.context.scene
    s.render.resolution_percentage = 67
    s.render.use_motion_blur = False
    s.eevee.taa_render_samples = 22
    s.timeline_markers.clear()
    for (number, frame, _), (eye, rotation) in zip(CLOSE_VIEWS, cameras):
        s.frame_set(frame)
        for effect in s.objects:
            if effect.name.startswith(("Roadster tread dust", "Capital / distant dust")):
                effect.hide_render = True
        data = bpy.data.cameras.new("Ground-contact inspection")
        data.lens = 35
        camera = bpy.data.objects.new(data.name, data)
        s.collection.objects.link(camera)
        camera.location, camera.rotation_euler = eye, rotation
        s.camera = camera
        s.render.filepath = str(output / f"parcel-{number:02d}-{label}.jpg")
        bpy.ops.render.render(write_still=True)


def debris_intersections(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    objects = bpy.context.scene.objects

    def evaluated_geometry(obj):
        points, faces = [], []
        for child in obj.instance_collection.objects:
            offset = len(points)
            transform = obj.matrix_world @ child.matrix_world
            points.extend(transform @ vertex.co for vertex in child.data.vertices)
            faces.extend(tuple(offset + v for v in face.vertices) for face in child.data.polygons)
        extents = tuple((min(p[i] for p in points), max(p[i] for p in points)) for i in range(3))
        return extents, BVHTree.FromPolygons(points, faces)

    debris = {o.name: evaluated_geometry(o) for o in objects if o.name.startswith("Capital masonry collapse")}
    collisions = []
    for house in (o for o in objects if o.name.startswith(HOUSE_PREFIX)):
        house_extents, house_tree = evaluated_geometry(house)
        for name, (debris_extents, debris_tree) in debris.items():
            if any(a[1] < b[0] or b[1] < a[0] for a, b in zip(house_extents, debris_extents)):
                continue
            intersections = house_tree.overlap(debris_tree)
            if intersections:
                collisions.append({"house": house.name, "debris": name, "overlap_pairs": len(intersections)})
    return len(debris), collisions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--close-stills", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)

    baseline, route, before = snapshot(args.baseline)
    candidate, new_route, after = snapshot(args.candidate)
    assert baseline == candidate, "Stock shot camera or Roadster transforms changed"
    assert route == new_route, "The asphalt or shoulder mesh changed"
    before_debris, before_collisions = debris_intersections(args.baseline)
    after_debris, after_collisions = debris_intersections(args.candidate)
    assert not after_collisions, after_collisions
    receipt = {
        "evaluation": "Blender scene, integer frames at 30 fps",
        "first_frame": FRAMES.start, "last_frame": FRAMES.stop - 1,
        "identical_camera_and_roadster_frames": len(candidate),
        "identical_road_mesh_sha256": route,
        "springvale_stages": {"hidden_until_frame": 529, "visible_from_frame": 530,
                             "last_frame_checked": 762, "second_camera_cut": 660},
        "house_bounds_intersect_frustum_before": before,
        "house_bounds_intersect_frustum_after": after,
        "house_debris_overlap_before": before_collisions,
        "house_debris_overlap_after": after_collisions,
        "debris_instances_before_and_after": [before_debris, after_debris],
        "visibility_scope": "Visibility tracks and bounding frustum only. Renders resolve occlusion.",
        "camera_at_start_and_cuts": {item[0]: item[1] for item in candidate
                                     if item[0] in (520, 530, 660)},
    }
    (args.output / "camera-and-visibility.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Matched {len(candidate)} camera and Roadster poses, verified 12 house tracks and both road meshes.")
    if args.close_stills:
        cameras = close_poses(args.baseline)
        close_stills(args.baseline, cameras, "before", args.output)
        close_stills(args.candidate, cameras, "after", args.output)


if __name__ == "__main__":
    main()

