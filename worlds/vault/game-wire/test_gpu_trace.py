import unittest

import gpu_trace as gpu


class EngineSamples(unittest.TestCase):
    def setUp(self):
        self.samples = [gpu.Sample(i/10, (i+1)/10, {'one': 10, 'two': i*5}) for i in range(12)]

    def test_partial_intervals_and_busiest_only(self):
        stats = gpu.select(self.samples, .01, 1.15)
        self.assertEqual(stats['samples'], 10)
        self.assertEqual(stats['mean_pct'], 28.)
        self.assertEqual(stats['peak_pct'], 50.)
        self.assertEqual(stats['engines'], 2)
        self.assertLess(stats['covered_pct'], 100)

    def test_no_telemetry_and_gaps(self):
        for invalid in ([], self.samples[:3], self.samples[:6] + self.samples[7:]):
            with self.assertRaises(ValueError):
                gpu.select(invalid, 0, 1.2)
        for engines in ({}, {'one': -1}, {'two': float('nan')}):
            self.samples[4] = gpu.Sample(.4, .5, engines)
            with self.assertRaises(ValueError):
                gpu.select(self.samples, 0, 1.2)
        with gpu.collect(0, False) as values:
            self.assertIsNone(values)
