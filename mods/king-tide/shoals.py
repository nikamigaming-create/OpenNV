"""What holds the airboat. The story moves the boat by itself, so nothing of the game stops it at a wall. This asks the models where the water
is open and writes that down as scripts: Walls.txt finds the square the boat is in, and the script of that square says 1 where it cannot go."""
import numpy as np

import city

UNIT, GRID = city.UNIT, 70.                # units of one place of the map: a metre
SQUARE = 4096
HULL = -25., 95.                           # from how deep to how high the boat can strike something, in units
THICK = 290.                               # no slab of the fallen road is thicker
ROOM = 2                                   # places that its sides need
BEGIN = 3., -100.                          # where the boat lies when the story begins: whatever water it can reach from there is open
LANDING = -24., 12., 34., 60.              # round the raft the story itself leads the boat
MOST = 46                                  # boxes in one script


def struck(shapes, half):
    """Places that something stands in at the height of the boat. ``shapes``: corners of faces in the land, by threes."""
    wide = int(2 * half / GRID)
    map_ = np.zeros((wide, wide), bool)
    for faces in shapes:
        spots = dotted(faces[(faces[..., 2].min(1) < HULL[1] + THICK) & (faces[..., 2].max(1) > HULL[0] - THICK)])
        at = ((spots[:, :2] + half) / GRID).astype(int)
        inside = ((at >= 0) & (at < wide)).all(1)
        at, high = tuple(at[inside].T), spots[inside, 2]
        here = (high > HULL[0]) & (high < HULL[1])
        map_[at[0][here], at[1][here]] = True
        # A slab can lie so that its top is over the boat and its bottom under it. Then there is no face at the height of the boat, and still no way through.
        over, under = np.full(map_.shape, np.inf), np.full(map_.shape, -np.inf)
        np.minimum.at(over, at, np.where(high >= HULL[1], high, np.inf))
        np.maximum.at(under, at, np.where(high <= HULL[0], high, -np.inf))
        map_ |= over - under < THICK
    return map_


def dotted(faces):
    """Dots all over faces, closer together than the places of the map."""
    a, b, c = (faces[:, n] for n in range(3))
    many = np.ceil(np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2 / (GRID * .4) ** 2).astype(int) + 2
    face = np.repeat(np.arange(len(faces)), many)
    u, v = np.random.default_rng(9).random((2, len(face)))
    folded = u + v > 1
    u[folded], v[folded] = 1 - u[folded], 1 - v[folded]
    return a[face] + (b - a)[face] * u[:, None] + (c - a)[face] * v[:, None]


def grown(map_, by):
    """The same places and all around them."""
    for _ in range(by): map_ = map_ | np.roll(map_, 1, 0) | np.roll(map_, -1, 0) | np.roll(map_, 1, 1) | np.roll(map_, -1, 1)
    return map_


def reached(blocked, start):
    """All open water that hangs together with ``start``."""
    open_, wave = np.zeros_like(blocked), np.zeros_like(blocked)
    wave[start] = True
    while wave.any():
        open_ |= wave
        wave = grown(wave, 1) & ~blocked & ~open_
    return open_


def boxes(blocked):
    """Blocked places as few boxes: (west, south, east, north), in places."""
    left, found = blocked.copy(), []
    for i, j in np.argwhere(blocked):
        if not left[i, j]: continue
        n = m = 1
        while j + m < left.shape[1] and left[i, j + m]: m += 1
        while i + n < left.shape[0] and left[i + n, j:j + m].all(): n += 1
        left[i:i + n, j:j + m] = False
        found.append((i, j, i + n, j + m))
    return found


def chart(shapes, half):
    """Where the boat cannot go, as a map, and the same with what it cannot reach."""
    blocked = grown(struck(shapes, half), ROOM)
    place = lambda v: int((v * UNIT + half) / GRID)
    west, south, east, north = map(place, LANDING)
    blocked[west:east, south:north] = False
    return ~reached(blocked, (place(BEGIN[0]), place(BEGIN[1])))


HEAD = '; {}\n; Written by shoals.py out of the models of the houses: do not change it here.\n'


def write(folder, shapes, half):
    """Writes the scripts. Gives how many boxes there are, and the map."""
    blocked = chart(shapes, half)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.txt'): old.unlink()
    wide, total, lines = int(SQUARE / GRID), 0, []
    reach = int(half // SQUARE)
    for x in range(-reach, reach):
        row = []
        for y in range(-reach, reach):
            west, south = x * SQUARE, y * SQUARE
            i, j = (int(np.floor((v + half) / GRID)) for v in (west, south))
            part = blocked[i:i + wide + 2, j:j + wide + 2]
            if not part.any(): continue
            found = [tuple(int(v) for v in (round((i + a) * GRID - half), round((j + b) * GRID - half), round((i + c) * GRID - half), round((j + d) * GRID - half))) for a, b, c, d in boxes(part)]
            total += len(found)
            name = f'{x + reach}_{y + reach}.txt'
            (folder / name).write_text(square(found))
            row.append((y, name))
        if row: lines.append((x, row))
    (folder.parent / 'Walls.txt').write_text(finder(lines))
    return total, blocked


def square(found):
    """The script of one square. Its boxes are asked in two halves, so that no frame asks more than it must."""
    def asked(part, deep):
        if len(part) <= 12:
            tests = [f'{"elseif" if n else "if"} fX > {w} && fX < {e} && fY > {s} && fY < {t}\n    SetFunctionValue 1' for n, (w, s, e, t) in enumerate(part)]
            return '\n'.join((*tests, 'endif')) if tests else ''
        axis = deep % 2
        line = sorted(box[axis] for box in part)[len(part) // 2]
        below, above = [box for box in part if box[axis] < line], [box for box in part if box[axis + 2] > line]
        if max(len(below), len(above)) == len(part):
            if deep > 8: return '\n'.join(asked(part[n:n + 12], deep) for n in range(0, len(part), 12))
            return asked(part, deep + 1)
        return f'if {"fX fY".split()[axis]} < {line}\n{asked(below, deep + 1)}\nelse\n{asked(above, deep + 1)}\nendif'
    return HEAD.format('Is the boat in a wall here? One square of the city.') + f'float fX\nfloat fY\nbegin function {{ fX, fY }}\nSetFunctionValue 0\n{asked(found, 0)}\nend\n'


def finder(lines):
    """Walls.txt: which script knows the place."""
    said = []
    for n, (x, row) in enumerate(lines):
        said.append(f'    {"elseif" if n else "if"} fX < {(x + 1) * SQUARE}')
        for m, (y, name) in enumerate(row):
            said.append(f'        {"elseif" if m else "if"} fY >= {y * SQUARE} && fY < {(y + 1) * SQUARE}\n            let rSquare := CompileScript "KingTide/Walls/{name}"')
        said.append('        endif')
    return HEAD.format('Gives 1 where a house, a wreck or the fallen road is in the way of the boat.') + 'float fX\nfloat fY\nref rSquare\nint iHit\nbegin function { fX, fY }\n    SetFunctionValue 0\n' + '\n'.join(said) + \
        '\n    endif\n    if IsFormValid rSquare\n        let iHit := Call rSquare fX fY\n        SetFunctionValue iHit\n    endif\nend\n'
