"""Check the small parts of the Fallout Tactics builder that need no game: python worlds/tests/check-tactics-parts.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.tactics import rasters
from worlds.tactics.people import People
from worlds.tactics.things import sparser

board = np.zeros((40, 60), bool)
board[7, 11] = board[30, 50] = True
rows, columns = np.indices(board.shape)
true = np.minimum(np.hypot(rows - 7, columns - 11), np.hypot(rows - 30, columns - 50))
assert np.allclose(rasters.distance(board), true)
assert np.isinf(rasters.distance(np.zeros((3, 3), bool))).all()
assert rasters.lowest(np.where(board, -1., 0.), 1).sum() == -18
assert np.allclose(rasters.blur(np.full((9, 9), 3.), 1.2), 3)

triangle = np.array([[[0, 0, 0], [400, 0, 0], [0, 300, 0]]], 'f8')
spots = np.concatenate(list(rasters.dots(triangle, 20.)))
squares = {tuple(spot) for spot in np.floor(spots[:, :2] / 32).astype(int)}
inside = {(x, y) for x in range(13) for y in range(10) if ((x + .5) * 32) / 400 + ((y + .5) * 32) / 300 < 1}
assert inside <= squares, 'a square under a triangle was missed'

# Unturned people look north, and a quarter turn to the left ends in the west.
assert People._yaw([0, 0, 0, 1]) == 0
assert round(People._yaw([0, .70710677, 0, .70710677])) == 270

# The larger of two blades stays when there is room for one only.
v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [9, 9, 0], [14, 9, 0], [9, 14, 0]], 'f4')
kept = sparser((v, v, v[:, :2], v, np.array([[0, 1, 2], [3, 4, 5]])), 1)[4]
assert kept.tolist() == [[3, 4, 5]]
print('all parts are right')
