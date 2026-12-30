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


class Routes:
    """The path triangles of one land, and which one leads to which other."""

    def __init__(self, plugin, land):
        world, blob = OWN | land * BLOCK | WORLD, plugin.read_bytes()
        meshes = {}
        for tag, form, flags, at, size, where in records(blob):
            if tag != b'NAVM' or not any(level[0] == 1 and int.from_bytes(level[1], 'little') == world for level in where): continue
            row = dict(fields(body(blob, flags, at, size)))
            meshes[form] = np.frombuffer(row[b'NVVX'], '<f4').reshape(-1, 3), np.frombuffer(row[b'NVTR'], TRIANGLE), np.frombuffer(row.get(b'NVEX', b''), OUTSIDE)
        self.corners = {(form, n): points[triangle['corners']] for form, (points, triangles, _) in meshes.items() for n, triangle in enumerate(triangles)}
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
        def off(corners):
            (ax, ay), (bx, by), (cx, cy) = corners[:, :2]
            area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) or 1e-6
            shares = [((x - spot[0]) * (v - spot[1]) - (y - spot[1]) * (u - spot[0])) / area for (x, y), (u, v) in (((ax, ay), (bx, by)), ((bx, by), (cx, cy)), ((cx, cy), (ax, ay)))]
            height = abs(corners[:, 2].mean() - spot[2]) if len(spot) > 2 else 0
            return (min(shares) < 0) * 1000 + (min(shares) < 0) * np.hypot(*(corners[:, :2].mean(0) - spot[:2])) + height
        return min(self.corners, key=lambda name: off(self.corners[name]))

    def way(self, start, goal):
        """The spots one after the other from start to goal, or none if there is no way on foot."""
        first, last = self.under(start), self.under(goal)
        goal = np.array([*goal[:2], self.corners[last][:, 2].mean()])
        start = np.array([*start[:2], self.corners[first][:, 2].mean()])
        best, came, heap, turn = {first: 0.}, {}, [(0., 0, first, start)], 0
        while heap:
            _, _, here, spot = heapq.heappop(heap)
            if here == last:
                rows = [goal]
                while here in came:
                    here, middle = came[here]
                    rows.append(middle)
                return rows[::-1]
            for there, middle in self.ways[here]:
                far = best[here] + float(np.linalg.norm(middle - spot))
                if there in self.corners and far < best.get(there, 1e18):
                    best[there], came[there], turn = far, (here, middle), turn + 1
                    heapq.heappush(heap, (far + float(np.linalg.norm(goal - middle)), turn, there, middle))
        return None


if __name__ == '__main__':
    import json
    built, land = Path(sys.argv[1]), int(sys.argv[2])
    start = json.loads((built / 'built.json').read_text())[land - 1]['start']['at']
    way = Routes(built / 'Data' / PLUGIN, land).way(start, [float(side) for side in sys.argv[3:5]])
    print('no way' if way is None else f'{len(way)} spots, {sum(float(np.linalg.norm(b - a)) for a, b in zip(way, way[1:])):.0f} units')
    for spot in (way or [])[::max(1, len(way or []) // 20)]: print(*(round(float(side)) for side in spot))
