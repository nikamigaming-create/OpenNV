import unittest

import speed_table


class Table(unittest.TestCase):
    def test_the_slow_pictures_are_not_hidden_by_the_average(self):
        average, hundredth, thousandth, slowest = speed_table.row([10.] * 990 + [50.] * 9 + [100.])
        self.assertAlmostEqual(average, 1000 * 1000 / 10450)
        self.assertAlmostEqual(hundredth, 1000 * 10 / 550)
        self.assertAlmostEqual(thousandth, 10)
        self.assertEqual(slowest, 100)

    def test_every_place_has_its_line_and_each_light_its_sum(self):
        lines = speed_table.table({('Vault 101', 'off'): (100, 80, 60, 17), ('Vault 101', 'steadied'): (70, 60, 50, 20)})
        self.assertEqual(len(lines), 5)
        self.assertIn('light on', lines[-1])


if __name__ == '__main__':
    unittest.main()
