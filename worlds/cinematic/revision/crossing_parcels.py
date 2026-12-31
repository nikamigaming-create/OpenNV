"""Grade individual parcels from the footprints of the installed landmark meshes."""

from dataclasses import dataclass
from math import cos, sin
from statistics import median

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from crossing_rig import U, asset_instance, parts


@dataclass
class Parcel:
    asset: str
    label: str
    x: float
    y: float
    yaw: float
    scale: float
    bounds: tuple
    level: float
    approach: bool

    def local(self, x, y):
        dx, dy = x - self.x, y - self.y
        c, s = cos(self.yaw), sin(self.yaw)
        return c * dx + s * dy, -s * dx + c * dy

    def world(self, u, v):
        c, s = cos(self.yaw), sin(self.yaw)
        return self.x + c * u - s * v, self.y + s * u + c * v

    def edge_points(self, inset=0.):
        left, right, low, high = self.bounds
        left, right, low, high = left + inset, right - inset, low + inset, high - inset
        mid_u, mid_v = (left + right) / 2, (low + high) / 2
        return [self.world(u, v) for u, v in (
            (left, low), (mid_u, low), (right, low), (right, mid_v),
            (right, high), (mid_u, high), (left, high), (left, mid_v), (mid_u, mid_v),
        )]

    def distance(self, x, y):
        u, v = self.local(x, y)
        a, b, c, d = self.bounds
        return max(a - u, u - b, c - v, v - d, 0.)


def layout(center, ground, road):
    entries = [
        ('gasstop', 'Goodsprings original gas station', 63, -30, -.12, 1., True),
        ('dc_center', 'Foreground stone corner building', 1083, -36, -.34, .72, True),
        ('dc_brick', 'Capitol Post', 1124, -41, .44, .78, True),
        ('dc_row', 'Severed urban frontage', 1169, 45, .14, 1., True),
        ('dc_ruin', 'Dark industrial collapse', 1180, -163, .45, 1.3, False),
        ('dc_angles', 'Walled Pennsylvania avenue', 1239, 65, -.92, .93, False),
        ('dc_row', 'Capitol district frontage', 1281, -57, .31, .90, False),
        ('dc_gnr', 'Washington rubble frontage', 1255, 126, .12, .63, False),
        ('dc_capitol', 'Original Capitol dome', 1364, 125, -.22, .74, False),
        ('dc_monument', 'Original Washington Monument', 1414, -53, 0., .59, False),
    ]
    for index, (y, offset, yaw) in enumerate((
        (935, -28, .13), (954, 35, 3.17), (973, -26, -.22),
        (990, 27, 3.02), (1005, -31, .24), (1026, 32, 3.32),
        (1044, -33, -.16), (1064, 30, 3.24), (1091, 32, 3.10),
        (1116, 35, 2.98), (1159, -41, .17), (1208, -32, -.14),
    ), 1):
        entries.append(('dc_house', f'Springvale parcel {index:02d}', y, offset, yaw, .94, True))

    parcels = []
    for asset, label, y, offset, yaw, scale, approach in entries:
        vertices = [v for piece in parts(asset)['pieces'] for v in piece['vertices']]
        xs, ys = ([v[axis] * U * scale for v in vertices] for axis in range(2))
        bounds = min(xs) - .24, max(xs) + .24, min(ys) - .24, max(ys) + .24
        x = center(y) + offset
        parcel = Parcel(asset, label, x, y, yaw, scale, bounds, 0., approach)
        samples = parcel.edge_points()
        level = median(ground(px, py) for px, py in samples)
        if approach:
            level = max(road(x, y) - .48, min(level, road(x, y) + .62))
        parcel.level = level
        parcels.append(parcel)
    return parcels


def grade(parcels, x, y, natural, center, smooth):
    distance_to_road = abs(x - center(y))
    if distance_to_road < 6.8:
        return natural
    best_weight = 0.
    height = natural
    for parcel, px, py, rx, ry in parcels:
        if abs(y - py) > ry or abs(x - px) > rx:
            continue
        weight = (1. - smooth(max(0., parcel.distance(x, y) - 2.8) / 7.5))
        weight *= smooth((distance_to_road - 6.8) / 2.2)
        if weight > best_weight:
            best_weight = weight
            height = parcel.level
    return natural + (height - natural) * best_weight


def zones(parcels):
    result = []
    for parcel in parcels:
        points = parcel.edge_points()
        rx = max(abs(x - parcel.x) for x, _ in points) + 11.
        ry = max(abs(y - parcel.y) for _, y in points) + 11.
        result.append((parcel, parcel.x, parcel.y, rx, ry))
    return result


def build(parcels, terrain, batch, materials, center, road):
    tree = BVHTree.FromObject(terrain, bpy.context.evaluated_depsgraph_get())

    def terrain_z(x, y):
        hit, _, _, _ = tree.ray_cast(Vector((x, y, 240)), Vector((0, 0, -1)), 420)
        if hit is None:
            raise RuntimeError(f'Terrain ray missed at {(x, y)}')
        return hit.z

    foundations = {
        'west': batch('Goodsprings foundations', materials['concrete']),
        'east': batch('Capital foundations', materials['concrete']),
    }
    pavers = {
        'west': batch('Goodsprings drive / paved highway connection', materials['road_worn']),
        'east': batch('Springvale drives / paved highway connections', materials['road_worn']),
    }
    receipt = []
    for parcel in parcels:
        left, right, low, high = parcel.bounds
        xy = parcel.world((left + right) / 2, (low + high) / 2)
        sites = parcel.edge_points()
        heights = [terrain_z(x, y) for x, y in sites]
        top = parcel.level + .10
        bottom = min(min(heights) - .18, top - .29)
        if max(heights) - min(heights) > .59 or max(heights) > top + .09:
            raise AssertionError((parcel.label, 'ungraded footprint', parcel.level, heights))
        region = 'west' if parcel.y < 900 else 'east'
        foundations[region].box((*xy, (top + bottom) / 2), (right - left, high - low, top - bottom), parcel.yaw)
        asset_instance(parcel.asset, parcel.label, (parcel.x, parcel.y, top - .04), parcel.yaw, parcel.scale)

        if parcel.approach:
            road_side = min(sites[:-1], key=lambda p: abs(p[0] - center(p[1])))
            end_x, end_y = road_side
            sign = 1 if end_x > center(end_y) else -1
            start_y = end_y - 2.3
            start_x = center(start_y) + sign * 4.08
            links = []
            for j in range(26):
                t = j / 25
                x = start_x + (end_x - start_x) * t
                y = start_y + (end_y - start_y) * t
                points = []
                for lateral in (-1.05, 1.05):
                    yy = y + lateral
                    z = road(x, yy) + .018 if j == 0 else terrain_z(x, yy) + .035
                    if j == 25:
                        z = max(z, top + .01)
                    points.append((x, yy, z))
                links.append(tuple(points))
            pavers[region].ribbon(links)
        receipt.append({'building': parcel.label, 'samples': len(heights), 'terrain_min_m': min(heights),
                        'terrain_max_m': max(heights), 'foundation_bottom_m': bottom,
                        'foundation_top_m': top, 'road_approach': parcel.approach})
    for group in (foundations, pavers):
        group['west'].object()
        group['east'].object()['capital_only'] = True
    return receipt
