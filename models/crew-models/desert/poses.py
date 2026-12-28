import sys; sys.path.insert(0, 'D:/code/OpenNV/local/people-models'); import stage, os
stage.REF = 'D:/code/OpenNV/local/crew-models/desert/ref'
stage.clear(); stage.studio((2000, 620)); p = stage.Person('man'); import glob
names = sorted(os.path.basename(f)[:-5] for f in glob.glob(stage.REF + '/p_*.json')); print('ORDER', names)
for i, n in enumerate(names): p.show(n, offset=(i * 1.2, 0, 0))
stage.shoot('D:/code/OpenNV/local/crew-models/desert/look/poses.jpg', ((len(names) - 1) * .6, 0, .75), ((len(names) - 1) * .6 + 9, 8, 2.2), lens=42)
