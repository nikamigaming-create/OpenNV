"""RobCo's machines as the game needs them: what shapes/robco.py built wears its own photograph, every valve and lamp can go out by itself, and the
glowing letters are traced, dot by dot, from the terminal font of the player's own game. python machines.py writes machines_parts.hpp for the plugin.
"""
import pickle, struct
from pathlib import Path
import cv2, numpy as np
import cast                                                              # finds the builder
import build as b

HERE, SIDE, EYE = Path(__file__).parent, 2048, 150.
# as in shapes/robco.py: where the middle is over the eyes, half the width that was photographed, the size of the photograph, and its first row in the texture
SHOTS = {'Board': (37., 89., (2048, 300), 0), 'Speaker': (-44.4, 68.5, (2048, 156), 600), 'Terminal': (0., 67.5, (1800, 1240), 760)}
LIT = 300                                                                # the board once more, with everything on
SEGMENTS, FIRST, PITCH, TUBES, NAMES, JEWELS = 20, 17.6, 3.1, 4.35, -4.4, (71.4, 78.6)
FONT = 'textures\\fonts\\fixedsys_comp_uniform_width'
CELL, CAPITAL, SLIM = 17, 17, .78                                        # dots from one letter to the next, the height of a capital, and how much slimmer than drawn
GREEN = (.13, 1., .50)

def calmed(seen):
    """A lamp mirrored in the terminal's glass stays, but only as bright as the letters over it can bear."""
    high, half, (wide, tall), _ = SHOTS['Terminal']
    scale = wide / 2 / half
    left, right = (int(wide / 2 + x * scale) for x in (-54, 54))
    top, bottom = (int(tall / 2 - (z - high) * scale) for z in (37, -29))
    glass = seen[top:bottom, left:right]
    seen[top:bottom, left:right] = np.minimum(glass, 26 + (glass - 26) * .22)
    return seen

def photograph():
    """All photographs in one picture. Their colours run on past the edges, so that no edge gets a dark line."""
    whole = np.zeros((SIDE, SIDE, 4), np.float32)
    whole[..., 3] = 255
    for name, row in (('Board', 0), ('BoardOn', LIT), ('Speaker', SHOTS['Speaker'][3]), ('Terminal', SHOTS['Terminal'][3])):
        seen = cv2.imread(str(HERE / 'obj' / f'robco-{name}.png'), -1).astype(np.float32)
        if name == 'Terminal': seen[..., :3] = calmed(seen[..., :3])
        there = seen[..., 3:] / 255
        run, weight = cv2.GaussianBlur(seen[..., :3] * there, (0, 0), 3), cv2.GaussianBlur(there, (0, 0), 3)[..., None]
        whole[row:row + len(seen), :seen.shape[1], :3] = (seen[..., :3] * there + run / np.maximum(weight, .02) * (1 - there))[..., ::-1]
    return whole

def on_the_photograph(name, v, lit=False):
    """Where a point is in the picture, seen from the player's eyes."""
    high, half, (wide, tall), row = SHOTS[name]
    near = EYE / (EYE + v[:, 1])
    x, z = v[:, 0] * near, (v[:, 2] + high) * near - high
    return np.c_[(x / half + 1) / 2 * wide, tall / 2 - z / half / 2 * wide + row + (LIT if lit else 0)] / SIDE

def wearing(name, v, t, lit=False):
    n = np.tile((0., -1, 0), (len(v), 1))
    return b.nif.Mesh(b.nif.Skin(b.art('Machines'), b.art('flat_n')), v, n, on_the_photograph(name, v, lit), np.ones((len(v), 4)), t)

def housing(name):
    """Everything the eyes can see of it."""
    data = np.load(HERE / 'shapes' / f'robco-{name}.npz')
    v, t = data['v'].astype(float), data['t']
    high, half, (wide, tall), _ = SHOTS[name]
    face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    towards = np.array((0, -EYE, -high)) - v[t[:, 0]]
    top = half * tall / wide
    t = t[((face * towards).sum(1) > 0) & (np.abs(face).sum(1) > 1e-9) & (np.abs(v[t][:, :, 2]).max(1) < top + 14)]
    used, t = np.unique(t, return_inverse=True)
    return wearing(name, v[used], t.reshape(-1, 3))

def patch(low, high, y):
    """A piece of the lit photograph, just before the thing it shows."""
    v = np.array([(low[0], y, low[1]), (high[0], y, low[1]), (high[0], y, high[1]), (low[0], y, high[1])], float)
    return wearing('Board', v, np.array([(0, 1, 2), (0, 2, 3)]), lit=True)

