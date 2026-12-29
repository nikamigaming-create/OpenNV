"""The tight spots of the scene in numbers: python measure.py"""
import numpy as np
import house as h
from keys import matrix

def bones(name, t):
    where, whole = h.PEOPLE[name](t)
    return {b: (where.m @ m, where.room(at)) for b, (m, at) in h.body.world(whole).items() if b}

def beside(p, a, b):
    s = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - (b - a) * s)

if __name__ == '__main__':
    for t in (3.0, 3.6, 4.0, 4.4, 4.75, 5.2, 5.6):
        m, at = bones('Odile', t)[b'Bip01 Head']
        middle = at + m[:, 0] * 5 + m[:, 1] * 2
        print(f'{t:.2f} head {at.round(1)} mouth {(at + m[:, 0] * -1 + m[:, 1] * 8).round(1)} bullet line passes its middle at {beside(middle, h.MUZZLE, h.MUZZLE + (h.PASSES - h.MUZZLE) * 1.6):.1f}, the bullet itself {np.linalg.norm(h.bullet(t) - middle):.1f}')
    worst = {}
    for t in np.arange(0, h.SECONDS, 1 / 30):
        o = bones('Odile', t)
        right, left = o[b'Bip01 R Hand'], o[b'Bip01 L Hand']
        if h.Takes <= t <= h.Lowered:
            place, turn = h.cup(t); middle = place + matrix(turn) @ (0, 0, h.CUP_TALL / 2)
            worst['cup from palm'] = max(worst.get('cup from palm', 0), np.linalg.norm(right[1] + right[0] @ h.IN_HAND - middle))
        middle, way = h.cue(t)
        if h.Caught <= t < h.Aims - .45: worst['cue from left palm'] = max(worst.get('cue from left palm', 0), np.linalg.norm(left[1] + left[0] @ (7, 2.4, 0) - middle))
        if h.Aims <= t < h.Strikes + .4: worst['cue from right palm'] = max(worst.get('cue from right palm', 0), np.linalg.norm(right[1] + right[0] @ (7, 2.4, 0) - middle + way * h.GRIP))
        if h.Aims <= t < h.Strikes + .4: worst['cue over the bridge'] = max(worst.get('cue over the bridge', 0), beside(left[1] + left[0][:, 0] * 8, middle - way * 51, middle + way * 52))
        s = bones('Second', t); belly = s[b'Bip01 Spine1'][1]
        near = np.linalg.norm((middle - way * 51 - belly)[:2])
        worst['butt nearest to his spine'] = min(worst.get('butt nearest to his spine', (999, 0)), (round(near, 1), round(t, 2)))
        lowest = min((v[1][2], b.decode()) for name in h.PEOPLE for b, v in bones(name, t).items() if name != 'First' and b'Bip01' in b and b not in (b'Bip01',))
        worst['lowest bone'] = min(worst.get('lowest bone', (99, '', 0)), (round(lowest[0], 1), lowest[1], round(t, 2)))
    for what, how in worst.items(): print(what, how if isinstance(how, tuple) else round(how, 2))
