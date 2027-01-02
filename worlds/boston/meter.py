"""Reads the board that draws.cpp fills in: for every frame its time, the work in it, its draws and its triangles."""
import math
import mmap
import struct

import numpy as np

from . import pixel

ROOM = 1 << 16
FRAME = np.dtype([('ms', '<f4'), ('work', '<f4'), ('draws', '<u4'), ('triangles', '<u4')])


class Meter:
    def __init__(self, name):
        self.board = mmap.mmap(-1, 8 + ROOM * FRAME.itemsize + pixel.SIZE, tagname=name)
        self.pixels = pixel.Question(self.board, 8 + ROOM * FRAME.itemsize)
        self.begun = 0

    def pace(self, ms):
        """The shortest time a picture may take from now on. 0: as fast as it can."""
        struct.pack_into('<f', self.board, 4, ms)

    def count(self):
        return struct.unpack_from('<I', self.board)[0]

    def start(self):
        self.begun = self.count()

    def stop(self):
        """The frames since ``start``, without the one that was under way."""
        end = self.count()
        many = end - self.begun
        if not 1 < many < ROOM:
            raise RuntimeError(f'{many} frames on the board')
        rows = np.frombuffer(bytes(self.board), FRAME, ROOM, 8)
        return rows[np.arange(self.begun + 1, end) % ROOM]


def stutters(rows, least=50):
    """The long frames: how many seconds after the start each one came, and how many milliseconds it took."""
    ms = rows['ms'].astype(float)
    begun = np.cumsum(ms) - ms
    return [[round(begun[k] / 1000, 1), round(ms[k])] for k in np.flatnonzero(ms > least)]


def summary(rows):
    ms, work = np.sort(rows['ms'].astype(float)), np.sort(rows['work'].astype(float))
    at = lambda part, of=ms: round(float(of[math.ceil(len(of) * part) - 1]), 2)
    return dict(frames=len(rows), seconds=round(ms.sum() / 1000, 1), median=at(.5), p95=at(.95), p99=at(.99), worst=at(1), work=at(.5, work), work95=at(.95, work), work99=at(.99, work),
                over25=int((ms > 25).sum()), over50=int((ms > 50).sum()), draws=int(np.median(rows['draws'])), most_draws=int(rows['draws'].max()),
                triangles=int(np.median(rows['triangles'])), most_triangles=int(rows['triangles'].max()))
