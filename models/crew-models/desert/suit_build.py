"""Puts the worn suit on people, or writes it out. Words after --: which pictures, 'cloth' for the suit alone, 'save'."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_cloth import *
from stage import *
words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
READ = lambda n: open(f'{HERE}/{n}.py').read()
clear(); cloth, k = kept(f'worn_cloth{K}', cloth_charts, READ('suit_cut'), READ('suit_cloth').split('# ---- cut and sewn')[0])
materials = {'cloth': surface('vault_worn_cloth', cloth)}; pieces = {w: [suit(w, cloth, k)] for w in (Man, Woman)}
if 'cloth' not in words:
    from suit_gear import *
    gear, g = kept(f'worn_gear{K}', gear_charts, READ('suit_cut'), READ('suit_gear').split('# ---- cut and set')[0]); materials['gear'] = surface('vault_worn_gear', gear)
    for w in (Man, Woman): pieces[w] += things(w, gear, g)
print({p.name: sum(len(f) - 2 for f in p.f) for w in (Man, Woman) for p in pieces[w]}, 'cloth used', cloth.used.mean().round(2))
if 'save' in words:
    P = 'D:/code/OpenNV'; save([p for w in (Man, Woman) for p in pieces[w]], materials, f'{P}/runtime/assets/classic/people/vault_worn.glb', f'{P}/local/crew-models/desert/work/vault_worn.blend'); sys.exit()
studio(samples=24); VIEW = {'man_idle': (Man, 'p_mtidle', 0), 'man_walk': (Man, 'p_walk0', 1.4), 'man_step': (Man, 'p_walk5', 2.8), 'woman_idle': (Woman, 'p_mtidle', 5.6), 'woman_walk': (Woman, 'p_walk0', 7.0)}
for who, pose, x in VIEW.values():
    q = Person(who.name); _, w = q.show(pose, (x, 0, 0))
    for p in pieces[who]: wear(p, q, w, materials, (x, 0, 0))
SHOT = {'near': ((0, 0, 1.33), (.05, -.95, 1.42), 36, (1600, 1100)), 'back': ((0, 0, .95), (.5, -3.4, 1.3), 58, (800, 1300)), 'left': ((0, 0, .95), (-2.4, -2.4, 1.3), 58, (800, 1300)), 'right': ((0, 0, .95), (2.6, -2.2, 1.2), 58, (800, 1300)), 'front': ((0, 0, .95), (.6, 3.4, 1.3), 58, (800, 1300)), 'walk': ((2.1, 0, .95), (2.2, -4.4, 1.3), 50, (1300, 1100)), 'her': ((6.3, 0, .95), (6.3, -4.4, 1.3), 50, (1300, 1100)), 'hernear': ((5.6, 0, 1.30), (5.65, -.95, 1.40), 36, (1600, 1100))}
for n, v in SHOT.items():
    if n in words or not set(words) & set(SHOT): shoot(f'{HERE}/out/s_{n}.jpg', *v)
