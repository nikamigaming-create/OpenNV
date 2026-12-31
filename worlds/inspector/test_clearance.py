"""Synthetic door, wall and ray-buffer checks. No native build or game input."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import judge
from notes import Notes
import rays
import survey


class Planes:
    """An infinite floor and finite-height wall strips for the rays under test."""
    def __init__(self):
        self.planes = []

    def add(self, axis, offset, kind=rays.SOLID, height=(-np.inf, np.inf), slope=1.):
        self.planes.append((axis, offset, kind, height, slope))

    def normal(self, numbers):
        return np.array([(0, 0, self.planes[n][4]) for n in numbers])

    def whose(self, numbers):
        return np.zeros(len(numbers), dtype=int)

    def cast(self, start, way, far=rays.FAR, wanted=0, passed=rays.SOLID, drawn=False):
        start, way = np.broadcast_arrays(np.atleast_2d(start), np.atleast_2d(way))
        reach = np.broadcast_to(float(far), len(start)).copy()
        number = np.full(len(start), -1)
        for n, (axis, offset, kind, (bottom, top), _) in enumerate(self.planes):
            if (wanted and not kind & wanted) or kind & passed:
                continue
            distance = np.divide(offset - start[:, axis], way[:, axis],
                                 out=np.zeros(len(start)), where=way[:, axis] != 0)
            z = start[:, 2] + distance * way[:, 2]
            hit = (distance > 0) & (distance < reach) & (bottom <= z) & (z <= top)
            reach[hit] = distance[hit]
            number[hit] = n
        return reach, number, np.zeros(len(start), dtype=bool)


class Arrivals(unittest.TestCase):
    def setUp(self):
        self.space = Planes()
        self.scene = SimpleNamespace(rays=self.space)
        self.entries = [('near', (0, 0, 2, 0, 0, 0)), ('far', (-90, 0, 2, 0, 0, 0))]

    def test_surface_below_a_door_can_be_too_low_or_steep(self):
        self.assertFalse(judge.doors(self.scene, []))
        self.space.add(2, -60)
        missing = judge.doors(self.scene, self.entries)
        self.assertEqual(len(missing), 2)
        self.assertIn('does not land on a floor', missing[0].what)
        self.space.add(2, 0, slope=.5)
        self.assertIn('steep', judge.doors(self.scene, self.entries)[0].what)

    def test_a_flat_floor_needs_headroom_at_the_landing(self):
        self.space.add(2, 0, rays.GROUND)
        self.assertFalse(judge.doors(self.scene, self.entries))
        self.space.add(2, judge.HEAD - 5)
        findings = judge.doors(self.scene, self.entries)
        self.assertEqual([one.thing for one in findings], ['near', 'far'])
        self.assertIn('headroom', findings[0].what)

    def test_a_nearby_wall_only_blocks_its_own_arrival(self):
        self.space.add(2, 0)
        self.space.add(0, judge.BODY + 1)
        self.assertFalse(judge.doors(self.scene, self.entries))
        self.space.add(0, judge.BODY - 2)
        finding, = judge.doors(self.scene, self.entries)
        self.assertEqual(finding.thing, 'near')
        self.assertEqual(finding.where, (0, 0, 2))
        self.assertIn('side clearance', finding.what)


class WallSamples(unittest.TestCase):
    def setUp(self):
        self.space = Planes()
        panel = SimpleNamespace(low=None, said='Panel')
        self.scene = SimpleNamespace(rays=self.space, things=[panel])
        self.spots = judge.Spots(np.array([(0., y, 0.) for y in (-24, -8, 8, 24)]), np.full(4, 39.))

    def test_high_visual_gap_and_low_solid_obstruction_stay_visible(self):
        self.space.add(0, 40, rays.BOTH, (90, 110))
        self.space.add(0, 39, rays.SOLID, (30, 80))
        findings = judge.walls(self.scene, self.spots)
        self.assertEqual(len(findings), 2)
        self.assertIn('blocked at another height', findings[0].what)
        self.assertIn('Collision', findings[1].what)
        for one in findings:
            self.assertIn(one.seen_from, [tuple(at) for at in self.spots.places])
            self.assertEqual(one.thing, 'Panel')

    def test_clear_rays_are_a_possible_gap_and_matched_surfaces_are_clean(self):
        self.space.add(0, 40, rays.BOTH)
        gap, = judge.walls(self.scene, self.spots)
        self.assertIn('Possible', gap.what)
        self.assertEqual(gap.where[0], 40)
        self.space.add(0, 40)
        self.assertFalse(judge.walls(self.scene, self.spots))

    def test_report_gives_the_actual_clear_approach_to_a_mixed_surface(self):
        self.space.add(0, 40, rays.BOTH, (90, 110))
        self.space.add(0, 39, rays.SOLID, (30, 80))
        self.spots.places[2:, 2] = 41
        findings = judge.walls(self.scene, self.spots)
        gap, = (one for one in findings if 'Possible' in one.what)
        self.assertEqual(gap.seen_from[2], 41)
        fault, = survey._worst([gap])
        fault['square'] = 'A1'
        plan = {'squares': {'A1': {'digest': 'example'}}, 'faults': [fault]}
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'plan.json').write_text(json.dumps(plan))
            report = Notes(folder).list()
        xyz = ', '.join(f'{v:.1f}' for v in gap.seen_from)
        self.assertIn(f'[feet {xyz}]', report)

    def test_clearance_work_is_batched_across_panels(self):
        class Panels(Planes):
            calls = 0

            def cast(self, start, *args, **kwargs):
                self.calls += 1
                reach, number, back = super().cast(start, *args, **kwargs)
                number[number >= 0] = np.arange(len(number))[number >= 0] // 4
                return reach, number, back

            def whose(self, numbers):
                return numbers

        self.scene.rays = Panels()
        self.scene.rays.add(0, 40, rays.BOTH)
        self.scene.things = [SimpleNamespace(low=None, said=str(k)) for k in range(40)]
        places = np.array([(0., y, 0.) for y in range(160)])
        findings = judge.walls(self.scene, judge.Spots(places, np.full(len(places), 40)))
        self.assertEqual(len(findings), 40)
        self.assertLessEqual(self.scene.rays.calls, 8 * len(judge.SIDES) * len(judge.WALL_HEIGHTS))


class RayBuffers(unittest.TestCase):
    def setUp(self):
        self.engine = rays.Rays.__new__(rays.Rays)
        self.engine.dll = Mock()
        self.engine.held = None

    def test_one_xyz_pair_describes_one_ray(self):
        result = self.engine.cast((1, 2, 3), (0, 0, -1))
        self.assertEqual([part.shape for part in result], [(1,)] * 3)
        self.assertEqual(self.engine.dll.rays_cast.call_args.args[5].value, 1)
        self.engine.cast([(0, 0, 0), (0, 1, 0)], (0, 0, 1))
        self.assertEqual(self.engine.dll.rays_cast.call_args.args[5].value, 2)

    def test_invalid_buffers_never_reach_the_native_library(self):
        for shape in [(2,), (3, 1), (2, 2), (1, 2, 3)]:
            with self.subTest(shape=shape), self.assertRaises(ValueError):
                self.engine.cast(np.zeros(shape), (0, 0, 1))
        self.engine.dll.rays_cast.assert_not_called()
        with patch('rays.library', side_effect=AssertionError('Unexpected library load')):
            with self.assertRaises(ValueError):
                rays.Rays(None, np.zeros((2, 3, 3)), [0], [0, 0])
            with self.assertRaises(ValueError):
                rays.Rays(None, np.zeros((1, 2, 3)), [0], [0])


if __name__ == '__main__':
    unittest.main()
