"""How the hero's body measures: joints, the slice a strap would lie on, the belt."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/people-models'); import stage, numpy as np
stage.REF = 'D:/code/OpenNV/local/crew-models/desert/ref'
p = stage.Person('man', bare=False); w = p.world('p_mtidle')
for b in ('Bip01 Pelvis', 'Bip01 Spine', 'Bip01 Spine1', 'Bip01 Spine2', 'Bip01 L Clavicle', 'Bip01 L UpperArm', 'Bip01 R UpperArm', 'Bip01 R Thigh', 'Bip01 Neck'): print(b, (w[b][:3, 3] * stage.UNIT).round(3))
row = next(s for s in p.shapes if s['name'] == 'UpperBody'); v = p.points(row, w); arm = np.zeros(len(v))
for name, bind, idx, k in row['bind']:
    if any(q in name for q in ('Arm', 'Fore', 'Hand')): arm[idx] += k
print('BODY', v.min(0).round(3), v.max(0).round(3)); np.savez('body.npz', v=v, f=row['f'], arm=arm)
for z in (.95, 1.0, 1.05, 1.1, 1.2, 1.3, 1.4, 1.5):
    q = v[(np.abs(v[:, 2] - z) < .012) & (arm < .4)]
    if len(q): print(z, 'x', q[:, 0].min().round(3), q[:, 0].max().round(3), 'y', q[:, 1].min().round(3), q[:, 1].max().round(3))
