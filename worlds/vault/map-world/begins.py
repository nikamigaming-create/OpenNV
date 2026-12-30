"""The beginnings on the map: a glowing frame round the name of each place where a story can start. Looking at the name offers it."""
import ast, math, struct
from pathlib import Path
import numpy as np
import build as b
from wastes.classic import nif
from wastes.crosscountry.records import rec, sub

M, EYE = 70., (-3.05, 1.80)                         # units to a metre; where the stand's eyes are: south of the middle, and how high
PLACES = ['THE MOJAVE', 'CAPITAL WASTELAND', 'VAULT 13', 'ARROYO', 'BROTHERHOOD OF THE MIDWEST', 'THE LONG HAUL', 'FLORIDA']      # Choose.txt counts them in this order
SHOWN = ['The Mojave', 'Capital Wasteland', 'Vault 13', 'Arroyo', 'Brotherhood of the Midwest', 'The Long Haul', 'Florida']
FIRST, SCRIPT = 1 << 24 | 0x9a0, 1 << 24 | 0x9b0
AMBER = (1., .62, .16)


def plates(words, letters):
    """Where each name plate of the finished map stands: its middle, turn, lean, width and height, in metres."""
    text = Path(words).read_text(encoding='utf-8'); tree = ast.parse(text); paint = {'DARK': 0, 'RED': 0, 'CREAM': 0, 'SKY': 0}
    rows = next(eval(compile(ast.Expression(n.value), words, 'eval'), paint) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'LABELS')
    def away(x, y):                                 # a plate is long and thin: a step along it counts for a quarter
        turn = .55 * math.atan2(-x, y - EYE[0]); off = letters[:, :2] - (x, y)
        return np.hypot(off @ (math.cos(turn), math.sin(turn)) / 4, off @ (-math.sin(turn), math.cos(turn)))
    near = np.array([away(*r[1]) for r in rows]).argmin(0); found = {}
    for k, (lines, (x, y), cap, *_) in enumerate(rows):
        mine = letters[near == k]; turn = .55 * math.atan2(-x, y - EYE[0]); along = np.array([math.cos(turn), math.sin(turn)])
        wide, high, top = np.ptp((mine[:, :2] - (x, y)) @ along), cap * (1.72 + 1.36 * (len(lines) - 1)), mine[:, 2].max(); foot = top - high
        for _ in range(4): lean = math.atan2(EYE[1] - foot, math.hypot(x, y - EYE[0])) + math.radians(6); foot = top - .022 - high * math.cos(lean)
        found[' '.join(lines)] = (x, y, foot + .022, turn, lean, wide, high)
    return found


def made(folder, table, words, letters):
    """Writes the models, and gives the records and the places: (form, x, y, z)."""
    stuff = rec('SCPT', SCRIPT, sub('EDID', 'FCVaultBeginSCRIPT') + sub('SCHR', struct.pack('<IIIIHH', 0, 0, 4, 0, 0, 1)) + sub('SCDA', bytes((0x1d, 0, 0, 0))) + sub('SCTX', 'scn FCVaultBeginSCRIPT')); acts, rows = b'', []
    spots = plates(words, letters)
    for k, (name, shown) in enumerate(zip(PLACES, SHOWN)):
        x, y, z, turn, lean, wide, high = spots[name]; w, h, rim, out = wide * M / 2 + 1.2, high * M, 1.0, 1.2
        bars = [b.box((-w - rim, -.6, -out - rim), (w + rim, .6, -out), AMBER), b.box((-w - rim, -.6, h + out), (w + rim, .6, h + out + rim), AMBER), b.box((-w - rim, -.6, -out), (-w, .6, h + out), AMBER), b.box((w, -.6, -out), (w + rim, .6, h + out), AMBER)]
        body = b.box((-w - rim, -1.4, -out - rim), (w + rim, 1.4, h + out + rim), AMBER)
        c, s, cl, sl = math.cos(turn), math.sin(turn), math.cos(-lean), math.sin(-lean); way = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cl, -sl], [0, sl, cl]])
        for m in (*bars, body): m.v, m.n = m.v @ way.T, m.n @ way.T
        (folder / f'Begin{k}.nif').write_bytes(b.model(f'{b.KEY}Begin{k}', [b.Piece(bars, bright=True)], (body.v, body.t)))
        low, top = np.floor(body.v.min(0)).astype(int), np.ceil(body.v.max(0)).astype(int)
        acts += rec('ACTI', FIRST + k, sub('EDID', f'{b.KEY}Begin{k}') + sub('OBND', struct.pack('<6h', *low, *top)) + sub('FULL', shown) + sub('MODL', f'{b.FOLDER}\\Begin{k}.nif') + sub('SCRI', struct.pack('<I', SCRIPT)))
        rows.append((FIRST + k, table[0] + x * M, table[1] + y * M, z * M))
        print(f'{shown:28} at {x:5.2f} {y:5.2f} {z:5.2f}, {wide:.2f} x {high:.2f} m')
    return stuff, acts, rows
