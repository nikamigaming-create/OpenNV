import struct
import tempfile
from pathlib import Path
import unittest

import headset_parts as parts


class HeadsetParts(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / 'local build'
        self.output = self.root / parts.FOLDER
        self.overwrite = self.root / 'overwrite'
        for path in parts.plugins(self.source):
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(path.stem)
        (self.source / 'NVSE/Plugins/TTWVR.dll').write_text('unrelated')

    def test_stage_only_existing_companion_names(self):
        digest = parts.verify_profile(self.source, [self.source], self.overwrite)
        self.assertEqual(digest, parts.stage(self.source, self.output))
        self.assertEqual(set(self.output.rglob('*.dll')), set(parts.plugins(self.output)))
        with self.assertRaises(FileExistsError):
            parts.stage(self.source, self.output)
        modules = [{'name': p.name.lower(), 'path': str(p)} for p in parts.plugins(self.output)]
        self.assertEqual(digest, parts.verify_loaded(self.output, modules))
        for wrong in [modules[1:], [*modules, modules[0]],
                      [{**modules[0], 'path': str(parts.plugins(self.source)[0])}, *modules[1:]]]:
            with self.assertRaises(RuntimeError):
                parts.verify_loaded(self.output, wrong)

    def test_relocated_x86_header_is_the_only_exception(self):
        nt, size = 160, 512
        data = bytearray(size)
        data[:2] = b'MZ'
        struct.pack_into('<I', data, 60, nt)
        data[nt:nt+6] = b'PE\0\0\x4c\x01'
        struct.pack_into('<I', data, nt+52, 0x10000)
        struct.pack_into('<II', data, nt+80, 8192, size)
        dll = parts.plugins(self.source)[0]
        dll.write_bytes(data)
        module = {'size': 8192, 'base': 0x20000}

        def observed(start, n):
            self.assertEqual((start, n), (module['base'], size))
            return bytes(data)

        self.assertTrue(parts.image_matches(dll, module, observed))
        struct.pack_into('<I', data, nt+52, module['base'])
        self.assertTrue(parts.image_matches(dll, module, observed))
        for change in (nt+8, nt+53, nt+300):
            data[change] ^= 1
            with self.assertRaises(RuntimeError):
                parts.image_matches(dll, module, observed)
            data[change] ^= 1
        with self.assertRaises(RuntimeError):
            parts.image_matches(dll, module, lambda *_: bytes(data[:-1]))
        with self.assertRaises(RuntimeError):
            parts.image_matches(dll, dict(module, size=8193), observed)
        dll.write_bytes(data[:nt+6])
        self.assertFalse(parts.image_matches(dll, module, observed))

    def test_incomplete_or_conflicting_profile(self):
        with self.assertRaises(RuntimeError):
            parts.verify_profile(self.source, [], self.overwrite)
        with self.assertRaises(RuntimeError):
            parts.verify_profile(self.source, [self.source], self.source)
        parts.plugins(self.source)[-1].unlink()
        with self.assertRaises(FileNotFoundError):
            parts.stage(self.source, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
