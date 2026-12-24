"""Read a finished add-on back: python -m wastes.classic.check fallout-1"""
import sys,struct,zlib
from collections import Counter
from ..crosscountry import records as R
from ..crosscountry.records import records,fields,body,text,ui
from .build import payload,MASTERS,SELF
def check(campaign):
    esp,files=payload(campaign,True);raw=next(p for r,p in files.items() if r.name==esp).read_bytes();seen=set();names={};want=set();count=Counter();forms={};bad=[]
    base={i for t,i,*_ in records(RAW)}
    meshes={str(r).lower().replace('/','\\') for r in files}
    for t,i,fl,p,n,path in records(raw):
        if i in seen:bad.append(('twice',hex(i)))
        seen.add(i);count[t.decode()]+=1
        # Greetings are added to the shared list, as every plugin does.
        if i<SELF and t not in (b'TES4',b'WRLD',b'CELL',b'NAVI') and (t,i)!=(b'DIAL',0xc8):bad.append(('changes another plugin',t,hex(i)))
        for k,v in fields(body(raw,fl,p,n)):
            if k==b'EDID' and i>=SELF:
                name=text(v).lower()
                if name in names:bad.append(('name twice',name))
                names[name]=i
            if k in (b'NAME',b'SCRI',b'SCRO',b'XESP',b'BTXT',b'ATXT') and t!=b'WRLD':want.add(ui(v[:4]))
            if k==b'MODL' and i>=SELF and text(v).lower().startswith('fcworlds') and 'meshes\\'+text(v).lower() not in meshes:bad.append(('no mesh',text(v)))
        if t in (b'REFR',b'ACHR',b'ACRE') and (path[-1][0]==8)!=bool(fl&0x400):bad.append(('persistence',hex(i)))
    lost=[hex(i) for i in want if i>=SELF and i not in seen or (i>>24)==len(MASTERS)-1 and i not in base]
    print(esp,dict(count),'bytes',len(raw));print('dangling',lost[:9],len(lost));print('faults',bad[:9],len(bad))
    # Every name the scripts call must exist here or in The Waste.
    import re
    known=set(names)|{text(v).lower() for t,i,fl,p,n,_ in records(RAW) for k,v in fields(body(RAW,fl,p,n)) if k==b'EDID'}
    key='fcf1' if campaign=='fallout-1' else 'fcf2';miss=set()
    for r,p in files.items():
        if r.suffix=='.txt':miss|={w for w in re.findall(r'\b[A-Za-z]\w+',re.sub(r'"[^"]*"','',p.read_text('cp1252'))) if w[:3]!='fcW' and w.lower().startswith((key,'fcw')) and w.lower() not in known}
    print('names not found',sorted(miss)[:9]);return not(lost or bad or miss)
RAW=(R.DATA/R.ESP).read_bytes()
if __name__=='__main__':sys.exit(0 if check(sys.argv[1]) else 1)
