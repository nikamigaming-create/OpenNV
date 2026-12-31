"""Test the private UHD capture queue on tiny synthetic frame buffers."""
import io
import queue
import struct
import threading
from types import SimpleNamespace
import unittest

import flight_film as film


class Memory(queue.Queue):
    def __init__(self, size):
        super().__init__(size)
        for _ in range(size):
            self.put_nowait(bytearray(4))


class Camera(unittest.TestCase):
    def camera(self):
        cam = film.FlatCamera.__new__(film.FlatCamera)
        threading.Thread.__init__(cam, daemon=True)
        cam.over = threading.Event()
        cam.lost, cam.peak, cam.problem, cam.stamps = 0, 0, None, []
        cam.slot, cam.slots, cam.uhd = 12, 8, True
        cam.shared = bytearray(film.RING + cam.slots * cam.slot)
        cam.spare, cam.waiting = Memory(10), queue.Queue(10)
        cam.out = SimpleNamespace(stdin=io.BytesIO())
        return cam

    def test_write_returns_buffers_and_checks_short_writes(self):
        cam = self.camera()
        for i in range(3):
            block = cam.spare.get_nowait()
            block[:] = bytes([i]) * 4
            cam.waiting.put_nowait(block)
        cam.waiting.put_nowait(None)
        cam.write()
        self.assertEqual(cam.out.stdin.getvalue(), bytes(4) + b'\1'*4 + b'\2'*4)
        self.assertEqual(cam.spare.qsize(), 10)
        cam.out.stdin = SimpleNamespace(write=lambda frame: 3)
        cam.waiting.put_nowait(cam.spare.get_nowait())
        cam.write()
        self.assertIsInstance(cam.problem, OSError)

    def test_ring_copy_survives_reuse_and_rejects_lapping(self):
        from unittest.mock import patch
        for produced, dropped in ((3, 0), (9, 3)):
            cam = self.camera()
            cam.over.set()
            for i in range(produced):
                struct.pack_into('<qi', cam.shared, film.RING + (i % cam.slots) * cam.slot, (i+1)*10000000, i)
            unpack = struct.unpack_from
            first = True

            def sample(*args):
                nonlocal first
                if first:
                    first = False
                    struct.pack_into('<q', cam.shared, 16, produced)
                    return (0,)
                return unpack(*args)

            with patch.object(film.struct, 'unpack_from', side_effect=sample):
                cam.run()
            self.assertEqual(cam.lost, dropped)
            self.assertEqual(cam.stamps, list(range(dropped+1, produced+1)))
            cam.shared[:] = bytes(len(cam.shared))
            cam.waiting.put_nowait(None)
            cam.write()
            expected = b''.join(struct.pack('<i', i) for i in range(dropped, produced))
            self.assertEqual(cam.out.stdin.getvalue(), expected)


if __name__ == '__main__':
    unittest.main()
