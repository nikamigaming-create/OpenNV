exec(open('D:/code/OpenNV/local/crew-models/desert/act.py').read())
import json
A = {
 'works': {'Bip01 Spine': (-8, 0, 0), 'Bip01 Spine1': (-9, 0, 0), 'Bip01 Spine2': (-9, 0, 0), 'Bip01 Neck': (-6, 0, 0), 'Bip01 Head': (2, 0, 0), 'Bip01 L UpperArm': (36, 0, 0), 'Bip01 R UpperArm': (36, 0, 0), 'Bip01 L Forearm': (36, 0, 0), 'Bip01 R Forearm': (36, 0, 0)},
 'worries': {'Bip01 Spine': (-12, 0, 0), 'Bip01 Spine1': (-13, 0, 0), 'Bip01 Spine2': (-12, 0, -3), 'Bip01 Neck': (-10, 0, 0), 'Bip01 Head': (-8, 0, -6), 'Bip01 R UpperArm': (52, 0, -14), 'Bip01 R Forearm': (92, 0, -10), 'Bip01 L UpperArm': (44, 0, 0), 'Bip01 L Forearm': (40, 0, 0)},
 'lies': {'Bip01 Spine': (20, 0, 4), 'Bip01 Spine1': (14, 0, 4), 'Bip01 Spine2': (12, 0, 3), 'Bip01 Neck': (26, 0, 6), 'Bip01 Head': (28, 8, 6), 'Bip01 L UpperArm': (-40, 0, 0), 'Bip01 L Forearm': (-20, 0, 0), 'Bip01 L Thigh': (4, 0, 0), 'Bip01 L Calf': (26, 0, 0), 'Bip01 R Calf': (32, 0, 0), 'Bip01 R UpperArm': (-78, 0, -12), 'Bip01 R Forearm': (-42, 0, 0)}}
stage.clear(); stage.studio((1800, 700)); p = Actor('man', bare=False)
for i, (n, a) in enumerate(A.items()):
    p.bearing = a; _, w = p.show('p_dynamicidle_chairsit', offset=(0, i * 2.3, 0)); prop('film_watch_desk', (0, i * 2.3, 0), 0, ('chair',)); prop('film_watch_desk', (.10, i * 2.3 + .40, 0), 0, ('desk', 'screen_low', 'screen_high'))
    print(n, {b[6:]: (w[b][:3, 3] * stage.UNIT).round(2).tolist() for b in ('Bip01 L Hand', 'Bip01 R Hand', 'Bip01 Head', 'Bip01 L Foot')})
stage.shoot(LOOK + 'work.jpg', (0, 2.45, .85), (9, 1.9, 1.5), 48)
