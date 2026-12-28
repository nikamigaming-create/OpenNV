import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
for n in ('man','woman'):
    m=Person(n); r=[r for r in m.shapes if r['role'].startswith('armor')]; print([ (q['name'],len(q['v'])) for q in r]); r=r[0]; p=m.points(r,m.rest); W={}
    for b,_,i,w in r['bind']:
        for a,c in zip(i,w): W.setdefault(a,{})[b]=round(float(c),2)
    for at in ((0,.13,1.4),(.1,.13,1.42),(.12,-.02,1.56),(.16,-.03,1.54),(.2,-.04,1.54),(.24,-.04,1.52),(.17,.08,1.42),(.18,-.1,1.42),(.15,.03,1.2),(.15,.03,1.05),(.1,.12,.95),(.17,.02,.93),(.1,-.09,.9),(.3,-.05,1.42),(0,-.1,1.3),(.1,.08,.53),(.1,.0,.45)):
        d=np.linalg.norm(p-np.array(at),axis=1); k=d.argmin(); print(at, W[k])
