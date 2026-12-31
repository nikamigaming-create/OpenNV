import copy
from contextlib import redirect_stderr
from io import StringIO
import unittest
from unittest.mock import patch

import door_video as film
import test_door_walk as test


class ActivationTiming(unittest.TestCase):
    def test_fade_continues_after_input_and_rejects_blank_end(self):
        import numpy as np
        samples = np.zeros((48, 10, 10), dtype='uint8')
        times = [i / 10 for i in range(48)]
        with self.assertRaises(ValueError):
            film.reveal(samples, times, .5)
        samples[2:6, :, :5] = 120
        samples[9:11, :, :5] = 120
        samples[16:, :, :5] = 120
        self.assertEqual(film.reveal(samples, times, .6), 1.6)
        with self.assertRaises(ValueError):
            film.reveal(samples, times[:-1], .6)

    def setUp(self):
        rows, intervals = test.passage()
        source, dest = test.door.plan(test.graph(), 'Exterior')[0][0]
        result = test.door.validate(source, dest, rows, intervals)
        route = dict(source=source['id'], end=dest['id'], landing=source['arrival'], parent=dest['parent'],
                     world=dest['area']['world'], start_world=60, inside=True, samples=rows, result=result,
                     course=test.door.signature(), direction='entry', index=4, inputs='same',
                     base=True, control='windows', size=[1280, 720])
        self.expected = ['system', 'combined']
        self.rows = [dict(route=dict(copy.deepcopy(route), smooth=bool(i), renderer=name), start=1., end=2.766,
                          pictures=[.9, 1.021, 1.421, 1.441, 1.961, 2.001, 2.751, 2.767, 2.78], intervals=intervals)
                     for i, name in enumerate(self.expected)]

    def test_only_native_reciprocal_doors_with_equal_profiles(self):
        def check():
            return film.matched(self.rows, 4, 'entry', self.expected, True)
        self.assertEqual(check()['source'], 1)
        for name, value in [('smooth', False), ('index', 3), ('source', 2), ('world', 7), ('base', False),
                            ('landing', [5000]*6), ('inputs', 'different'), ('reset', True), ('direction', 'return')]:
            with self.subTest(name=name), patch.dict(self.rows[1]['route'], {name: value}), self.assertRaises(ValueError):
                check()
        self.rows[1]['route']['samples'][1][11] = 77
        with self.assertRaises(ValueError):
            check()

    def test_no_unbounded_or_mixed_routes(self):
        args = ['flat', '--system-pair', '--flights', '1', '--totals', '--rate', '60', '--ttw-only', '--doors', 'Test']
        with redirect_stderr(StringIO()):
            for extra in [['--door-range', '-1', '3'], ['--gpu'], ['--turns'], ['--door-range', '1', '33']]:
                with self.subTest(extra=extra), self.assertRaises(SystemExit):
                    film.measure.arguments(args + extra)
        self.assertTrue(film.measure.arguments(args).turns)
