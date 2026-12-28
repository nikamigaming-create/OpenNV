"""The short, broad body, with the same sums as the game's, beside a man of the usual size."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
from tailor import ROOT, sheet
def size(b, name):
    has = lambda *k: any(q in name for q in k)
    if has('Head'): return np.ones(3) * b['Head']
    if has('Hand', 'Finger', 'Thumb'): return np.ones(3) * b['Hands']
    if has('Foot', 'Toe'): return np.ones(3) * b['Feet']
    if has('Thigh', 'Calf'): return np.array([b['Legs'], b['Girth'], b['Girth']])
    if has('UpperArm', 'UpArm', 'Fore'): return np.array([b['Arms'], b['Girth'], b['Girth']])
    if has('Spine', 'Pelvis'): return np.array([1, b['Girth'], b['Girth']])
    return np.ones(3)
class Short(Person):
    build, shoulders, waist = None, 1.08, 1.15
    def world(s, pose, turns=None):
        poses = super().world(pose, turns)
        if s.build is None or not hasattr(s, 'sizes'): return poses
        out = {}
        for name, parent, _ in s.bones:
            m = poses[name]
            if parent in poses: rel = np.linalg.inv(poses[parent]) @ m; at = out[parent][0] + poses[parent][:3, :3] @ (s.sizes[parent] * rel[:3, 3])
            else: at = m[:3, 3].copy()
            if name in ('Bip01 L Clavicle', 'Bip01 R Clavicle'): at = at + [m[0, 3] * (s.shoulders - 1), 0, 0]
            out[name] = (at, m[:3, :3] @ np.diag(s.sizes[name]))
        out['Bip01 Spine'] = (out['Bip01 Spine'][0], np.diag([s.waist, 1, 1]) @ out['Bip01 Spine'][1])
        foot = min(('Bip01 L Foot', 'Bip01 R Foot'), key=lambda f: poses[f][2, 3]); stand = s.rest['Bip01 Pelvis'][2, 3] - s.rest['Bip01 L Foot'][2, 3]; up = (poses['Bip01 Pelvis'][2, 3] - poses[foot][2, 3]) / stand; k = np.clip((up - .6) / .25, 0, 1); k = k * k * (3 - 2 * k); drop = (out[foot][0][2] - poses[foot][2, 3]) * k; res = {}
        for n, (at, b) in out.items(): m = np.eye(4); m[:3, :3] = b * SCALE; m[:3, 3] = (at - [0, 0, drop]) * SCALE; res[n] = m
        return res
import json
b = json.loads(next(l for l in open(ROOT + '/runtime/config/classic-humanoids-v1.json') if '"nmgrch"' in l).strip().rstrip(',')); SCALE = b['Scale']
if __name__ == '__main__':
    clear(); studio(); tall = Person('gretch', bare=False); small = Short('gretch', bare=False); small.sizes = {n: size(b['Build'], n) for n, *_ in small.bones}; small.build = b['Build']; small.shoulders, small.waist = b['ShoulderWidth'], b['WaistWidth']; old = Short('gretch', bare=False); x = 0
    tall.show('stand', (1.1, 0, 0))
    for i, p in enumerate(('stand', 'walk1', 'walk2', 'sit', 'arms')): small.show(p, (-i * 1.1, 0, 0))
    o = HERE + '/out/s_'; shoot(o + 'row.jpg', (-1.65, 0, .9), (-1.4, 9, 1.4), 45, (2000, 800))
    for n, e in (('front', (0, 3.4, 1.1)), ('three', (2.2, 2.6, 1.2)), ('side', (-3.2, .8, 1.2)), ('back', (.3, -3.4, 1.2))): shoot(o + n + '.jpg', (0, 0, .75), e, 60, (900, 900))

    sheet(o, ['front', 'three', 'side', 'back'])
