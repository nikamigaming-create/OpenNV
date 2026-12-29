"""Synthetic checks only. No game, installed files or profiles are accessed."""
import math
import unittest
from unittest.mock import patch

import capital_probe as check


class CapitalProbe(unittest.TestCase):
    def test_two_opposite_shoulders(self):
        marker = (-8000.5, -11000.5, 12400.5)
        for location, door, front, back, offset in (
            ("springvale", (-8044, -13249, 180), (-7786, -13424, 270), (-8434, -13424, 90),
             (-57.5, -2423.5, -60.5)),
            ("fairfax", (-10924, -48755, 0), (-11182, -48580, 90), (-10534, -48580, 270),
             (-2909.5, -37579.5, 1159.5)),
        ):
            site = check.SITES[location]
            ground = lambda x, y: site.road_z
            row = check.measure(site, site.alternate_x, marker, ground)
            self.assertEqual(row["offset"], offset)
            self.assertEqual(row["tyre_error"], 0)
            self.assertGreater(row["sensor_gap"], 510)
            self.assertLess(check.measure(site, site.x, marker, ground)["sensor_gap"], 510)
            for label, expected in zip(("door", "grille", "rear"), (door, front, back)):
                x, y, z, yaw, pitch = row["feet_yaw_pitch"][label]
                self.assertEqual((x, y, yaw), expected)
                self.assertEqual(z, site.road_z)
                self.assertTrue(0 < pitch < 18)

    def test_tilt_and_missing_terrain(self):
        site = check.SITES["springvale"]
        marker = (site.x, site.y, site.road_z)
        row = check.measure(site, site.x, marker, lambda x, y: site.road_z + (x - site.x) / 20)
        self.assertEqual(row["tyre_error"], 8.8)
        self.assertEqual(row["marker_gap"], 0)
        for bad in (0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                check.measure(site, site.x, marker, lambda x, y: bad)

    def test_read_only_wire(self):
        class Wire:
            def script(self, command, timeout):
                self.commands.append(command)
                for key, value in {"player.GetPos X": -8100, "player.GetPos Y": -13400,
                                   "rMarker.GetPos X": -8600, "rMarker.GetPos Y": -14000,
                                   "rMarker.GetPos Z": 12400, "GetTerrainHeight": 12340}.items():
                    if key in command:
                        return str(value)
                raise AssertionError("Unexpected command")
        wire = Wire()
        wire.commands = []
        with patch.object(check, "_wire", return_value=wire), patch("builtins.print"):
            rows = check.probe(None, "springvale")
            self.assertEqual(rows[0]["offset"], (542, 576, -60))
            self.assertEqual(len(wire.commands), 31)
            with self.assertRaises(ValueError):
                check.probe(None, "fairfax")
        for command in wire.commands:
            self.assertNotRegex(command, r"MoveTo|SetPos|SetAngle|Activate|PlaceAtMe|SaveGame")
            self.assertIn('GetFormFromMod "Fallout3.esm" "01D4E3"', command)


if __name__ == "__main__":
    unittest.main()
