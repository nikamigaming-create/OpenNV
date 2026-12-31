import math
import unittest

import corner_walk as corner


def route(site):
    x, y, radius, east, north, sign = site
    rows = []
    for i in range(1, 531):
        angle = math.atan2(east, north) + sign * math.tau * min(i, 500) / 500
        dx, dy = radius*math.sin(angle), radius*math.cos(angle)
        # Simulate a one-frame delay in the parent cell notification.
        old = rows[-1][2:4] if i > 1 else [x*4096 + dx, y*4096 + dy]
        parent = float(100 + int(old[0] >= x*4096) + int(old[1] >= y*4096)*2)
        rows.append([i*.016, (math.degrees(angle)+sign*90) % 360., x*4096 + dx, y*4096 + dy,
                     4850., 0x241 if i < 500 else 0x240, 1., 0., 0., 1 if i < 500 else 2,
                     min(i, 500), min(i, 500), 4, parent, 71., min(i, 500)*.72])
    return rows, [16.]*(len(rows)+1)


class Loop(unittest.TestCase):
    site = (-4, 2, 440, -1, -1, 1)

    def test_negative_coordinates_and_both_windings(self):
        for sx in (1, -1):
            for sy in (1, -1):
                for sign in (1, -1):
                    site = (-4, 0, 440, sx, sy, sign)
                    result = corner.check(site, *route(site), 71, lap=True)
                    self.assertEqual((result['cells_seen'], result['changes'], result['returned']), (4, 4, True))
                    self.assertEqual(result['order'][0], result['order'][-1])

    def test_stationary_ids_wrong_world_no_return_and_lost_ground(self):
        for column, replacement in ((13, 18.), (14, 7.), (7, 1), (5, 0), (15, 17.), (10, 0), (11, 0)):
            rows, values = route(self.site)
            for r in rows:
                r[column] = replacement
            with self.subTest(column=column), self.assertRaises(ValueError):
                corner.check(self.site, rows, values, 71, lap=True)
        for column, replacement in ((13, 4096.), (2, 10000.), (5, 1.), (0, 4.), (7, 1.)):
            rows, values = route(self.site)
            rows[-1][column] = replacement
            with self.subTest(column=column), self.assertRaises(ValueError):
                corner.check(self.site, rows, values, 71, lap=True)
        rows, values = route(self.site)
        with self.assertRaises(ValueError):
            corner.check(self.site, rows[1:], values, 71, lap=True)
