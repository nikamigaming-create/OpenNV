"""Build the isolated Springvale parcel revision using the accepted trailer stage."""

import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SOURCE = Path(__file__).resolve().parent
REVISION = SOURCE.parent / "revision"
sys.path[:0] = [str(REVISION), str(REVISION.parent)]
os.environ.setdefault(
    "WASTES_CINEMATIC_OUTPUT",
    str(SOURCE.parents[2] / "local/worlds/work/cinematic/capital-approach"),
)

import build_crossing
import crossing_world as world
from crossing_parcels import build as build_original, grade as grade_original, layout as layout_original
from crossing_rig import U, asset_instance, parts

# Mesh metres before the instance's uniform scale. The lowest vertices form the
# foundation skirt. The verandah is a horizontal face at -0.79. Both blue door
# frames lie on x=2.63 with lower trim at 0.186.
PORCH_Z = -.790
DOOR_Z = .186
PORCH_V = -6.0
ENTRY_HALF_WIDTH = 1.42
BURIAL = .43
WALK_HALF_WIDTH = 1.05
# Exact rubble placements with triangle intersections against the houses.
# The stock rubble meshes and the other placed instances stay in the stage.
HOUSE_DEBRIS_CLASHES = {
    "Capital masonry collapse.001": ("dc_rubble", 9),
    "Capital masonry collapse.005": ("dc_chunk", 9),
    "Capital masonry collapse.023": ("dc_rubble", 12),
    "Capital masonry collapse.034": ("dc_chunk", 7),
    "Capital masonry collapse.037": ("dc_rubble", 6),
    "Capital masonry collapse.041": ("dc_rubble", 11),
}


def supports():
    vertices = [v for mesh in parts("dc_house")["pieces"] for v in mesh["vertices"]]
    low = min(v[2] for v in vertices) * U
    skirt = [v for v in vertices if v[2] * U < low + .015]
    return low, tuple((min(v[i] for v in skirt) * U, max(v[i] for v in skirt) * U) for i in range(2))


def entry(p, center):
    """Road shoulder and pad in the frontage direction of the native porch."""
    end = Vector(p.world(4.95 * p.scale, PORCH_V * p.scale))
    side = 1 if end.x > center(end.y) else -1
    start = Vector((center(end.y) + side * 6.38, end.y))
    return start, end


def layout(center, ground, road):
    parcels = layout_original(center, ground, road)
    _, ((left, right), (low, high)) = supports()
    for p in parcels:
        if p.asset != "dc_house":
            continue
        dx = (center(p.y + .1) - center(p.y - .1)) / .2
        side = 1 if p.x > center(p.y) else -1
        p.yaw = -math.atan(dx) + (math.pi if side > 0 else 0)
        p.bounds = (left * p.scale - .12, right * p.scale + .12,
                    low * p.scale - .12, high * p.scale + .12)
        start, _ = entry(p, center)
        p.level = road(start.x, start.y) - .10
    return parcels


def grade(parcels, x, y, natural, center, smooth):
    height = grade_original(parcels, x, y, natural, center, smooth)
    road_distance = abs(x - center(y))
    if road_distance < 6.45:
        return height
    for parcel, _, py, _, _ in parcels:
        if parcel.asset != "dc_house" or abs(y - py) > 13:
            continue
        start, end = entry(parcel, center)
        across = abs(y - start.y)
        if across > 6:
            continue
        t = (x - start.x) / (end.x - start.x)
        if not 0 <= t <= 1:
            continue
        shoulder = world.road_height(start.x, start.y) - .04
        walk_grade = shoulder + (parcel.level - shoulder) * smooth(t)
        weight = (1 - smooth((across - 2.0) / 4.0)) * smooth((road_distance - 6.45) / 2.1)
        height += (walk_grade - height) * weight
    return height


def profile_solid(batch, parcel, tread, lo, hi, bottom):
    """Build a closed stepped profile with a continuous set of risers."""
    contour = [(tread[0][0], bottom), *tread, (tread[-1][0], bottom)]
    points = [(*parcel.world(x, v), z) for v in (lo, hi) for x, z in contour]
    n = len(contour)
    batch.mesh(points,
               [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
               + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)])


