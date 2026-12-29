"""The eight job journals and conversations. The rest of the road is opt-in."""
from .identity import *
from .stories import JOBS,REGIONS
from .residents import RESIDENTS
from .records import rec,sub,group,P,ui,u,glob

SKILLS={'Barter':32,'Repair':39,'Science':40,'Speech':43}
PEOPLE=(0x104f02,0x104f05,0x104f07,0x104f09,0xb8965,0xb8977,0xb8979)

def person(data,i,name,ed,voice,items,essential=False,dye=None,pack=0x18e6a,service=0):
    # Build from a local generic settler appearance. No old faction rank,
    # leveled template, script, inventory or AI package follows the face.
    keep={b'OBND',b'MODL',b'ACBS',b'VTCK',b'RNAM',b'EAMT',b'AIDT',b'CNAM',b'DATA',b'DNAM',
          b'PNAM',b'HNAM',b'LNAM',b'ENAM',b'HCLR',b'FGGS',b'FGGA',b'FGTS',b'NAM5',b'NAM6',b'NAM7'}
    payload=sub('EDID',ed)
    for k,v in data:
        if k not in keep:continue
        if k==b'ACBS':
            female=ui(v[:4])&1
            assert voice==0x2d+female
            v=u(female|0x10|(2 if essential else 0))+v[4:8]+P('<H',8)+v[10:22]+bytes(2)
        if k==b'VTCK':v=u(voice)
        if k==b'AIDT':
            for item,count in items:
                if item:payload+=sub('CNTO',P('<Ii',item,count))
            v=bytes([0,3,50,50,0,0,0,0])+u(service)+v[12:14]+bytes(6)
        if k==b'CNAM':payload+=sub('PKID',pack)
        if k==b'HCLR' and dye:v=bytes([*dye,0])
        payload+=sub(k.decode(),v)
        if k==b'OBND':payload+=sub('FULL',name)
    return rec('NPC_',i,payload)

def journals(r,j):
    # Keep the topic quest running after the independent log entry settles.
    data=sub('EDID',quest(r))+sub('FULL',j.name+' - Radio')+sub('DATA',P('<BB2xf',0x11,82,0))
    running=rec('QUST',job(r),data)
    journal=sub('EDID',r.key+'Job')+sub('FULL',j.name)+sub('DATA',P('<BB2xf',1,65,0))
    for index in (10,20,30,100):
        journal+=sub('INDX',P('<H',index))
    for n,detail,target in [
        (10,f'Find the {j.thing} at {r.end} or try {j.skill} {j.check} with {j.lead}.',device(r)),
        (20,f'Decide what to do with {j.lead} at {r.town}.',lead(r)),
    ]:
        journal+=sub('QOBJ',n)+sub('NNAM',detail)+sub('QSTA',P('<IB3x',target,0))
    inside=RESIDENTS[r.number-1]
    notes=sub('EDID',r.key+'HouseJob')+sub('FULL',inside.name)+sub('DATA',P('<BB2xf',1,62,0))
    for ix in (10,20,30,100):notes+=sub('INDX',P('<H',ix))
    for n,title,target in ((10,inside.objective,button(r,0)),
                           (20,f'Return to {inside.lead}. Decide who benefits.',resident(r))):
        notes+=sub('QOBJ',n)+sub('NNAM',title)
        if n==10:
            # Every target block is followed by its own visibility condition.
            # A clue from a different shift must not reveal the wrong bag.
            for slot in range(3):
                notes+=sub('QSTA',P('<IB3x',button(r,slot),0))+condition(74,waypoint(r),slot)
        else:notes+=sub('QSTA',P('<IB3x',target,0))
    return running+rec('QUST',r.world+7,journal)+rec('QUST',page(r),notes)

def assign(name,variable,v,event=False):
    if v not in range(100):raise ValueError(v)
    value=f' {v}'.encode()
    code=P('<HHcHH',0x15,5+len(value),b'G',1,len(value))+value
    source=f'set {name} to {v}'
    if event:
        code=u(0x1d)+P('<HHHIH',0x10,8,2,len(code)+4,0)+code+u(0x11)
        source=f'scn {event}\r\nbegin OnActivate\r\n    {source}\r\nend\r\n'
    return (sub('SCHR',P('<4IHH',0,1,len(code),0,0,1))+sub('SCDA',code)+
            sub('SCTX',source.encode())+sub('SCRO',variable))

def result(r,value=None):
    return sub('SCHR',P('<4IHH',0,0,0,0,0,1)) if value is None else assign(subject(r),state(r),value)

def condition(fn,arg,value=1.,comparator=0,run=0):
    return sub('CTDA',P('<IfIIIII',comparator,value,fn,arg,0,run,0))

