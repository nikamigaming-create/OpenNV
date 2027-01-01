"""The road signs are the game's own boards, painted with our words, and stand apart from one another."""
import struct
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from worlds.crosscountry import boards, lining, notices, signs
from worlds.crosscountry.records import GAME


def fields(record):
    at = 24
    while at < len(record):
        size = struct.unpack_from('<H', record, at + 4)[0]
        yield record[at:at + 4], record[at + 6:at + 6 + size]
        at += 6 + size


class Signs(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir(), 'needs the game')
    def test_a_sign_is_the_games_model_in_new_paint(self):
        for kind, (model, part, _) in boards.MODELS.items():
            sign, paint = boards.records(0x1234, 0x5678, 'FCTest', kind, 'FCFolder')
            said, worn = dict(fields(sign)), dict(fields(paint))
            # Ours has a back of bare metal; where it stands in the open the game's own can be looked through.
            self.assertEqual(said[b'MODL'], (model if kind == boards.PLATE else lining.path(model)).encode() + b'\0')
            size = struct.unpack_from('<I', said[b'MODS'], 4)[0]
            self.assertEqual(said[b'MODS'][8:8 + size], part)
            self.assertEqual(struct.unpack_from('<I', said[b'MODS'], 8 + size)[0], 0x5678)
            self.assertEqual(worn[b'TX00'], b'FCFolder\\FCTest.dds\0')
            from worlds.inspector_files import read
            self.assertIn(part, read('meshes\\' + model))
            read('textures\\' + worn[b'TX01'].rstrip(b'\0').decode())

    def test_numbers_of_signs_and_paints_never_meet(self):
        numbers = [*(idx for idx, *_ in signs.catalog()), signs.BLANK_DETOUR]
        self.assertEqual(len(numbers), len(set(numbers)))
        self.assertFalse(set(numbers) & {idx + signs.PAINT for idx in numbers})

    def test_the_far_detour_board_has_no_letters_or_arrow(self):
        clean = np.full((boards.SIDE, boards.SIDE, 3), (45, 63, 48), dtype='u1')
        old = np.full_like(clean, 222)
        holes = np.zeros((boards.SIDE, boards.SIDE, 1), dtype='u1')
        with patch.object(boards, 'sheet', return_value=(clean, old, holes)), patch.object(signs, 'dds') as write:
            signs.blank_detour()
        picture, name = write.call_args.args
        self.assertEqual(name, signs.BLANK_NAME)
        np.testing.assert_array_equal(np.asarray(picture), clean)

    def test_notices_and_house_signs_have_numbers_of_their_own(self):
        rows = [(number, name) for number, name, *_ in notices.catalog()]
        self.assertEqual(len(rows), 47)
        numbers = [number for number, _ in rows] + [number + notices.PAINT for number, _ in rows]
        self.assertEqual(len(set(numbers)), 94)

    def test_every_notice_texture_is_required(self):
        with TemporaryDirectory(dir=ROOT / 'worlds/tests') as folder, patch.object(signs, 'TEX', Path(folder)):
            pictures = [signs.TEX / f'FCW{name}.dds' for _, name, *_ in notices.catalog()]
            for picture in pictures:
                picture.touch()
            _, paints = notices.definitions()
            self.assertTrue(paints)
            for picture in pictures:
                with self.subTest(picture=picture.name):
                    picture.unlink()
                    with self.assertRaises(FileNotFoundError) as error:
                        notices.definitions()
                    self.assertIn(str(picture), str(error.exception))
                    self.assertIn('python -m worlds.crosscountry.build --signs', str(error.exception))
                    picture.touch()

    @unittest.skipUnless(GAME.is_dir(), 'needs the game')
    def test_nothing_of_the_old_words_is_left_on_a_house_sign(self):
        import numpy as np
        before = boards.picture(boards.SHEETS[boards.HOUSE] + '.dds')[50:465, 60:895].min(2)
        after = notices.cleared()[50:465, 60:895].min(2)
        self.assertLess(np.count_nonzero(after > 150), .1 * np.count_nonzero(before > 150))

    def test_capitals_become_road_sign_letters(self):
        self.assertEqual(boards.told('FOLLOW THE BARRELS'), 'Follow the Barrels')
        self.assertEqual(boards.told('River Steel'), 'River Steel')


if __name__ == '__main__':
    unittest.main()
