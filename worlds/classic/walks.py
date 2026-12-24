"""Checks every walking path: python -m wastes.classic.walks fallout-1"""
import sys,collections
import numpy as np
from ..crosscountry.records import records,fields,body,U,ui

def check(plugin):
    raw=plugin.read_bytes();mesh={};links={};info={}
    for t,i,fl,p,s,path in records(raw):
        if t==b'NAVM':
            d=dict(fields(body(raw,fl,p,s)));tr=np.frombuffer(d[b'NVTR'],np.dtype([('v','<i2',3),('e','<i2',3),('f','<u4')]));ex=np.frombuffer(d.get(b'NVEX',b''),np.dtype([('u','<u4'),('m','<u4'),('t','<u2')]))
            mesh[i]=np.frombuffer(d[b'NVVX'],'<f4').reshape(-1,3),tr,ex,U('<6I',d[b'DATA'])
        if t==b'NAVI':
            for k,v in fields(body(raw,fl,p,s)):
                if k==b'NVCI':
                    n=np.frombuffer(v[:len(v)//4*4],'<u4');links[int(n[0])]=set(map(int,n[2:2+n[1]]))
    bad=collections.Counter();ex_=[]
    def say(k,*a):
        bad[k]+=1
        if bad[k]<3:ex_.append((k,*a))
    for i,(v,tr,ex,data) in mesh.items():
        if data[1:4]!=(len(v),len(tr),len(ex)):say('counts',hex(i))
        a,b,c=(v[tr['v'][:,k]] for k in range(3));area=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
        bad['flat or flipped']+=int((area<1).sum())
        used=collections.Counter()
        for n,t in enumerate(tr):
            for e in range(3):
                x=int(t['e'][e]);edge=(tuple(v[t['v'][e]][:2]),tuple(v[t['v'][(e+1)%3]][:2]));used[edge]+=1
                if t['f']>>e&1:
                    if not 0<=x<len(ex):say('outside link number',hex(i),n);continue
                    m,o=int(ex[x]['m']),int(ex[x]['t'])
                    if m not in mesh or o>=len(mesh[m][1]):say('outside link target',hex(i),n);continue
                    ov,ot,oe,_=mesh[m]
                    if not any(ot[o]['f']>>k&1 and int(oe[ot[o]['e'][k]]['m'])==i and int(oe[ot[o]['e'][k]]['t'])==n for k in range(3) if 0<=ot[o]['e'][k]<len(oe)):say('outside link one way',hex(i),n,hex(m),o)
                    if m not in links.get(i,()):say('index misses',hex(i),hex(m))
                elif x>=0:
                    if x>=len(tr) or n not in [int(q) for k,q in enumerate(tr[x]['e']) if not tr[x]['f']>>k&1]:say('inside link one way',hex(i),n,x)
        bad['edge used twice']+=sum(c>1 for c in used.values())
    if set(links)!=set(mesh):say('index differs from meshes')
    print(plugin.name,len(mesh),'meshes',sum(len(m[1]) for m in mesh.values()),'triangles',{k:n for k,n in bad.items() if n} or 'all links good',ex_);return not any(bad.values())

if __name__=='__main__':
    from pathlib import Path
    OUT=Path(__file__).resolve().parents[2]/'build/worlds'
    names={'fallout-1':'FCFallout1.esp','fallout-2':'FCFallout2.esp'}
    sys.exit(not all([check(OUT/c/'Data'/names[c]) for c in sys.argv[1:]]))
