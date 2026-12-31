"""Check both Capital chart menus, original blank sheets and independent ink."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

import birth_record as record


KINDS = ('birth_record', 'rewarming')
TEXTURES = Path('textures/FCVault')
MENUS = Path('menus/prefabs/FCVault')


def outputs(kind):
    return (TEXTURES / (kind + '.dds'), TEXTURES / (kind + '_ink.dds'), MENUS / (kind + '.xml'))


def pixels(tile, trait):
    link = tile.find(trait + '/copy')
    if link.attrib != {'src': 'parent()', 'trait': 'width'}:
        raise AssertionError('Field must track the printed page as it scales')
    return round(2048 * float(tile.findtext(trait + '/mult')))


class CapitalRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(__file__).resolve().parents[3] / 'tmp'
        scratch.mkdir(exist_ok=True)
        home = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(home.cleanup)
        cls.root = Path(home.name)
        with patch.object(record, 'mark', wraps=record.mark) as press:
            record.made(cls.root)
            cls.words = [call.args[2] for call in press.call_args_list]
        cls.menus = {}
        cls.layers = {}
        for kind in KINDS:
            paper, ink, xml = outputs(kind)
            panel = (cls.root / xml).read_text(encoding='ascii')
            cls.menus[kind] = ET.fromstring(panel.replace('&true;', '1'))
            for layer in (paper, ink):
                with Image.open(cls.root / layer) as image:
                    cls.layers[layer] = image.convert('RGBA')

    def test_complete_output_only(self):
        written = {p.relative_to(self.root) for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(written, {p for k in KINDS for p in outputs(k)})
        for path, image in self.layers.items():
            size = (1024, 512) if path.stem.endswith('_ink') else (2048, 1024)
            self.assertEqual(image.size, size)
            width, height = size
            with (self.root / path).open('rb') as stream:
                header = stream.read(128)
            self.assertEqual((self.root / path).stat().st_size, 128 + width * height * 4)
            self.assertEqual(struct.unpack_from('<4s7I', header),
                             (b'DDS ', 124, 0x100F, height, width, width * 4, 0, 1))
            self.assertEqual(struct.unpack_from('<2I4s5I', header, 76),
                             (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000))
            x, y, right, bottom = image.getbbox()
            self.assertTrue(x > 0 and y > 0 and right < width and bottom < height)

    def test_form_copy_and_seals(self):
        for word in ('SURROGATE', 'RECORD OF BIRTH', 'SOLE PRINTS', 'REGISTERED',
                     'COLD BED', 'REWARMING RECORD', 'PULSE TRACE', 'REWARMED'):
            self.assertEqual(self.words.count(word), 1, word)
        for word in ('ATTENDING REGISTRAR', "NAME ON DRIVER'S LICENSE", 'No. 77'):
            self.assertEqual(self.words.count(word), 2, word)
        self.assertEqual([w for w in self.words if len(w) == 1], list('SPECIAL' * 2))

    def test_interchangeable_native_menus_start_blank(self):
        for kind, root in self.menus.items():
            self.assertEqual((root.tag, root.get('name')), ('rect', 'FCVaultRecord'))
            self.assertEqual(root.findtext('locus'), '1')
            self.assertEqual(root.find('height/copy').attrib, {'src': 'me()', 'trait': 'width'})
            self.assertEqual(float(root.findtext('height/mult')), .5)
            self.assertEqual(float(root.findtext('width/mult')), .525)
            self.assertEqual(len(root.findall('image')), 2)
            for name, part, alpha in [('Paper', '', '255'), ('Ink', '_ink', '0')]:
                tile = root.find(f"image[@name='{name}']")
                self.assertEqual(tile.findtext('filename'), f'FCVault\\{kind}{part}.dds')
                self.assertEqual(tile.findtext('alpha'), alpha)
                self.assertEqual(tile.findtext('systemcolor'), '0')
                self.assertEqual(tile.findtext('zoom'), '-1')
                self.assertEqual((pixels(tile, 'width'), pixels(tile, 'height')), (2048, 1024))
            fields = root.findall('text')
            names = ['Driver'] + [f'Score{i}' for i in range(7)]
            self.assertEqual([f.get('name') for f in fields], names)
            self.assertTrue(all(f.findtext('string') == '' for f in fields))
            depths = [int(t.findtext('depth')) for t in root.findall('image') + fields[:1]]
            self.assertTrue(depths[0] < depths[1] < depths[2])

    def test_native_fields_stay_unobstructed_after_signing(self):
        for kind, root in self.menus.items():
            paper, ink, _ = outputs(kind)
            page = self.layers[paper]
            layer = self.layers[ink].resize(page.size, Image.Resampling.LANCZOS)
            opacity = layer.getchannel('A')
            for i, field in enumerate(root.findall('text')):
                x, y = pixels(field, 'x'), pixels(field, 'y')
                if i == 0:
                    self.assertTrue(240 < x < 280 and 336 < y < 370)
                    region = (x, y, x + 710, y + 72)
                else:
                    self.assertTrue(554 < y < 588)
                    self.assertTrue(285 < x - 166 * (i - 1) < 310)
                    region = (x, y, x + 88, y + 72)
                self.assertEqual(opacity.crop(region).getextrema(), (0, 0))
                self.assertGreater(np.mean(page.crop(region).convert('L')), 207)

    def test_clerk_adds_check_signature_impressions_and_stamp(self):
        for kind in KINDS:
            _, ink, _ = outputs(kind)
            mask = np.asarray(self.layers[ink].getchannel('A'))
            self.assertGreater(np.count_nonzero(mask[331:366, 119:151] > 120), 64)
            self.assertGreater(np.count_nonzero(mask[359:426, 502:691] > 120), 512)
            self.assertGreater(np.count_nonzero(mask[392:437, 725:908] > 120), 1200)
            slip = np.asarray(self.layers[ink], dtype=np.int16)[213:365, 738:915]
            coloured = slip[:, :, 3] > 100
            red = (slip[:, :, 0] - slip[:, :, 2]) > 30
            if kind == 'birth_record':
                self.assertGreater((coloured & ~red).mean(), .22)
                self.assertLess((coloured & red).mean(), .001)
            else:
                self.assertGreater((coloured & red).mean(), .02)

    def test_existing_assets_are_never_overwritten(self):
        for existing in (p for k in KINDS for p in outputs(k)):
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                root = Path(tmp)
                (root / existing).parent.mkdir(parents=True)
                (root / existing).write_bytes(b'kept')
                with patch.object(record, 'paper') as draw, self.assertRaises(FileExistsError):
                    record.made(root)
                draw.assert_not_called()
                self.assertEqual((root / existing).read_bytes(), b'kept')
                self.assertEqual([p for p in root.rglob('*') if p.is_file()], [root / existing])


if __name__ == '__main__':
    unittest.main()
