"""Inspect local world parent winners, masks and potential shoulders. No writes."""
from .records import *

def world_parents(files,detail=False):
    worlds={}
    cells={}
    for src in files:
        for t,i,fl,path,m,p,n in src.scan((b'WRLD',)):
            if t==b'WRLD' and i in (NV,CAPITAL):
                f=list(fields(body(m,fl,p,n)))
                worlds[i]=(src,f,fl)
                if detail:
                    print(src.name,hex(i),[(k.decode(),v.hex() if len(v)==4 else len(v)) for k,v in f])
            if t==b'CELL' and len(path)==2 and path[1][0]==1:
                w=src.form(path[1][1])
                if w in (NV,CAPITAL):
                    f=list(fields(body(m,fl,p,n)))
                    if not fl&0x400:continue
                    cells[w]=(src,i,f,fl)
                    if detail:print('cell',hex(w),src.name,hex(i),[k.decode() for k,v in f])
    return worlds,cells

def parent(w,db,refs):
    worlds,cells=db
    def raw(t,i,f,source,fl):
        def transform(k,v):
            if k in (b'CNAM',b'NAM2',b'NAM3',b'INAM',b'XCAS',b'LTMP',b'WNAM',b'XEZN',b'XCCM',b'XCWT',b'XCIM',b'XCMO',b'ZNAM'):
                if len(v)!=4:raise ValueError(k)
                return u(source.form(v))
            return v
        data=b''.join(sub(k.decode(),transform(k,v)) for k,v in f if k!=b'OFST')
        return rec(t,i,data,fl&~0x40000)
    src,f,fl=worlds[w]
    wrld=raw('WRLD',w,f,src,fl)
    src,i,f,fl=cells[w]
    return wrld+group(w,1,raw('CELL',i,f,src,fl)+children(i,8,refs))

if __name__=='__main__':world_parents(tuple(sources()),True)