def parts():
    """{machine: [(name, mesh)]}: valves and lamps lie over the dark machine, and are taken away when they go out."""
    # the valves stand behind their window
    board = [('Machine', housing('Board'))]
    before = -1.75
    shrinks = (EYE + before) / (EYE + .9)
    for side, sign in (('A', -1), ('B', 1)):
        for k in range(SEGMENTS):
            low, high = (FIRST + PITCH * (k + end) for end in (-.5, .5))
            low, high = low * shrinks - (.6 if k == 0 else 0), high * shrinks + (1.4 if k == SEGMENTS - 1 else 0)
            x = sorted((sign * low, sign * high))
            board.append((f'{side}Tube{k}', patch((x[0], TUBES - 3.1), (x[1], TUBES + 3.1), before)))
        for k, x in enumerate(JEWELS): board.append((f'{side}Won{k}', patch((sign * x - 2.1, NAMES - 2.1), (sign * x + 2.1, NAMES + 2.1), -3.6)))
    return {'Board': board, 'Speaker': [('Machine', housing('Speaker'))], 'Terminal': [('Machine', housing('Terminal'))]}

def letters():
    """{letter: mesh}, one high to the top of a capital, standing on 0. Every row of dots is dimmer below, as on a picture tube; a gap would fall between the dots of the screen."""
    kept = HERE / 'obj' / 'font.pickle'
    if not kept.exists():
        from shapes import taken
        kept.write_bytes(pickle.dumps(taken({FONT + '.fnt', FONT + '_0_lod_a.tex'})))
    files = pickle.loads(kept.read_bytes())
    table, dots = files[FONT + '.fnt'], np.frombuffer(files[FONT + '_0_lod_a.tex'], 'u1', offset=8).reshape(256, 256, 4)[..., 3] > 128
    made = {}
    for letter in map(chr, range(33, 127)):
        box = struct.unpack_from('<14f', table, 0x128 + 56 * ord(letter))
        u, v = round(box[1] * 256), round(box[2] * 256)
        wide, tall, left, _, rises = map(round, box[9:])
        ink = dots[v:v + tall, u:u + wide]
        corners = []
        for row in range(0, tall):
            edges = np.flatnonzero(np.diff(np.r_[0, ink[row], 0]))
            for begins, ends in edges.reshape(-1, 2):
                low = rises - 1 - row - 1
                corners.append([(x, low + z) for x, z in ((left + begins, 0), (left + ends, 0), (left + ends, 1), (left + begins, 1))])
        if not corners: continue
        p = np.array(corners, float).reshape(-1, 2) / CAPITAL * (SLIM, 1)
        k = np.arange(len(corners))[:, None] * 4
        v = np.c_[p[:, 0], np.zeros(len(p)), p[:, 1]]
        made[letter] = b.mesh(v, np.tile((0., -1, 0), (len(v), 1)), np.array(GREEN) * np.tile((.45, .45, 1, 1), len(corners))[:, None], np.r_[k + (0, 1, 2), k + (0, 2, 3)])
    return made

def written(meshes, pictures, older):
    photographs = [HERE / 'obj' / f'robco-{name}.png' for name in ('Board', 'BoardOn', 'Speaker', 'Terminal')]
    if older(pictures / 'Machines.dds', Path(__file__), *photographs): (pictures / 'Machines.dds').write_bytes(b.dds(photograph()))
    if not older(meshes / 'Terminal.nif', Path(__file__), *(HERE / 'shapes' / f'robco-{name}.npz' for name in SHOTS)): return
    for name, some in parts().items():
        (meshes / f'{name}.nif').write_bytes(b.model(f'FCRing{name}', [b.Piece([mesh], bright=True) for _, mesh in some]))
    (meshes / 'Letters').mkdir(exist_ok=True)
    for letter, mesh in letters().items():
        (meshes / 'Letters' / f'{ord(letter)}.nif').write_bytes(b.model(f'FCRingLetter{ord(letter)}', [b.Piece([mesh], bright=True)]))

def header():
    lines = ["// Written by machines.py: RobCo's machines, the parts of each in the order of its file.", '#pragma once', '#include "props_parts.hpp"', '', 'namespace ring {', f'inline constexpr float LetterWide = {CELL / CAPITAL * SLIM:.4f}f;                        // from one letter to the next, when a capital is 1 high', f'inline constexpr int Valves = {SEGMENTS};']
    for name, some in parts().items():
        lines += [f'inline constexpr Part {name}Parts[] = {{'] + [f'    {{"{part}", 0, 0, 0}},' for part, _ in some] + ['};']
    (HERE / 'machines_parts.hpp').write_text('\n'.join(lines + ['}', '']), encoding='utf8')

if __name__ == '__main__':
    header()
    for name, some in parts().items(): print(name, len(some), 'parts', len(some[0][1].t), 'triangles', len(some[0][1].v), 'points')
