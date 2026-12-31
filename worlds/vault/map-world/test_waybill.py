"""Offline checks for the original Fleet 77 paper and its live name field."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

import waybill


TEXTURE = Path('textures/FCVault/waybill.dds')
PREFAB = Path('menus/prefabs/FCVault/waybill.xml')


class WaybillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(__file__).resolve().parents[3] / 'tmp'
        scratch.mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(folder.cleanup)
        cls.out = Path(folder.name)
        with patch.object(waybill, 'mark', wraps=waybill.mark) as press:
            waybill.made(cls.out)
            cls.words = [call.args[2] for call in press.call_args_list]
        xml = (cls.out / PREFAB).read_text(encoding='ascii')
        cls.panel = ET.fromstring(xml.replace('&true;', '1'))
        cls.data = (cls.out / TEXTURE).read_bytes()
        with Image.open(cls.out / TEXTURE) as sheet:
            cls.pixels = np.asarray(sheet.convert('RGBA'))

    def test_both_entries_on_same_run(self):
        for entry in ('ACROSS AMERICA', 'DISPATCH MANIFEST', 'FLEET', '77',
                      '12 OCT 2281', '048317', '048317 B', '01', '02',
                      'ONE POOL TABLE', 'GOODSPRINGS', 'COURIER SIX',
                      'ONE SEALED PARCEL', 'HAND DELIVERY', "DRIVER'S SIGNATURE"):
            self.assertEqual(self.words.count(entry), 1, entry)
        self.assertNotIn('2077', ' '.join(self.words))

    def test_single_translucent_stock_and_injected_menu(self):
        files = {p.relative_to(self.out) for p in self.out.rglob('*') if p.is_file()}
        self.assertEqual(files, {TEXTURE, PREFAB})
        self.assertEqual(len(self.data), 128 + 2048 * 1024 * 4)
        self.assertEqual(struct.unpack_from('<4s7I', self.data),
                         (b'DDS ', 124, 0x100F, 1024, 2048, 8192, 0, 1))
        self.assertEqual(struct.unpack_from('<2I4s5I', self.data, 76),
                         (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000))
        alpha = self.pixels[:, :, 3]
        self.assertEqual(alpha[:, 0].max(), 0)
        self.assertEqual(alpha[:, -1].max(), 0)
        self.assertGreater((alpha == 255).mean(), .68)
        self.assertGreater(((alpha > 0) & (alpha < 255)).mean(), .02)

    def test_proportional_tile_and_writable_signature_slot(self):
        root = self.panel
        self.assertEqual((root.tag, root.get('name'), root.findtext('locus')),
                         ('rect', 'FCVaultWaybill', '1'))
        self.assertEqual(root.find('height/copy').attrib, {'src': 'me()', 'trait': 'width'})
        self.assertEqual(float(root.findtext('height/mult')), .5)
        self.assertEqual(float(root.findtext('width/mult')), .525)
        paper = root.find("image[@name='Paper']")
        self.assertEqual(paper.findtext('filename'), r'FCVault\waybill.dds')
        self.assertEqual(paper.findtext('zoom'), '-1')
        self.assertEqual(paper.findtext('systemcolor'), '0')
        driver = root.find("text[@name='Driver']")
        self.assertEqual(driver.findtext('string'), '')
        self.assertGreater(int(driver.findtext('depth')), int(paper.findtext('depth')))

        def offset(tile, trait):
            linking = tile.find(trait + '/copy')
            self.assertEqual(linking.attrib, {'src': 'parent()', 'trait': 'width'})
            return round(float(tile.findtext(trait + '/mult')) * 2048)

        self.assertEqual((offset(paper, 'width'), offset(paper, 'height')), (2048, 1024))
        x, y = offset(driver, 'x'), offset(driver, 'y')
        self.assertEqual((x, y), (175, 783))
        slot = self.pixels[y:y + 50, x:x + 560]
        self.assertEqual(slot[:, :, 3].min(), 255)
        self.assertLess((slot[:, :, 0] < 130).mean(), .005)

    def test_both_slips_retain_ink_at_menu_scale(self):
        frame = Image.fromarray(self.pixels).resize((672, 336), Image.Resampling.LANCZOS)
        rgb = np.asarray(frame.convert('RGB'), dtype=np.float32)
        for band in (rgb[141:166, 95:386], rgb[191:215, 99:363],
                     rgb[119:154, 444:623], rgb[185:201, 438:620]):
            self.assertGreater((band.max(axis=2) < 120).mean(), .05)
        stamp = rgb[226:257, 441:608]
        self.assertGreater((stamp[:, :, 0] > 1.6 * stamp[:, :, 1]).mean(), .16)
        blue = rgb[300:309, 392:602]
        self.assertGreater((blue[:, :, 2] > 1.3 * blue[:, :, 0]).mean(), .10)

    def test_refuses_either_existing_output_before_drawing(self):
        for first, second in ((TEXTURE, PREFAB), (PREFAB, TEXTURE)):
            with tempfile.TemporaryDirectory(dir=self.out) as folder:
                root = Path(folder)
                (root / first).parent.mkdir(parents=True)
                (root / first).write_bytes(b'keep')
                with patch.object(waybill, 'paper') as render, self.assertRaises(FileExistsError):
                    waybill.made(root)
                render.assert_not_called()
                self.assertEqual((root / first).read_bytes(), b'keep')
                self.assertFalse((root / second).exists())


if __name__ == '__main__':
    unittest.main()
