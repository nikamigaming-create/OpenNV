import numpy as np, math
WALK = {'Bip01 Spine': (-4, 0, 0), 'Bip01 Spine1': (-6, 0, 0), 'Bip01 Spine2': (-8, 0, 0), 'Bip01 Neck': (-9, 0, 0), 'Bip01 Head': (-7, 0, 0), 'Bip01 L Clavicle': (0, 0, 8), 'Bip01 R Clavicle': (0, 0, -8), 'Bip01 L UpperArm': (4, 0, -3), 'Bip01 R UpperArm': (4, 0, 3)}
def step(b, f):
    a = 2 * math.pi * f
    return np.zeros(3)
