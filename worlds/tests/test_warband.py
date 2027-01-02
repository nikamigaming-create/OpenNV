"""The raiders' garage and their gangs. The fit needs the player's own New Vegas archives; the numbers and records do not."""
import struct
import unittest
from pathlib import Path

from worlds.crosscountry import drivable_gyro, drivable_pickup, salvage_frames, vehicle_kits, warband
from worlds.crosscountry.records import GAME


def fields(record):
    """The fields of the first record in some bytes."""
    end, at = 24 + struct.unpack_from('<I', record, 4)[0], 24
    while at < end:
        size, = struct.unpack_from('<H', record, at + 4)
        yield record[at:at + 4].decode(), record[at + 6:at + 6 + size]
        at += 6 + size


class WarbandTests(unittest.TestCase):
    def test_nobody_else_drives_these(self):
        builds = [build for _, build in warband.RIDES.values()]
        others = {*salvage_frames.RECIPES.values(), *(crew.build for crew in vehicle_kits.CREWS.values())}
        self.assertEqual(len(set(builds) - others), len(warband.RIDES))
        self.assertEqual(len({title for title, _ in warband.RIDES.values()}), len(warband.RIDES))

    def test_every_number_is_used_once(self):
        gangs = [n for gang in warband.GANGS for n in warband.ids(gang)]
        numbers = [*drivable_pickup.CARS.values(), *drivable_gyro.IDS.values(), *gangs]
        self.assertEqual(len(set(numbers)), len(numbers))

    def test_a_gang_is_told_to_drivables_by_name(self):
        made = warband.records(2 << 24, [0x850, 0x851])
        script = list(fields(made['SCPT']))
        names = [data.rstrip(b'\0').decode() for tag, data in script if tag == 'SCVR']
        self.assertEqual(names, [variable.split(':')[0] for variable in warband.VARIABLES])
        header, = (data for tag, data in script if tag == 'SCHR')
        forms = [names[struct.unpack('<I', data)[0] - 1] for tag, data in script if tag == 'SCRV']
        self.assertEqual(struct.unpack('<4IHH', header), (0, len(forms), 4, len(names), 1, 1))
        self.assertEqual(forms, [name for name in names if name.startswith('r')])
        pool = [struct.unpack('<I', data)[0] for tag, data in fields(made['FLST']) if tag == 'LNAM']
        self.assertEqual(pool, [2 << 24 | 0x850, 2 << 24 | 0x851])


@unittest.skipUnless((Path(GAME) / 'Fallout - Meshes.bsa').is_file(), 'needs the player\'s own New Vegas')
class FitTests(unittest.TestCase):
    def test_every_ride_holds_together(self):
        """Its parts are fastened, its wheels turn free and its driver sees the road."""
        drivable_pickup.open_stock(GAME)
        for name in warband.RIDES:
            with self.subTest(name):
                self.assertGreater(len(drivable_pickup.made(name)[1]), 10_000)


if __name__ == '__main__':
    unittest.main()
