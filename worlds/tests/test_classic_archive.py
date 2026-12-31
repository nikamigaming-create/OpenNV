"""Small BSA fixtures for the streaming archive writer."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from worlds.classic import archive


class Archive(unittest.TestCase):
    def test_stream_is_identical_to_the_previously_packed_fixture(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / 'input'
            source.write_bytes(b'gold')
            output = Path(folder) / 'main.bsa'
            files = {'Meshes/path/Hill.Nif': b'tree', 'Textures/path/Stream.dds': source,
                     'Textures/Light.dds': b'gold', 'sound/Foley/Knock.wav': b'wood'}
            for order in (files, dict(reversed(list(files.items())))):
                self.assertEqual(archive.write(output, order), (4, 3))
                self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(),
                                 '4376e37528f5c494f3de42b8bebd86c154f5e5a02464dad92cc64a1201378c3b')

    def test_incomplete_input_preserves_the_runnable_archive(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'main.bsa'
            output.write_bytes(b'working')
            with self.assertRaises(FileNotFoundError):
                archive.write(output, {'a/test.dds': b'new', 'b/test.dds': Path(folder) / 'missing'})
            self.assertEqual(output.read_bytes(), b'working')
            self.assertEqual(list(Path(folder).iterdir()), [output])

    def test_duplicate_names_fail_before_output(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'main.bsa'
            with self.assertRaisesRegex(ValueError, 'look alike'):
                archive.write(output, {'a/one.nif': b'A', 'A/One.NIF': b'B'})
            self.assertFalse(output.exists())
