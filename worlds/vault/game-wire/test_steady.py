import unittest

import cv2
import numpy as np

import steady

SIZE, FOCAL, YAW = (960, 540), 620., .5


def seen(world, times, noise=0):
    way = np.linalg.inv(np.linalg.matrix_power(steady.turn(SIZE, FOCAL, YAW), times))
    picture = cv2.warpPerspective(world, way, SIZE, flags=cv2.INTER_LINEAR)
    if noise:
        picture = np.clip(picture.astype(int) + np.random.default_rng(times).integers(-noise, noise + 1, picture.shape), 0, 255).astype(np.uint8)
    return picture


class Steady(unittest.TestCase):
    def setUp(self):
        rough = np.random.default_rng(3).integers(0, 256, (18, 32, 3), dtype=np.uint8)
        self.world = cv2.GaussianBlur(cv2.resize(rough, SIZE, interpolation=cv2.INTER_CUBIC), (0, 0), 3)

    def test_the_lens_is_found_and_a_still_shade_reads_as_still(self):
        pictures = [seen(self.world, k) for k in range(4)]
        focal = steady.lens(pictures[0], pictures[1], YAW)
        self.assertAlmostEqual(focal, FOCAL, delta=25)
        self.assertLess(steady.report(pictures, YAW, focal)['over8_pct'], .1)

    def test_turning_right_moves_things_left(self):
        x, y, w = np.linalg.inv(steady.turn(SIZE, FOCAL, YAW)) @ (480, 270, 1)
        self.assertLess(x / w, 477)
        self.assertAlmostEqual(y / w, 270)

    def test_crawling_noise_is_not_called_still(self):
        pictures = [seen(self.world, k, 24) for k in range(4)]
        self.assertGreater(steady.report(pictures, YAW, FOCAL)['over8_pct'], 30)


if __name__ == '__main__':
    unittest.main()