def conversations(files):
    # Preserve every winning vanilla/TTW greeting association. Remap every
    # form field including the nested INFO order list, not only the IDs we add.
    winner=None
    for src in files:
        for i,f in src.named(b'DIAL'):
            if i==GREETING:winner=src,f
    src,fields=winner
    data=b''
    for k,v in fields:
        if k in (b'QSTI',b'INFC'):v=u(src.form(v))
        data+=sub(k.decode(),v)
        if k==b'EDID':
            data+=b''.join(sub('QSTI',job(r)) for r in REGIONS)
    greeting=rec('DIAL',GREETING,data)
    hi=rest=b''
    for r,j in zip(REGIONS,JOBS):
        for i,(prompt,response) in enumerate(j.lines(r)):
            payload=sub('DATA',bytes(4))+sub('QSTI',job(r))
            expression=(0,4,0,0,3,3,1,3,1)[i]
            payload+=sub('TRDT',P('<IIIB3xIB3x',expression,42,0,1,0,1))
            payload+=sub('NAM1',response)+sub('NAM2','')+sub('NAM3','')
            payload+=condition(72,actor(r))
            if i<2:
                payload+=condition(74,g('Night'),i)
            else:
                payload+=condition(74,state(r),{2:0,3:1,4:1,5:2,6:2,7:4,8:6}[i])
                if i==4:payload+=condition(14,SKILLS[j.skill],j.check,0x60,1)
            payload+=result(r,{2:1,4:2,5:3,6:5}.get(i))+sub('NEXT',b'')+result(r)+sub('ANAM',actor(r))
            line=rec('INFO',info(r,i),payload,0x2000)
            if i<2:hi+=line
            else:
                body=sub('EDID',topic(r,i))+sub('QSTI',job(r))+sub('FULL',prompt)
                body+=sub('PNAM',P('<f',182-i))+sub('DATA',bytes([0,2]))
                rest+=rec('DIAL',dial(r,i),body)+group(dial(r,i),7,line)
    for r,w in zip(REGIONS,RESIDENTS,strict=True):
        for i,(prompt,response) in enumerate(w.lines(),10):
            body=sub('DATA',bytes(4))+sub('QSTI',job(r))
            expression=(0,4,0,0,3,4,3,1)[i-10]
            body+=sub('TRDT',P('<IIIB3xIB3x',expression,53,0,1,0,1))
            body+=sub('NAM1',response)+sub('NAM2','')+sub('NAM3','')
            body+=condition(72,neighbor(r))
            if i<12:body+=condition(74,g('Night'),i-10)
            else:body+=condition(74,episode(r),{12:0,13:1,14:2,15:2,16:4,17:6}[i])
            action={12:1,14:3,15:5}.get(i)
            body+=assign(r.key+'HouseState',episode(r),action) if action else result(r)
            body+=sub('NEXT',b'')+result(r)+sub('ANAM',neighbor(r))
            line=rec('INFO',info(r,i),body,0x2000)
            if i<12:hi+=line
            else:
                d=sub('EDID',topic(r,i))+sub('QSTI',job(r))+sub('FULL',prompt)
                d+=sub('PNAM',P('<f',194-i))+sub('DATA',bytes([0,2]))
                rest+=rec('DIAL',dial(r,i),d)+group(dial(r,i),7,line)
    from .witnesses import conversations as street
    hello,choices=street()
    return greeting+group(GREETING,7,hi+hello)+rest+choices

def cast(files):
    people={i:f for i,f in files[0].named(b'NPC_') if i in PEOPLE}
    actors=b''
    for r,j in zip(REGIONS,JOBS):
        inventory=[(j.suit,1),(j.hat,1),(0x434f,1),(0x4241,36)]
        actors+=person(people[j.face],actor(r),j.lead,npc(r),0x2d+int(j.female),inventory,
                       True,((54,33,21),(96,91,91),(155,92,56),(83,59,37),
                             (146,136,105),(83,76,72),(30,26,26),(45,39,31))[r.number-1],pack=0xcceb6)
        w=RESIDENTS[r.number-1]
        # Keep each host within a step of the work station. Patrons still
        # walk the streets. No idle here can drag a quest target outside.
        actors+=person(people[w.face],neighbor(r),w.lead,r.key+'Inside',0x2d+int(w.female),
                       [(w.suit,1),(w.hat,1),(0xf,3+r.number)],True,
                       ((172,163,132),(60,27,24),(61,38,16),(28,20,18),
                        (168,168,157),(24,17,14),(103,65,32),(131,75,34))[r.number-1],pack=0x26ad5)
    return actors,people
