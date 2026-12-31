"""Check the generated clinic menu, its live name area and the small chart details.

Offline raster checks are approximate. Font layout and the dialogue overlay
still need to be seen in the game.
"""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageFont

import clinic_chart as chart


PREFAB = Path('menus/prefabs/FCVault/clinic_chart.xml')
TEXTURE = Path('textures/FCVault/clinic_chart.dds')


class ClinicChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Both local/map-world and worlds/vault/map-world run this check.
        source = Path(__file__).resolve().parent
        worktree = next((p for p in source.parents if (p / '.git').exists()), source)
        scratch = worktree / 'tmp'
        scratch.mkdir(exist_ok=True)
        home = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(home.cleanup)
        cls.out = Path(home.name)
        with patch.object(chart, 'mark', wraps=chart.mark) as press:
            chart.made(cls.out)
            cls.words = [call.args[2] for call in press.call_args_list]
        xml = (cls.out / PREFAB).read_text(encoding='ascii')
        cls.root = ET.fromstring(xml.replace('&true;', '1'))
        with Image.open(cls.out / TEXTURE) as art:
            cls.stock = art.convert('RGBA')

    def test_only_the_bedside_record_is_printed(self):
        self.assertEqual(self.words, [
            'GOODSPRINGS   /   CLINIC', 'PATIENT RECORD', 'NAME', 'ON ARRIVAL',
            'Brought in from', 'the cemetery.', 'Lead removed',
        ])

    def test_one_native_sheet_with_room_for_its_shadow(self):
        self.assertEqual({p.relative_to(self.out) for p in self.out.rglob('*') if p.is_file()},
                         {TEXTURE, PREFAB})
        self.assertEqual(self.stock.size, (2048, 1024))
        self.assertEqual((self.out / TEXTURE).stat().st_size, 128 + 2048 * 1024 * 4)
        with (self.out / TEXTURE).open('rb') as stream:
            header = stream.read(128)
        self.assertEqual(struct.unpack_from('<4s7I', header),
                         (b'DDS ', 124, 0x100F, 1024, 2048, 8192, 0, 1))
        self.assertEqual(struct.unpack_from('<2I4s5I', header, 76),
                         (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000))
        x, y, right, bottom = self.stock.getbbox()
        self.assertTrue(x > 0 and y > 0 and right < 2048 and bottom < 1024)

    def test_blank_name_tracks_the_stock_when_the_dialogue_scales(self):
        root = self.root
        self.assertEqual((root.tag, root.get('name')), ('rect', 'FCVaultChart'))
        self.assertEqual(root.findtext('locus'), '1')
        self.assertEqual(root.find('height/copy').attrib, {'src': 'me()', 'trait': 'width'})
        self.assertEqual(float(root.findtext('height/mult')), .5)
        self.assertEqual(float(root.findtext('width/mult')), .525)
        paper = root.find("image[@name='Paper']")
        self.assertEqual(paper.findtext('filename'), r'FCVault\clinic_chart.dds')
        self.assertEqual(paper.findtext('zoom'), '-1')
        self.assertEqual(paper.findtext('systemcolor'), '0')
        driver, = root.findall('text')
        self.assertEqual(driver.get('name'), 'Driver')
        self.assertEqual(driver.findtext('string'), '')
        self.assertEqual(driver.findtext('font'), '2')  # the plain face, without the menu glow
        self.assertGreater(int(driver.findtext('depth')), int(paper.findtext('depth')))

        def pixels(tile, trait):
            self.assertEqual(tile.find(trait + '/copy').attrib, {'src': 'parent()', 'trait': 'width'})
            return round(float(tile.findtext(trait + '/mult')) * 2048)

        self.assertEqual((pixels(paper, 'width'), pixels(paper, 'height')), self.stock.size)
        x, y, width = (pixels(driver, key) for key in ('x', 'y', 'wrapwidth'))
        self.assertGreaterEqual(width, 1000)
        slot = self.stock.crop((x, y, x + width, y + 86))
        self.assertEqual(slot.getchannel('A').getextrema(), (255, 255))
        self.assertLess((np.asarray(slot.convert('L')) < 155).mean(), .005)
        for size, scale in ((20, 672), (32, 1090)):
            lettering = ImageFont.truetype('calibrib.ttf', size)
            self.assertLess(lettering.getlength('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), scale * width / 2048)

    def test_clinic_marks_and_fragment_relief_at_menu_size(self):
        for width in (672, 1090):
            small = self.stock.resize((width, width // 2), Image.Resampling.LANCZOS)

            def region(box):
                return small.crop(tuple(round(i * width / 2048) for i in box))

            site = region((846, 510, 1000, 605))
            red, _, blue = np.asarray(site.convert('RGB'), float).transpose(2, 0, 1)
            self.assertGreater((red > 1.9 * blue).mean(), .1)
            for box in ((190, 552, 780, 770), (1310, 712, 1804, 778)):
                red, _, blue = np.asarray(region(box).convert('RGB'), float).transpose(2, 0, 1)
                self.assertGreater((blue > 1.55 * red).mean(), .10)
            fragments = np.asarray(region((1385, 292, 1765, 560)).convert('L'))
            self.assertGreater((fragments < 105).mean(), .05)
            self.assertGreater((fragments > 220).mean(), .45)
            self.assertGreater(fragments.std(), 43)

    def test_no_overwrites_or_partial_install_on_conflict(self):
        for existing, other in ((TEXTURE, PREFAB), (PREFAB, TEXTURE)):
            with tempfile.TemporaryDirectory(dir=self.out) as tmp:
                root = Path(tmp)
                (root / existing).parent.mkdir(parents=True)
                (root / existing).write_bytes(b'keep')
                with patch.object(chart, 'paper') as draw, self.assertRaises(FileExistsError):
                    chart.made(root)
                draw.assert_not_called()
                self.assertEqual((root / existing).read_bytes(), b'keep')
                self.assertFalse((root / other).exists())


if __name__ == '__main__':
    unittest.main()