def stairs(batch, p, porch, door):
    """Six equal risers up from the native porch to the two recessed doors."""
    start, stop = 4.28 * p.scale, 2.641 * p.scale
    total_rise = door - .018 - porch
    profile = [(start, porch)]
    for idx in range(6):
        x = start + (stop - start) * (idx + 1) / 6
        previous = profile[-1][0]
        h = porch + total_rise * (idx + 1) / 6
        profile.extend(((previous, h), (x, h)))
    lo, hi = ((PORCH_V + offset) * p.scale for offset in (-ENTRY_HALF_WIDTH, ENTRY_HALF_WIDTH))
    profile_solid(batch, p, profile, lo, hi, porch - .045)
    profile_solid(batch, p, [(4.65 * p.scale, porch), (4.45 * p.scale, porch)],
                  lo, hi, p.level - .035)
    return total_rise / 6


def walk_ribbon(batch, p, center, road, terrain_z):
    start, end = entry(p, center)
    # Build the apron to a point just beyond the grading margin, then meet the
    # full width of the stair axis in front of the two native doors.
    landing = Vector(p.world(4.45 * p.scale, PORCH_V * p.scale))
    core = [(start.lerp(end, i / 32), Vector((0, WALK_HALF_WIDTH))) for i in range(33)]
    along = Vector((-math.sin(p.yaw), math.cos(p.yaw)))
    core.append((landing, along * (ENTRY_HALF_WIDTH * p.scale)))
    links = []
    for i, (xy, side) in enumerate(core):
        sites = (xy - side, xy + side)
        points = []
        for pos in sites:
            z = terrain_z(*pos) + .022
            if i == 0:
                z = road(*pos) - .022
            if i == len(core) - 1:
                z = p.level + .025
            points.append((*pos, z))
        links.append(tuple(points))
    if end.x > start.x:
        links = [tuple(reversed(pair)) for pair in links]
    batch.ribbon(links)
    return links


def build(parcels, terrain, batch, materials, center, road):
    other = [p for p in parcels if p.asset != "dc_house"]
    receipt = build_original(other, terrain, batch, materials, center, road)
    tree = BVHTree.FromObject(terrain, bpy.context.evaluated_depsgraph_get())

    def terrain_z(x, y):
        hit, _, _, _ = tree.ray_cast(Vector((x, y, 240)), Vector((0, 0, -1)), 420)
        if hit is None:
            raise RuntimeError(f"No terrain under Springvale at {(x, y)}")
        return hit.z

    treads = batch("Springvale / porch steps", materials["concrete"])
    walks = batch("Springvale / shoulder walks", materials["road_worn"])
    mesh_bottom, footprint = supports()
    for p in parcels:
        if p.asset != "dc_house":
            continue
        bottom = p.level - BURIAL
        house = asset_instance(p.asset, p.label, (p.x, p.y, bottom), p.yaw, p.scale)
        house["capital_only"] = True
        house["foundation_datum_m"] = p.level
        house["foundation_bottom_m"] = bottom
        limits = [(a * p.scale, b * p.scale) for a, b in footprint]
        probes = [
            terrain_z(*p.world(x, y))
            for x in [limits[0][0] + (limits[0][1] - limits[0][0]) * i / 4 for i in range(5)]
            for y in [limits[1][0] + (limits[1][1] - limits[1][0]) * i / 4 for i in range(5)]
        ]
        porch = bottom + (PORCH_Z - mesh_bottom) * p.scale
        door = bottom + (DOOR_Z - mesh_bottom) * p.scale
        if min(probes) - bottom < .15 or max(probes) > porch - .06:
            raise RuntimeError(f"{p.label}: unseated skirt or buried porch {min(probes):.3f}..{max(probes):.3f}, base {bottom:.3f}, porch {porch:.3f}")
        rise = stairs(treads, p, porch, door)
        links = walk_ribbon(walks, p, center, road, terrain_z)
        receipt.append({"building": p.label, "mesh": "SuburbanHouse01.nif", "samples": len(probes),
                        "terrain_min_m": min(probes), "terrain_max_m": max(probes),
                        "skirt_burial_min_m": min(probes) - bottom, "porch_clearance_m": porch - max(probes),
                        "wall_pitch_degrees": 0, "wall_roll_degrees": 0,
                        "stair_rise_m": rise, "threshold_clearance_m": .018,
                        "porch_above_walk_m": porch - links[-1][0][2], "walk_stations": len(links)})
    treads.object()["capital_only"] = True
    walks.object()["capital_only"] = True
    for name, (asset, _) in HOUSE_DEBRIS_CLASHES.items():
        debris = bpy.context.scene.objects[name]
        assert debris.instance_collection.name == f"LOCAL LIBRARY / {asset}", name
        bpy.data.objects.remove(debris, do_unlink=True)
    return receipt


if __name__ == "__main__":
    world.parcel_layout = layout
    world.parcel_grade = grade
    world.build_parcels = build
    build_crossing.main()
