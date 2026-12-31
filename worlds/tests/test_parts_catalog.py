"""A names-only parts survey must neither install packs nor guess a load order."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import struct
import unittest
from zipfile import ZipFile

from worlds import parts_catalog as catalog
from worlds.crosscountry.records import group, plugin, rec, ref, sub


def sample():
    own = 1 << 24
    obj = rec('STAT', own + 7, sub('EDID', 'ExampleWheel') + sub('MODL', r'Clutter\Wheel.nif'))
    refs = ref(own + 8, own + 7, (0, 1, 2)) + ref(own + 9, 123, (0, 1, 2))
    # The first ref uses this plugin's wheel. The other points into the master.
    return plugin(group('STAT', 0, obj) + group('WRLD', 0, group(4, 1, refs)), 10, masters=('Example.esm',))


class Catalog(unittest.TestCase):
    def test_never_extracts_a_pack_and_keeps_native_paths_and_owners(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            pack = folder / 'Vehicles.zip'
            with ZipFile(pack, 'w') as dest:
                dest.writestr('Data/Example.esp', sample())
                dest.writestr('Data/Meshes/Clutter/Wheel.nif', b'example')
                dest.writestr('Data/Textures/Clutter/Wheel.dds', b'example')
                dest.writestr('Data/NVSE/plugins/example.dll', b'never read or run')
            with closing(sqlite3.connect(':memory:')) as db:
                catalog.collect([('Options', 'optional', pack)], db)
                self.assertEqual(db.execute('SELECT files, plugins FROM meta').fetchone(), (2, 1))
                self.assertEqual(db.execute('SELECT editor,path,refs FROM models').fetchone(),
                                 ('ExampleWheel', 'meshes/clutter/wheel.nif', 1))
                self.assertEqual(db.execute('SELECT insertions,overrides,refs,external FROM plugins').fetchone(),
                                 (2, 0, 2, 1))
                self.assertEqual(set(db.execute('SELECT source,local_id,refs FROM placements')),
                                 {('Example.esp', 7, 1), ('Example.esm', 123, 1)})
                self.assertEqual(list(folder.iterdir()), [pack])

    def test_bad_pack_does_not_replace_the_previous_database_or_leave_scratch(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            target = folder / 'parts.sqlite'
            pack = folder / 'Parts.zip'
            sources = [('Parts', 'optional', pack)]
            with ZipFile(pack, 'w') as dest:
                dest.writestr('meshes/vehicle.nif', b'x')
            catalog.write_catalog(sources, target)
            old = target.read_bytes()
            for name, payload in (('../escape.nif', b'x'), ('packed.bsa', b'unknown'),
                                  ('bad.esm', struct.pack('<4s5I', b'GRUP', 0, 0, 0, 0, 0)),
                                  ('bad.esp', sample()[:-1])):
                with self.subTest(name=name):
                    with ZipFile(pack, 'w') as dest:
                        dest.writestr(name, payload)
                    with self.assertRaises(ValueError):
                        catalog.write_catalog(sources, target)
                    self.assertEqual(target.read_bytes(), old)
                    self.assertEqual(set(folder.iterdir()), {target, pack})

    def test_rejects_a_database_unrelated_to_the_catalog(self):
        with TemporaryDirectory() as root:
            target = Path(root) / 'other.sqlite'
            with closing(sqlite3.connect(target)) as db:
                db.execute('CREATE TABLE journal(entry TEXT)')
            original = target.read_bytes()
            with self.assertRaisesRegex(ValueError, 'Not a parts catalog'):
                catalog.write_catalog([], target)
            self.assertEqual(target.read_bytes(), original)
