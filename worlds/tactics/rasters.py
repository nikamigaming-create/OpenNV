"""The few things done to boards of numbers that need the neighbours of every square."""
import numpy as np

MANY = 2 ** 20                            # points made at once, so that a whole town does not fill the memory


def shifted(board, down, right):
    """The board moved by whole squares, with its edge repeated where nothing comes in."""
    rows = np.clip(np.arange(board.shape[0]) - down, 0, board.shape[0] - 1)
    columns = np.clip(np.arange(board.shape[1]) - right, 0, board.shape[1] - 1)
    return board[rows][:, columns]


def blur(board, wide):
    """A soft copy. ``wide`` is the spread in squares."""
    reach = int(np.ceil(3 * wide))
    weights = np.exp(-.5 * (np.arange(-reach, reach + 1) / wide) ** 2)
    weights /= weights.sum()
    across = sum(weight * shifted(board, 0, step - reach) for step, weight in enumerate(weights))
    return sum(weight * shifted(across, step - reach, 0) for step, weight in enumerate(weights))


def lowest(board, reach):
    """The lowest number within so many squares each way."""
    for axis in ((1, 0), (0, 1)):
        board = np.min([shifted(board, *(step * way for way in axis)) for step in range(-reach, reach + 1)], axis=0)
    return board


def nearest(full):
    """Row and column of the nearest full square for each square, by jumps that halve."""
    rows, columns = np.indices(full.shape)
    best_row, best_column = np.where(full, rows, -10 ** 6), np.where(full, columns, -10 ** 6)
    jump = max(full.shape)
    while jump := jump // 2:
        for down in (-jump, 0, jump):
            for right in (-jump, 0, jump):
                row, column = shifted(best_row, down, right), shifted(best_column, down, right)
                nearer = np.hypot(row - rows, column - columns) < np.hypot(best_row - rows, best_column - columns)
                best_row, best_column = np.where(nearer, row, best_row), np.where(nearer, column, best_column)
    return best_row, best_column


def distance(full):
    """Squares to the nearest full one."""
    if not full.any(): return np.full(full.shape, np.inf)
    rows, columns = np.indices(full.shape)
    row, column = nearest(full)
    return np.hypot(row - rows, column - columns)


def scattered(corners, apart):
    """Points all over some triangles, close enough that no square between them is missed: the numbers of some triangles, and the points of each."""
    longest = max(np.linalg.norm(corners[:, i] - corners[:, i - 1], axis=1).max() for i in range(3)) if len(corners) else 0
    long = np.max([np.linalg.norm(corners[:, i] - corners[:, i - 1], axis=1) for i in range(3)], axis=0)
    for parts in range(1, int(np.ceil(longest / apart)) + 1):
        which = np.nonzero((long <= parts * apart) & (long > (parts - 1) * apart))[0]
        if not len(which): continue
        shares = np.array([(i, j, parts - i - j) for i in range(parts + 1) for j in range(parts + 1 - i)]) / parts
        few = max(1, MANY // len(shares))
        for first in range(0, len(which), few):
            some = which[first:first + few]
            yield some, np.einsum('si,nij->nsj', shares, corners[some])


def dots(corners, apart):
    """The same points without the triangles they belong to."""
    for _, points in scattered(corners, apart): yield points.reshape(-1, 3)
