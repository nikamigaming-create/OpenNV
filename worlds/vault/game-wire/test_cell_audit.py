"""Exercise the complete source lookup and the independent little-endian reader."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

import cell_audit


class Cells(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.profile = self.root / 'organizer/profiles/ttw'
        self.profile.mkdir(parents=True)
        (self.profile / 'modlist.txt').write_text('# order\n+Chosen\n+Other\n')
        for name in ('plugins', 'loadorder'):
            (self.profile / (name + '.txt')).write_text('test.esm\n')
        self.source = self.root / 'organizer/mods/Chosen/test.esm'
        self.source.parent.mkdir(parents=True)
        self.source.touch()

    def test_resolve_only_active_sources(self):
        self.assertEqual(cell_audit.sources(self.root), [self.source])
        over = self.root / 'organizer/overwrite/test.esm'
        over.parent.mkdir()
        over.touch()
        self.assertEqual(cell_audit.sources(self.root), [over])
        (self.profile / 'plugins.txt').write_text('test.esm\ntest.esm\n')
        with self.assertRaises(ValueError):
            cell_audit.sources(self.root)
        (self.profile / 'modlist.txt').write_text('+..\n')
        with self.assertRaises(ValueError):
            cell_audit.sources(self.root)

    def test_sparse_tables_and_corruption(self):
        dotnet = os.environ.get('OPENNV_DOTNET') or 'D:/code/gd/dotnet/dotnet.exe'
        if not Path(dotnet).is_file():
            dotnet = shutil.which('dotnet')
        if not dotnet:
            self.skipTest('Requires the .NET 10 SDK')

        def record(tag, key, body):
            return struct.pack('<4sIII8x', tag, len(body), 0, key) + body

        def group(kind, body):
            return struct.pack('<4sIII8x', b'GRUP', 24 + len(body), 12, kind) + body

        world = record(b'WRLD', 12, struct.pack('<4sHff4sHff', b'NAM0', 8, -4096., 0., b'NAM9', 8, 4096., 4096.))
        a = record(b'CELL', 13, struct.pack('<4sHii', b'XCLC', 8, -1, 0))
        b = record(b'CELL', 14, struct.pack('<4sHiii', b'XCLC', 12, 1, 1, 0))
        self.source.write_bytes(record(b'TES4', 0, b'') + world + group(1, group(4, group(5, a + b))))
        first = len(world) + 3 * 24
        data = struct.pack('<4s5I4iI6I', b'OMAP', 1, 1, 1, 24, 24, -1, 0, 1, 1, 6,
                           first, 0, 0, 0, 0, first + len(a))
        audit = self.root / 'cells.bin'
        project = cell_audit.PROJECT
        cmd = [dotnet, 'run', '--project', project, '-c', 'Release']
        samples = [(data, 0), (data[:-1], 1), (data + b'!', 1)]
        # Wrong base, swapped origin, missing occupied slot and an extra nonzero slot.
        for index in (20, 24, 44, 48):
            samples.append((data[:index] + bytes([data[index] ^ 1]) + data[index + 1:], 1))
        for i, (raw, code) in enumerate(samples):
            with self.subTest(sample=i):
                audit.write_bytes(raw)
                exe = cmd if not i else [dotnet, project.parent / 'bin/Release/net10.0/IndexAudit.dll']
                run = subprocess.run([*exe, *(['--'] if not i else []), audit, self.source],
                                     capture_output=True, text=True, timeout=90)
                self.assertEqual(run.returncode, code, run.stdout + run.stderr)
                if code:
                    self.assertIn('Cell audit failed', run.stderr)
                else:
                    self.assertIn('Verified 1 tables and 2 cells', run.stdout)


if __name__ == '__main__':
    unittest.main()
