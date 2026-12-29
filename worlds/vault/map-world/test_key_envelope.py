"""Offline coverage for the Goodsprings property slip and the mutable route line."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageFont

import key_envelope as envelope


PREFAB = Path('menus/prefabs/FCVault/key_envelope.xml')
TEXTURE = Path('textures/FCVault/key_envelope.dds')


class PropertyEnvelope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(__file__).resolve().parents[3] / 'tmp'
        scratch.mkdir(exist_ok=True)
        home = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(home.cleanup)
        cls.out = Path(home.name)
        with patch.object(envelope, 'mark', wraps=envelope.mark) as press:
            envelope.made(cls.out)
            cls.words = [call.args[2] for call in press.call_args_list]
        xml = (cls.out / PREFAB).read_text(encoding='ascii')
        cls.root = ET.fromstring(xml.replace('&true;', '1'))
        with Image.open(cls.out / TEXTURE) as art:
            cls.picture = art.convert('RGBA')

    def test_bag_instruction_and_tag_are_permanent(self):
        for slip in ('PATIENT PROPERTY', 'Keys in the duffel', 'by the front door.',
                     'FOUND WITH YOU', 'FLEET'):
            self.assertEqual(self.words.count(slip), 1)
        self.assertEqual(self.words.count('77'), 2)
        for hint in ('glass', 'tow', 'slate', 'veil'):
            self.assertNotIn(hint, ' '.join(self.words).lower())

    def test_single_native_texture_and_menu(self):
        self.assertEqual({p.relative_to(self.out) for p in self.out.rglob('*') if p.is_file()},
                         {TEXTURE, PREFAB})
        self.assertEqual(self.picture.size, (2048, 1024))
        self.assertEqual((self.out / TEXTURE).stat().st_size, 128 + 2048 * 1024 * 4)
        with (self.out / TEXTURE).open('rb') as data:
            header = data.read(128)
        self.assertEqual(struct.unpack_from('<4s7I', header),
                         (b'DDS ', 124, 0x100F, 1024, 2048, 8192, 0, 1))
        self.assertEqual(struct.unpack_from('<2I4s5I', header, 76),
                         (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000))
        x, y, right, bottom = self.picture.getbbox()
        self.assertTrue(x > 0 and y > 0 and right < 2048 and bottom < 1024)

    def test_clinic_can_scale_and_fill_the_slip(self):
        root = self.root
        self.assertEqual((root.tag, root.get('name')), ('rect', 'FCVaultEnvelope'))
        self.assertEqual(root.findtext('locus'), '1')
        self.assertEqual(root.find('height/copy').attrib, {'src': 'me()', 'trait': 'width'})
        self.assertEqual(float(root.findtext('height/mult')), .5)
        self.assertEqual(float(root.findtext('width/mult')), .525)
        paper = root.find("image[@name='Paper']")
        self.assertEqual(paper.findtext('filename'), r'FCVault\key_envelope.dds')
        self.assertEqual(paper.findtext('zoom'), '-1')
        self.assertEqual(paper.findtext('systemcolor'), '0')
        route = root.find("text[@name='Route']")
        self.assertEqual(route.findtext('string'), '')
        self.assertGreater(int(route.findtext('depth')), int(paper.findtext('depth')))

        def pixels(tile, trait):
            self.assertEqual(tile.find(trait + '/copy').attrib,
                             {'src': 'parent()', 'trait': 'width'})
            return round(float(tile.findtext(trait + '/mult')) * 2048)

        self.assertEqual((pixels(paper, 'width'), pixels(paper, 'height')), self.picture.size)
        x, y, width = (pixels(route, field) for field in ('x', 'y', 'wrapwidth'))
        self.assertGreaterEqual(width, 1640)
        self.assertGreaterEqual(y, 775)
        label = self.picture.crop((x, y, x + width, y + 113))
        self.assertEqual(label.getchannel('A').getextrema(), (255, 255))
        self.assertLess((np.asarray(label.convert('L')) < 155).mean(), .005)
        # Approximate menu sizing only. FNV owns its own font metrics.
        sample = 'A shard of red lamp glass fell out of your sleeve.'
        self.assertEqual(len(sample), 50)
        for size, scale in ((19, 672), (32, 1090)):
            face = ImageFont.truetype('calibrib.ttf', size)
            self.assertLess(face.getlength(sample), scale * width / 2048)

    def test_brass_key_and_enamel_keep_their_colours_at_menu_size(self):
        art = self.picture.resize((1024, 512), Image.Resampling.LANCZOS)
        rgb = np.asarray(art.convert('RGB'), dtype=np.float32)
        for region in (rgb[200:301, 556:683], rgb[72:199, 661:789]):
            red, green, blue = region.transpose(2, 0, 1)
            self.assertGreater(((green > 1.6 * red) & (blue > 1.65 * red)).mean(), .14)
            self.assertGreater(((red > 175) & (green > 160) & (blue > 130)).mean(), .045)
        stem = rgb[134:217, 821:931]
        self.assertGreater(stem.std(), 37)

    def test_envelope_install_does_not_overwrite_either_file(self):
        for existing, other in ((TEXTURE, PREFAB), (PREFAB, TEXTURE)):
            with tempfile.TemporaryDirectory(dir=self.out) as tmp:
                root = Path(tmp)
                (root / existing).parent.mkdir(parents=True)
                (root / existing).write_bytes(b'keep')
                with patch.object(envelope, 'paper') as draw, self.assertRaises(FileExistsError):
                    envelope.made(root)
                draw.assert_not_called()
                self.assertEqual((root / existing).read_bytes(), b'keep')
                self.assertFalse((root / other).exists())


if __name__ == '__main__':
    unittest.main()
