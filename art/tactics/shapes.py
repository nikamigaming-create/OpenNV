"""What the models of Fallout Tactics are put together from: rods, boards, sheets, bags, stones and branches.

Everything is measured in the units of the game's tiles, of which four make a metre. X goes to the upper right of the
game's picture, Y to the upper left and Z up; the front of a thing looks along -Y. Every face names the surface it is
made of, which the running game takes from config/classic-prop-models-v1.json.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

METRES = .25
SKY_RAYS = 20
SKY_REACH = 6
# How far from the corner of a flat face to its middle its light is looked for, and how close something has to be to lie on it.
WAY_IN = (.1, .2, .3, .4, .5, .6, .7, .8, .9)
COVER = .7


def turned(degrees, axis='Z'):
    return Matrix.Rotation(math.radians(degrees), 3, axis)


class Shape:
    def __init__(self, seed=1):
        self.points, self.faces = [], []
        self.chance = random.Random(seed)
        # The spot it stands on, for what reaches far beyond its foot or is one section of something. Otherwise it stands on the middle of its reach.
        self.foot = None
        # The shade of every corner, when it was cut from something larger.
        self.sky = self.tree = None

    # ---- the pieces ----------------------------------------------------------------------------------------------

    def face(self, corners, stuff, uv=None, smooth=False):
        self.faces.append((tuple(corners), stuff, uv or [(0, 0)] * len(corners), smooth))

    def add(self, points):
        first = len(self.points)
        self.points += [Vector(point) for point in points]
        return first

    def box(self, centre, size, stuff, turn=None, taper=1):
        """A board or block. Its grain runs along its longest side. The taper makes its top smaller."""
        centre, half = Vector(centre), Vector(size) / 2
        turn = turn or Matrix.Identity(3)
        corners = [Vector((x * half.x * (taper if z > 0 else 1), y * half.y * (taper if z > 0 else 1), z * half.z)) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
        long = max(range(3), key=lambda axis: half[axis])
        shift = self.chance.random() * 9
        for side in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            flat = [axis for axis in range(3) if len({round(corners[c][axis], 6) for c in side}) > 1]
            along = long if long in flat else flat[0]
            across = next((axis for axis in flat if axis != along), flat[-1])
            first = self.add(centre + turn @ corners[c] for c in side)
            self.face(range(first, first + 4), stuff, [(corners[c][along] * METRES + shift, corners[c][across] * METRES + shift) for c in side])

    def block(self, centre, size, stuff, edge=.1, turn=None, worn=None):
        """A box whose edges are taken off, so that they catch the light. They can be of another stuff, as where paint wears away."""
        centre, half, turn = Vector(centre), Vector(size) / 2, turn or Matrix.Identity(3)
        edge = min(edge, *(h * .8 for h in half))
        signs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        corner = {(sign, axis): Vector(sign[a] * (half[a] - (0 if a == axis else edge)) for a in range(3)) for sign in signs for axis in range(3)}
        shift = self.chance.random() * 9
        long = max(range(3), key=lambda axis: half[axis])

        def plate(keys, stuff):
            corners = [corner[key] for key in keys]
            out = (corners[1] - corners[0]).cross(corners[2] - corners[0])
            if out.dot(sum(corners, Vector())) < 0:
                corners.reverse()
            flat = max(range(3), key=lambda axis: abs(out[axis]))
            along = long if long != flat else (flat + 1) % 3
            across = 3 - flat - along
            first = self.add(centre + turn @ c for c in corners)
            self.face(range(first, first + len(corners)), stuff, [(c[along] * METRES + shift, c[across] * METRES + shift) for c in corners])

        for axis in range(3):
            one, two = (axis + 1) % 3, (axis + 2) % 3
            for side in (-1, 1):
                around = [next(sign for sign in signs if (sign[axis], sign[one], sign[two]) == (side, a, b)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                plate([(sign, axis) for sign in around], stuff)
            for a in (-1, 1):
                for b in (-1, 1):
                    low, high = (next(sign for sign in signs if (sign[axis], sign[one], sign[two]) == (side, a, b)) for side in (-1, 1))
                    plate([(low, one), (high, one), (high, two), (low, two)], worn or stuff)
        for sign in signs:
            plate([(sign, axis) for axis in range(3)], worn or stuff)

    def rod(self, path, radius, stuff, sides=6, closed=True, squash=1):
        """A pipe, wire, trunk or branch along a line. The radius is one number or one for every point."""
        path = [Vector(point) for point in path]
        radii = list(radius) if isinstance(radius, (list, tuple)) else [radius] * len(path)
        way = (path[1] - path[0]).normalized()
        side = way.cross(Vector((0, 0, 1)) if abs(way.z) < .9 else Vector((1, 0, 0))).normalized()
        rings, run = [], 0
        for at, point in enumerate(path):
            ahead = (path[min(at + 1, len(path) - 1)] - path[max(at - 1, 0)]).normalized()
            side = (side - ahead * side.dot(ahead)).normalized()
            up = ahead.cross(side)
            run += (point - path[at - 1]).length if at else 0
            rings.append((self.add(point + (side * math.cos(math.tau * s / sides) + up * math.sin(math.tau * s / sides) * squash) * radii[at] for s in range(sides)), run))
        round_ = math.tau * max(radii) * METRES
        for (one, start), (two, end) in zip(rings, rings[1:]):
            for s in range(sides):
                t = (s + 1) % sides
                self.face((one + s, one + t, two + t, two + s), stuff,
                          [(start * METRES, s / sides * round_), (start * METRES, (s + 1) / sides * round_), (end * METRES, (s + 1) / sides * round_), (end * METRES, s / sides * round_)], True)
        if closed:
            self.face([rings[0][0] + s for s in reversed(range(sides))], stuff)
            self.face([rings[-1][0] + s for s in range(sides)], stuff)

    def drum(self, foot, profile, stuff, sides=16, turn=None, squash=1):
        """Something turned round an upright axis: pairs of a height and a radius from the bottom to the top."""
        foot, turn = Vector(foot), turn or Matrix.Identity(3)
        rings = [self.add(foot + turn @ Vector((math.cos(math.tau * s / sides) * r, math.sin(math.tau * s / sides) * r * squash, h)) for s in range(sides)) for h, r in profile]
        for (one, (low, a)), (two, (high, b)) in zip(zip(rings, profile), zip(rings[1:], profile[1:])):
            steep = abs(high - low) + abs(a - b)
            for s in range(sides):
                t = (s + 1) % sides
                self.face((one + s, one + t, two + t, two + s), stuff, [(low * METRES, s * .1), (low * METRES, s * .1 + .1), ((low + steep) * METRES, s * .1 + .1), ((low + steep) * METRES, s * .1)], True)
        self.face([rings[0] + s for s in reversed(range(sides))], stuff)
        self.face([rings[-1] + s for s in range(sides)], stuff)

    def sheet(self, grid, thick, stuff, holes=()):
        """A thin plate over a grid of points, seen from both sides. Squares named in holes are rusted away."""
        rows, columns = len(grid), len(grid[0])
        grid = [[Vector(point) for point in row] for row in grid]

        def normal(r, c):
            along = grid[r][min(c + 1, columns - 1)] - grid[r][max(c - 1, 0)]
            up = grid[min(r + 1, rows - 1)][c] - grid[max(r - 1, 0)][c]
            return along.cross(up).normalized()

        faces = [self.add(grid[r][c] + normal(r, c) * thick * side for r in range(rows) for c in range(columns)) for side in (.5, -.5)]
        kept = {(r, c) for r in range(rows - 1) for c in range(columns - 1)} - set(holes)
        for r, c in kept:
            a, b, d, e = r * columns + c, r * columns + c + 1, (r + 1) * columns + c + 1, (r + 1) * columns + c
            uv = [(grid[i // columns][i % columns].z * METRES, i % columns * .08) for i in (a, b, d, e)]
            self.face([faces[0] + i for i in (a, b, d, e)], stuff, uv, True)
            self.face([faces[1] + i for i in (e, d, b, a)], stuff, uv[::-1], True)
            for near, (one, two) in (((r - 1, c), (b, a)), ((r + 1, c), (e, d)), ((r, c - 1), (a, e)), ((r, c + 1), (d, b))):
                if near not in kept:
                    self.face((faces[0] + one, faces[0] + two, faces[1] + two, faces[1] + one), stuff)

    def bag(self, centre, length, width, height, stuff, turn=None, sag=0):
        """A sack filled with sand, flat below, round above and gathered at both ends."""
        centre, turn = Vector(centre), turn or Matrix.Identity(3)
        sides, spans = 10, 7
        rings = []
        for at in range(spans + 1):
            share = at / spans * 2 - 1
            full = (1 - abs(share) ** 5) ** .5 * .82 + .18
            ring = []
            for s in range(sides):
                angle = math.tau * s / sides
                across, up = math.cos(angle), math.sin(angle)
                across, up = math.copysign(abs(across) ** .7, across), math.copysign(abs(up) ** .75, up)
                bump = 1 + self.chance.uniform(-.05, .05)
                ring.append(centre + turn @ Vector((share * length / 2, across * width / 2 * (full * .5 + .5) * bump, up * height / 2 * full * bump - sag * (1 - share * share))))
            rings.append(self.add(ring))
        for at, (one, two) in enumerate(zip(rings, rings[1:])):
            for s in range(sides):
                t = (s + 1) % sides
                u, v = length / spans * METRES, width / 3 * METRES
                self.face((one + t, two + t, two + s, one + s), stuff, [(at * u, s * v + v), (at * u + u, s * v + v), (at * u + u, s * v), (at * u, s * v)], True)
        self.face([rings[0] + s for s in reversed(range(sides))], stuff)
        self.face([rings[-1] + s for s in range(sides)], stuff)

    def stone(self, centre, size, stuff, rough=.2, fine=2, seed=None, foot=None):
        """A rock. Rough says how far it is from an egg. It is cut flat where it goes below the foot."""
        seed = self.chance.random() * 99 if seed is None else seed
        points, faces = globe(fine)
        size = Vector(size) / 2
        out = []
        for p in points:
            far = 1 + rough * (noise.noise(p * 1.3 + Vector((seed, 0, 0))) * 1.2 + noise.noise(p * 3.1 + Vector((0, seed, 0))) * .5 + noise.noise(p * 6.7 + Vector((0, 0, seed))) * .22)
            q = Vector(centre) + Vector((p.x * size.x, p.y * size.y, p.z * size.z)) * far
            if foot is not None:
                q.z = max(q.z, foot)
            out.append(q)
        first = self.add(out)
        for f in faces:
            self.face([first + i for i in f], stuff, None, True)

    def skull(self, centre, size, turn=None, stuff='bone', dark='black'):
        """A skull that looks along -Y."""
        centre, turn = Vector(centre), turn or Matrix.Identity(3)
        points, faces = globe(2)
        out = []
        for p in points:
            q = Vector((p.x * .4, p.y * .5, p.z * .42 + .1))
            if p.y < -.2 and p.z < .25:
                q.x *= .8
                q.z *= 1.25
                q.z -= .1
            if p.z < -.5:
                q.x *= .75
                q.y *= .85
            out.append(centre + turn @ (q * size))
        first = self.add(out)
        for f in faces:
            self.face([first + i for i in f], stuff, None, True)
        for x in (-.17, .17):
            self.stone(centre + turn @ (Vector((x, -.4, .07)) * size), Vector((.21, .16, .19)) * size, dark, 0, 1)
        self.stone(centre + turn @ (Vector((0, -.44, -.12)) * size), Vector((.1, .12, .13)) * size, dark, 0, 1)
        self.box(centre + turn @ (Vector((0, -.32, -.36)) * size), Vector((.36, .26, .1)) * size, stuff, turn)
        self.box(centre + turn @ (Vector((0, -.4, -.29)) * size), Vector((.28, .12, .05)) * size, dark, turn)

    def cut(self, low, high):
        """Keeps only what lies between two corners of a box. What was cut stays open, for the next section closes it."""
        for axis in range(3):
            for edge, side in ((low[axis], 1), (high[axis], -1)):
                points, sky, faces, made = list(self.points), list(self.sky), [], {}

                def crossing(one, two):
                    key = (min(one, two), max(one, two))
                    if key not in made:
                        a, b = (self.points[i] for i in key)
                        share = (edge - a[axis]) / (b[axis] - a[axis])
                        points.append(a.lerp(b, share))
                        sky.append(sky[key[0]] + (sky[key[1]] - sky[key[0]]) * share)
                        made[key] = len(points) - 1
                    return made[key]

                for corners, stuff, uv, smooth in self.faces:
                    inside = [(self.points[c][axis] - edge) * side >= -1e-6 for c in corners]
                    if not any(inside):
                        continue
                    if all(inside):
                        faces.append((corners, stuff, uv, smooth))
                        continue
                    kept, laid = [], []
                    for at, corner in enumerate(corners):
                        after = (at + 1) % len(corners)
                        if inside[at]:
                            kept.append(corner)
                            laid.append(uv[at])
                        if inside[at] != inside[after]:
                            a, b = self.points[corner][axis], self.points[corners[after]][axis]
                            share = (edge - a) / (b - a)
                            kept.append(crossing(corner, corners[after]))
                            laid.append(tuple(u + (v - u) * share for u, v in zip(uv[at], uv[after])))
                    if len(kept) > 2:
                        faces.append((tuple(kept), stuff, laid, smooth))
                self.points, self.sky, self.faces = points, sky, faces
        used = sorted({c for corners, *_ in self.faces for c in corners})
        number = {old: new for new, old in enumerate(used)}
        self.points, self.sky = [self.points[c] for c in used], [self.sky[c] for c in used]
        self.faces = [(tuple(number[c] for c in corners), stuff, uv, smooth) for corners, stuff, uv, smooth in self.faces]

    # ---- the whole -----------------------------------------------------------------------------------------------

    def open_sky(self):
        """How much of the sky each corner sees. Its shade is painted into the model."""
        sees, normals = self.sky_seen(), [Vector() for _ in self.points]
        for corners, *_ in self.faces:
            a, b, c = (self.points[i] for i in corners[:3])
            way = (b - a).cross(c - a)
            for i in corners:
                normals[i] += way
        return [sees(point, way.normalized() if way.length > 0 else Vector((0, 0, 1))) for point, way in zip(self.points, normals)]

    def face_sky(self, sees, corners):
        """The same for the corners of a flat face. Something may stand on a corner, so its light is measured at the first free spot on the way to the middle."""
        spots = [self.points[i] for i in corners]
        middle = sum(spots, Vector()) / len(spots)
        way = sum(((spots[i] - middle).cross(spots[i - len(spots) + 1] - middle) for i in range(len(spots))), Vector())
        way = way.normalized() if way.length > 0 else Vector((0, 0, 1))

        def light(spot):
            inward = [spot.lerp(middle, share) for share in WAY_IN]
            free = next((at for at in inward if self.tree.ray_cast(at + way * .04, way, COVER)[0] is None), inward[-1])
            return sees(free, way)

        return [light(spot) for spot in spots]

    def sky_seen(self):
        """Tells how much of the sky a point sees that lies on a surface facing some way."""
        tree = self.tree = BVHTree.FromPolygons(self.points, [f[0] for f in self.faces])
        rays = [Vector((math.sqrt(1 - z * z) * math.cos(i * 2.39996), math.sqrt(1 - z * z) * math.sin(i * 2.39996), z)) for i in range(SKY_RAYS) for z in [1 - (i + .5) / SKY_RAYS]]

        def sees(point, way):
            start, free, all_ = point + way * .04, 0, 0
            for ray in rays:
                weight = ray.dot(way) + .35
                if weight <= 0:
                    continue
                all_ += weight
                hit = tree.ray_cast(start, ray, SKY_REACH)
                free += weight if hit[0] is None else weight * min(1, hit[3] / SKY_REACH) * .6
            low = .75 + .25 * min(1, max(0, point.z) / .8)
            return (free / all_ if all_ else .35) * low

        return sees

    def save(self, name, folder):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([p * METRES for p in self.points], [], [f[0] for f in self.faces])
        stuffs = list(dict.fromkeys(f[1] for f in self.faces))
        for stuff in stuffs:
            material = bpy.data.materials.get(stuff) or bpy.data.materials.new(stuff)
            material.use_nodes = True
            surface = material.node_tree.nodes['Principled BSDF']
            glow = GLOWS.get(stuff)
            surface.inputs['Base Color'].default_value = (*(glow or PLAIN.get(stuff, (.3, .27, .22))), 1)
            surface.inputs['Roughness'].default_value = .9
            if glow:
                surface.inputs['Emission Color'].default_value = (*glow, 1)
                surface.inputs['Emission Strength'].default_value = 3
            mesh.materials.append(material)
        uv, sky, sees = mesh.uv_layers.new(name='UVMap').data, self.sky or self.open_sky(), None if self.sky else self.sky_seen()
        shade = mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER').data
        for polygon, (corners, stuff, at, smooth) in zip(mesh.polygons, self.faces):
            polygon.material_index, polygon.use_smooth = stuffs.index(stuff), smooth
            light = self.face_sky(sees, corners) if sees and not smooth else [sky[corner] for corner in corners]
            for loop, place, bright in zip(polygon.loop_indices, at, light):
                uv[loop].uv = place
                shade[loop].color = (bright, .25, 0, 1)
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(thing)
        for other in bpy.context.selected_objects:
            other.select_set(False)
        thing.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f'{folder}/{name}.glb', use_selection=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_animations=False)
        size = [max(p[a] for p in self.points) - min(p[a] for p in self.points) for a in range(3)]
        print('MADE', name, sum(len(f[0]) - 2 for f in self.faces), 'triangles', ' x '.join(f'{s:.1f}' for s in size))
        thing.hide_render = True
        return thing


GLOWS = {'flame_core': (1, .62, .16), 'flame_edge': (1, .23, .03), 'lamp_lit': (1, .78, .45), 'screen_blue': (.08, .4, .55), 'screen_green': (.06, .3, .12), 'screen_grey': (.16, .2, .19), 'screen_teal': (.03, .5, .28), 'spark': (.55, .6, 1), 'lamp_red': (.8, .03, .02)}
PLAIN = {'black': (.012, .011, .01)}
_globes = {}


def globe(fine):
    """The corners and triangles of a ball."""
    if fine in _globes:
        return _globes[fine]
    gold = (1 + 5 ** .5) / 2
    points = [Vector(p).normalized() for p in ((-1, gold, 0), (1, gold, 0), (-1, -gold, 0), (1, -gold, 0), (0, -1, gold), (0, 1, gold), (0, -1, -gold), (0, 1, -gold), (gold, 0, -1), (gold, 0, 1), (-gold, 0, -1), (-gold, 0, 1))]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(fine):
        middle, finer = {}, []

        def half(a, b):
            key = (min(a, b), max(a, b))
            if key not in middle:
                middle[key] = len(points)
                points.append(((points[a] + points[b]) / 2).normalized())
            return middle[key]

        for a, b, c in faces:
            ab, bc, ca = half(a, b), half(b, c), half(c, a)
            finer += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = finer
    _globes[fine] = points, faces
    return _globes[fine]
