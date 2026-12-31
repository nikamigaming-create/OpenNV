"""A way on foot through a Fallout Tactics land, over the plugin's own path triangles.

    python worlds/tests/tactics_route.py D:/.../built-tactics 1 -1300 -3100
"""
import heapq
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic.target import OWN
from worlds.plugin_records import body, fields, records
from worlds.tactics.build import BLOCK, PLUGIN, WORLD

TRIANGLE = np.dtype([('corners', '<i2', 3), ('next', '<i2', 3), ('flags', '<u4')])
OUTSIDE = np.dtype([('kind', '<u4'), ('mesh', '<u4'), ('triangle', '<u2')])


def passed(previous, current, portal, radius=68):
    """Did the observed player segment pass near a linked triangle edge?"""
    a, b = np.asarray(previous, float), np.asarray(current, float)
    p = np.asarray(portal, float)
    d = b - a
    length = float(d[:2] @ d[:2])
    t = min(1., max(0., float((p[:2] - a[:2]) @ d[:2]) / length)) if length else 1.
    offset = a + t*d - p
    return float(offset[:2] @ offset[:2]) < radius**2 and abs(offset[2]) < radius


def surfaces(plugin, land=None, cells=()):
    """The walkable surfaces of one Tactics land, or of these cells of any plugin (their numbers without the plugin's place in the load order)."""
    world, blob, meshes = land and OWN | land * BLOCK | WORLD, plugin.read_bytes(), {}
    for tag, form, flags, at, size, where in records(blob):
        if tag != b'NAVM' or land and not any(level[0] == 1 and int.from_bytes(level[1], 'little') == world for level in where): continue
        row = dict(fields(body(blob, flags, at, size)))
        if not land and int.from_bytes(row[b'DATA'][:3], 'little') not in cells: continue
        meshes[form] = np.frombuffer(row[b'NVVX'], '<f4').reshape(-1, 3), np.frombuffer(row[b'NVTR'], TRIANGLE), np.frombuffer(row.get(b'NVEX', b''), OUTSIDE)
    return meshes


class Routes:
    """The path triangles of one place, and which one leads to which other."""

    def __init__(self, meshes):
        self.corners = {(form, n): points[triangle['corners']] for form, (points, triangles, _) in meshes.items() for n, triangle in enumerate(triangles)}
        self._keys = tuple(self.corners)
        self._vertices = np.array(list(self.corners.values()), dtype=np.float64)
        if not self._keys:
            raise ValueError('No navigation triangles here')
        self._centres = self._vertices.mean(axis=1)
        self.ways = {}
        for form, (points, triangles, outside) in meshes.items():
            for n, triangle in enumerate(triangles):
                ways = self.ways[form, n] = []
                for side in range(3):
                    other = int(triangle['next'][side])
                    if other < 0: continue
                    middle = points[triangle['corners'][[side, (side + 1) % 3]]].mean(0)
                    ways.append(((int(outside[other]['mesh']), int(outside[other]['triangle'])) if triangle['flags'] >> side & 1 else (form, other), middle))

    def under(self, spot):
        """The triangle somebody at this spot stands on, or else the nearest."""
        dx = self._vertices[:, :, 0] - spot[0]
        dy = self._vertices[:, :, 1] - spot[1]
        signed = dx * np.roll(dy, -1, axis=1) - dy * np.roll(dx, -1, axis=1)
        area = signed.sum(axis=1)
        inside = ((signed.min(axis=1) >= 0) | (signed.max(axis=1) <= 0)) & (area != 0)
        distance = np.hypot(self._centres[:, 0] - spot[0], self._centres[:, 1] - spot[1])
        cost = np.where(inside, 0., distance + 1000.)
        if len(spot) > 2:
            cost += abs(self._centres[:, 2] - spot[2])
        cost[area == 0] = np.inf
        if not np.isfinite(cost).any():
            raise ValueError('No triangle with nonzero ground area')
        return self._keys[int(np.argmin(cost))]

    def way(self, start, goal, blocked=()):
        """The spots one after the other from start to goal, or none if there is no way on foot."""
        first, last = self.under(start), self.under(goal)
        goal = np.array([*goal[:2], self.corners[last][:, 2].mean()])
        start = np.array([*start[:2], self.corners[first][:, 2].mean()])
        best, came, heap, turn = {first: 0.}, {}, [(0., 0, first, start, 0.)], 0
        while heap:
            _, _, here, spot, cost = heapq.heappop(heap)
            if cost > best[here]:
                continue
            if here == last:
                rows = [goal]
                while here in came:
                    here, middle = came[here]
                    rows.append(middle)
                return rows[::-1]
            for there, middle in self.ways[here]:
                if blocked and tuple(middle) in blocked:
                    continue
                far = best[here] + float(np.linalg.norm(middle - spot))
                if there in self.corners and far < best.get(there, 1e18):
                    best[there], came[there], turn = far, (here, middle), turn + 1
                    heapq.heappush(heap, (far + float(np.linalg.norm(goal - middle)), turn, there, middle, far))
        return None


if __name__ == '__main__':
    import json
    built, land = Path(sys.argv[1]), int(sys.argv[2])
    start = json.loads((built / 'built.json').read_text())[land - 1]['start']['at']
    way = Routes(surfaces(built / 'Data' / PLUGIN, land)).way(start, [float(side) for side in sys.argv[3:5]])
    print('no way' if way is None else f'{len(way)} spots, {sum(float(np.linalg.norm(b - a)) for a, b in zip(way, way[1:])):.0f} units')
    for spot in (way or [])[::max(1, len(way or []) // 20)]: print(*(round(float(side)) for side in spot))
