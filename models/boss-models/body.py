"""The owned mutant, read from the private measurements: only to cut cloth to it. Nothing of it is saved in what we make.
ref/ is written by local/people-models/dump (built with D:/code/gd/dotnet against a current OpenNV.dll), M = meshes/creatures/smspinebreaker:
"model|smskel|M/skeleton.nif" "model|bare|M/smspinebreakerbare.nif" "model|base|M/nv_sm_v1_1_base.nif" "pose|idle|M/mtidle.kf|0.3" "pose|walk|M/locomotion/mtforward.kf|0.25"
"pose|walk2|M/locomotion/mtforward.kf|0.75" "pose|attack|M/2hmattackleft_a.kf|0.45" "pose|hit|M/idleanims/specialidle_hittorso.kf|0.4"
"""
import json, os, numpy as np
REF = os.path.dirname(os.path.abspath(__file__)) + '/ref/'; UNIT = .0142875
def mat(t): m = np.eye(4); m[:3, :3] = np.array(t['r'], float).reshape(3, 3) * t['s']; m[:3, 3] = t['t']; return m
def quat(q): w, x, y, z = np.array(q, float) / np.linalg.norm(q); return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
BONES = [(b['name'], b['parent'], mat(b['local'])) for b in json.load(open(REF + 'smskel.json'))['bones']]
def world(pose=None):
    over = {r['bone']: r for r in json.load(open(REF + pose + '.json'))} if pose else {}; out = {}
    for n, p, m in BONES:
        m = m.copy(); r = over.get(n)
        if pose and n == 'Bip01': m = np.eye(4)
        if r and n != 'Bip01':
            if r['q']: m[:3, :3] = quat(r['q'])
            if r['t']: m[:3, 3] = r['t']
        out[n] = (out[p] if p in out else np.eye(4)) @ m
    return out
REST = world()
def shapes(*files):
    for f in files:
        for q in json.load(open(REF + f + '.json'))['shapes']:
            if 'gore' in str(q['textures']): continue
            yield dict(name=q['name'], v=np.array(q['v'], float).reshape(-1, 3), f=np.array(q['f'], int).reshape(-1, 3), bind=[(b['name'], mat(b['bind']), np.array(b['v'], int), np.array(b['w'], float)) for b in q['skin']['bones']])
def skinned(s, W):
    h = np.c_[s['v'], np.ones(len(s['v']))]; o = np.zeros((len(h), 3)); t = np.zeros(len(h))
    for n, b, i, w in s['bind']:
        if n in W: o[i] += (h[i] @ (W[n] @ b).T)[:, :3] * w[:, None]; t[i] += w
    return o / np.maximum(t, 1e-6)[:, None] * UNIT
def main_bone(s):
    B = [b[0] for b in s['bind']]; M = np.zeros((len(s['v']), len(B)))
    for k, (_, _, i, w) in enumerate(s['bind']): M[i, k] = w
    return np.array(B)[M.argmax(1)]
