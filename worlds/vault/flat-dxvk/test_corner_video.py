import unittest
from unittest.mock import patch

import corner_video as film
import test_corner_walk as course


class Crossing(unittest.TestCase):
    def setUp(self):
        self.site = [-4, 0, 440, -1, 1, -1]
        rows, intervals = course.route(self.site)
        self.signature = film.walking.signature([self.site])
        self.route = dict(site=self.site, leg='reload', course=self.signature, reloaded=True, world='form 12',
                          size=[1280, 720], inputs='match', control='windows',
                          samples=[s[:5] + [int(s[13]), s[15]] for s in rows],
                          result=film.walking.check(self.site, rows, intervals, 71, lap=True))
        self.row = dict(route=self.route, intervals=intervals)

    def verify(self):
        return film.verify(self.row, self.site, 'reload', [], self.signature)

    def test_verify_reload_and_all_crossings(self):
        self.assertEqual(len(set(self.verify())), 4)
        for key, value in (('reloaded', False), ('site', self.site[:5]), ('control', 'dxvk'),
                           ('course', 'another'), ('world', ''), ('leg', 'arrival')):
            with self.subTest(key=key), patch.dict(self.route, {key: value}), self.assertRaises(ValueError):
                self.verify()
        for key, value in (('cells_seen', 1), ('order', [1]*5), ('crossing_s', [.5]*4), ('ground', 0), ('p99', .1)):
            with self.subTest(key=key), patch.dict(self.route['result'], {key: value}), self.assertRaises(ValueError):
                self.verify()
        self.route['samples'][50][5] += 1
        with self.assertRaises(ValueError):
            self.verify()

    def test_gpu_sampling_and_competing_profiles(self):
        args = ['--flights', '1', '--rate', '60', '--corner', *map(str, self.site), '--gpu', '--totals', 'flat']
        request = film.measure.arguments(args)
        self.assertEqual(request.corner, [self.site])
        self.assertTrue(request.turns and request.gpu)
        self.assertNotEqual(film.walking.signature([self.site, self.site]), self.signature)
