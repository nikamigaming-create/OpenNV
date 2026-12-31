import sys, glob, os; sys.path.insert(0, 'D:/code/OpenNV/local/people-models'); import stage, numpy as np
stage.REF = 'D:/code/OpenNV/local/crew-models/desert/ref'
p = stage.Person('man', bare=False)
for f in sorted(glob.glob(stage.REF + '/p_*.json')):
    n = os.path.basename(f)[:-5]
    if 'chairsit' not in n: continue
    w = p.world(n); print(n, {b[6:]: (w[b][:3, 3] * stage.UNIT).round(2).tolist() for b in ('Bip01 Pelvis', 'Bip01 Head', 'Bip01 L Hand', 'Bip01 R Hand', 'Bip01 L Foot', 'Bip01 R Foot', 'Bip01 R Calf')})
