import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mark1 import *
class A(dict):
    pass
class Fake:
    size=2048; colour=np.zeros((4,4,3))
    def uv(s,c,u,v): return u,v
class Ch:
    def __init__(s,high,wide): s.high,s.wide=high,wide; s.shape=(int(high/.001),int(wide/.001)); s.slow=np.zeros(s.shape)
class K(dict):
    def __missing__(s,n):
        q=next((p for p in BODY+SOFT+[HELM] if p.name==n),None); return Ch(q.high,q.wide) if q else Ch(.9,.4) if n=='outer' else Ch(.72,.17) if n=='inner' else Ch(.27,.05)
import mark1
mark1.kept=lambda *a: (Fake(),K()); mark1.lens_charts=lambda: (Fake(),K())
for ps in (mark1.suit()[0], mark1.helmet()[0]):
    for p in ps: p.done(); print(p.name, len(p.v), sum(len(f)-2 for f in p.f), p.v.min(0).round(2), p.v.max(0).round(2), np.isnan(p.v).sum(), len(p.bones))
