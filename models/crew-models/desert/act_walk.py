exec(open('D:/code/OpenNV/local/crew-models/desert/act.py').read()); from acts import WALK, step
stage.clear(); stage.studio((1800, 700)); p = Actor('man', bare=False); HIDE = ('PipBoyOn',)
for i, k in enumerate(('0', '125', '25', '375', '5', '625', '75', '875')):
    p.bearing = {}; 
    if i < 4: p.show('p_walk%s' % k, offset=(i * .95, 0, 0), hide=HIDE)
    p.bearing = {b: np.array(v, float) + step(b, int(k) / 10 ** len(k)) for b, v in WALK.items()}; p.show('p_walk%s' % k, offset=(i * .95 , -3.2, 0), hide=HIDE)
stage.shoot(LOOK + 'walk_side.jpg', (3.3, -3.2, .95), (3.3 + 6, -9.6, 1.5), 50); 
stage.shoot(LOOK + 'walk_back.jpg', (3.3, -3.2, .95), (3.3, -13, 1.4), 45)
