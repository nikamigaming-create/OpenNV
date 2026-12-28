"""The big mutants of the owned games on our stage: one skeleton, a body, and what it wears."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
class Mutant(Person):
    def __init__(s, *names):
        s.name = names[0]; s.data = {}; s.bones = [(b['name'], b['parent'], matrix(b['local'])) for b in json.load(open(f'{REF}/smskel.json'))['bones']]; s.rest = s.world(None); s.headbind = None; s.shapes = []
        for n in names:
            for q in json.load(open(f'{REF}/{n}.json'))['shapes']:
                if 'gore' in str(q['textures']).lower() or 'cap' in q['name'].lower() or 'meat' in q['name'].lower(): continue
                row = dict(role=q['role'], name=q['name'], v=np.array(q['v'], float).reshape(-1, 3), f=np.array(q['f'], int).reshape(-1, 3), uv=np.array(q['uv'], float).reshape(-1, 2), tex=q['textures'], parent=q['parent'])
                if q['skin']: row['bind'] = [(b['name'], matrix(b['bind']), np.array(b['v'], int), np.array(b['w'], float)) for b in q['skin']['bones']]
                else:
                    m = np.eye(4)
                    for t in q['chain'][:1]: m = matrix(t) @ m
                    row['local'] = m
                s.shapes.append(row)
