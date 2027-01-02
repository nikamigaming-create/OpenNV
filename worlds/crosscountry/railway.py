"""The Mojave's railway as one line, read from the track pieces the game itself put down.

A run is the longest chain of pieces whose ends meet. Each point is the middle of the rails, at their top.
"""
import math
from pathlib import Path
import struct
import zlib

import numpy as np

WASTELAND = 0x0DA726
TOP = 49.                              # of the rail, above the piece's own floor
STEP = 256.
JOINT = 420.                           # pieces further apart than this do not belong together


def middle(piece):
    """The centre line of one piece in its own frame, or None for one that branches."""
    if any(kind in piece for kind in ('curveyl', 'curveyr', 'intersection')):
        return None
    if 'curve' in piece:
        a, b, steps = np.array((-128., -1216.)), np.array((366., 1204.)), np.linspace(0, 1, 9)
        across, along = b - a
        bend = 2 * math.atan2(across, along)
        radius = math.hypot(across, along) / 2 / math.sin(bend / 2)
        return np.c_[a[0] + radius * (1 - np.cos(steps * bend)), a[1] + radius * np.sin(steps * bend)]
    ends = {'straightlong': (-1241, 1241), 'strait01': (-256, 256), 'straits2b': (-768, 256), 'straits3b': (-1280, 256), 'straits4b': (-1792, 256)}
    for kind, (low, high) in ends.items():
        if kind in piece:
            return np.array(((0., low), (0., high)))
    raise ValueError(f'Unknown track {piece}')


def fields(raw):
    at, big = 0, 0
    while at + 6 <= len(raw):
        tag, size = struct.unpack_from('<4sH', raw, at)
        at += 6
        if tag == b'XXXX':
            big = struct.unpack_from('<I', raw, at)[0]
        else:
            size, big = big or size, 0
            yield tag, bytes(raw[at:at + size])
        at += size


def pieces(game):
    """Every rail in the open Mojave: its model and where it lies."""
    data = memoryview((Path(game) / 'FalloutNV.esm').read_bytes())
    models, found = {}, []

    def body(at, size, flags):
        raw = data[at + 24:at + 24 + size]
        return zlib.decompress(raw[4:]) if flags & 0x40000 else raw

    def walk(at, end):
        while at < end:
            tag, size = struct.unpack_from('<4sI', data, at)
            if tag == b'GRUP':
                label, kind = struct.unpack_from('<4si', data, at + 8)
                if not (kind == 0 and label not in (b'STAT', b'SCOL', b'WRLD') or kind == 1 and struct.unpack('<I', label)[0] != WASTELAND):
                    walk(at + 24, at + size)
                at += size
                continue
            flags, form = struct.unpack_from('<II', data, at + 8)
            if tag in (b'STAT', b'SCOL'):
                model = dict(fields(body(at, size, flags))).get(b'MODL', b'').decode('cp1252').strip('\0').lower()
                if 'metroextrails' in model:
                    models[form] = model
            elif tag == b'REFR':
                known = dict(fields(body(at, size, flags)))
                if b'DATA' in known:
                    found.append((struct.unpack('<I', known[b'NAME'])[0], struct.unpack('<6f', known[b'DATA'])))
            at += 24 + size

    walk(0, len(data))
    return [(models[base], at) for base, at in found if base in models]


def lines(laid):
    """Chains of pieces, longest first, each as points along the rails."""
    parts = []
    for name, (x, y, z, rx, ry, rz) in laid:
        flat = middle(name)
        if flat is None:
            continue
        (cx, sx), (cy, sy), (cz, sz) = ((math.cos(a), math.sin(a)) for a in (rx, ry, rz))
        turn = np.array(((cz, sz, 0), (-sz, cz, 0), (0, 0, 1))) @ np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))) @ np.array(((1, 0, 0), (0, cx, sx), (0, -sx, cx)))
        parts.append(np.c_[flat, np.full(len(flat), TOP)] @ turn.T + (x, y, z))
    ends = [(p[0], p[0] - p[1]) if i == 0 else (p[-1], p[-1] - p[-2]) for p in parts for i in (0, 1)]
    joints = []
    for i, (p, out) in enumerate(ends):
        for j, (q, other) in enumerate(ends[:i]):
            gap = np.linalg.norm(p - q)
            if i // 2 != j // 2 and gap < JOINT and out @ other < -.8 * np.linalg.norm(out) * np.linalg.norm(other):
                joints.append((gap, i, j))
    mate = {}
    for _, i, j in sorted(joints):
        if i not in mate and j not in mate:
            mate[i], mate[j] = j, i
    seen, chains = set(), []
    for start in range(len(parts)):
        if start in seen:
            continue
        at, passed = 2 * start, set()
        while at in mate and mate[at] // 2 not in passed:                       # back to one end first
            passed.add(at // 2)
            at = mate[at] ^ 1
        run = []
        while at // 2 not in seen:
            seen.add(at // 2)
            run.append(parts[at // 2] if at % 2 == 0 else parts[at // 2][::-1])
            if at ^ 1 not in mate:
                break
            at = mate[at ^ 1]
        chains.append(np.vstack(run))
    return sorted(chains, key=lambda c: -length(c))


def length(points):
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def even(points, step=STEP):
    """The same line in steps of one length, without the little overlaps where pieces meet."""
    kept = [points[0]]
    for i, point in enumerate(points[1:], 1):
        way = kept[-1] - kept[-2] if len(kept) > 1 else points[i] - points[0]
        if (point - kept[-1]) @ way > 40 * np.linalg.norm(way):
            kept.append(point)
    kept = np.array(kept)
    reach = np.r_[0, np.cumsum(np.linalg.norm(np.diff(kept, axis=0), axis=1))]
    at = np.arange(0, reach[-1], step)
    line = np.c_[[np.interp(at, reach, kept[:, i]) for i in range(3)]].T
    line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    return line


def western(game):
    """South to north from the foot of the hills, through the freight yard. The yard's own switch joins the two runs."""
    chains = lines(pieces(game))[:2]
    runs = sorted((c if c[0, 1] < c[-1, 1] else c[::-1] for c in chains), key=lambda c: c[0, 1])
    return even(np.vstack(runs))
