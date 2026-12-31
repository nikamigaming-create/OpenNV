"""Reads the board that draws.cpp fills in: for every frame its time, its draws and its triangles."""
import math
import mmap
import struct

import numpy as np

ROOM = 1 << 16
FRAME = np.dtype([('ms', '<f4'), ('draws', '<u4'), ('triangles', '<u4')])


class Meter:
    def __init__(self, name):
        self.board = mmap.mmap(-1, 8 + ROOM * FRAME.itemsize, tagname=name)
        self.begun = 0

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


def summary(rows):
    ms = np.sort(rows['ms'].astype(float))
    at = lambda part: round(float(ms[math.ceil(len(ms) * part) - 1]), 2)
    return dict(frames=len(rows), seconds=round(ms.sum() / 1000, 1), median=at(.5), p95=at(.95), p99=at(.99), worst=at(1),
                over25=int((ms > 25).sum()), over50=int((ms > 50).sum()), draws=int(np.median(rows['draws'])), most_draws=int(rows['draws'].max()),
                triangles=int(np.median(rows['triangles'])), most_triangles=int(rows['triangles'].max()))
