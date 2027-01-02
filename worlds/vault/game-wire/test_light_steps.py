import unittest

import light_steps


class Steps(unittest.TestCase):
    def test_counts_lit_pictures_of_each_second(self):
        log = ('info:  d3d9.rays tally looks 60 passes 60 of 60\n'
               'info:  d3d9.rays gpu_ms 30 1 1 1 3\n'
               'info:  d3d9.rays tally looks 0 passes 0 of 60\n')
        self.assertEqual(light_steps.tallies(log), [1, 0])
        self.assertEqual(light_steps.tallies(''), [])

    def test_finds_how_a_picture_came_about(self):
        self.assertEqual(light_steps.stories('x\ninfo:  d3d9.rays story lit 0 world#1/3840: clear;'), ['lit 0 world#1/3840: clear;'])


if __name__ == '__main__':
    unittest.main()
