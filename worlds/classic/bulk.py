"""Heavier people than the face sliders can make: a head of their own, point for point the game's, with jowls, chins and neck sculpted on.

The sliders tear a face long before it is as heavy as Gizmo's. A sculpted head keeps every point in its place in the list, so lips,
blinks and moods still work on it. Made on the player's machine from the game's own head, like everything else taken from there.
"""
import numpy as np
from . import likeness as L

# Seen from the middle of the neck (y .5), heights in the head's own units (mouth 2.7, plain chin -0.9, collar -4 to -7):
# how far out the flesh reaches to the side, to the front and to the back.
HEAVY={'gizmo':{'side':[(6,6.0),(4,6.35),(2,6.6),(0,6.75),(-1,6.8),(-3,6.7),(-4.8,6.3),(-7.4,5.4)],
                'front':[(3,7.8),(1.4,7.5),(.6,7.2),(-.4,7.6),(-1.6,8.0),(-2.7,7.7),(-3.4,7.05),(-4.4,7.2),(-5.3,6.6),(-6.3,5.2),(-7.4,3.6)],
                'back':[(5,5.6),(2,5.4),(0,5.9),(-2,6.3),(-3,6.4),(-7.4,6.)],'square':3.1}}
MIDDLE=.5


def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)


def curve(rows,z):
    a=np.array(sorted(rows),float)
    return np.interp(z,a[:,0],a[:,1])


class Net:
    """The head as one skin: points that share a place are one, whatever the texture does there."""

    def __init__(self,head):
        _,first,self.one=np.unique(np.round(head.points,3),axis=0,return_index=True,return_inverse=True)
        self.one=self.one.ravel()
        self.first=first
        self.n=len(first)
        f=self.one[head.faces]
        f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,2]!=f[:,0])]
        e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
        s=np.sort(e,1)
        u,c=np.unique(s,axis=0,return_counts=True)
        self.rim=np.zeros(self.n,bool)
        self.rim[u[c==1].ravel()]=True
        self.edges=u
        A=np.zeros((self.n,self.n))
        A[u[:,0],u[:,1]]=1
        A[u[:,1],u[:,0]]=1
        self.A=A/np.maximum(A.sum(1,keepdims=True),1)

    def between(self,fixed,values):
        """Spread values given at some points evenly over the others."""
        free=~fixed
        out=values.astype(float).copy()
        M=np.eye(free.sum())-self.A[np.ix_(free,free)]
        out[free]=np.linalg.solve(M+np.eye(len(M))*1e-9,self.A[np.ix_(free,fixed)]@values[fixed])
        return out


def numbers(who,head):
    """The sliders pushed as far as they hold together, to sculpt on."""
    from .portraits import MARKS
    sex,_,marks=MARKS[who]
    _,people=L.population()
    return L.fit(head,marks,people[sex],.25)[:2]


def sculpt(who,head,shape):
    """Where every point of ``shape`` goes to be as heavy as that person."""
    want=HEAVY[who]
    net=Net(head)
    p=shape[net.first]
    x,y,z=p.T
    angle=np.arctan2(x,y-MIDDLE)
    front=smooth((np.cos(angle)+.1)/1.)
    neck=net.rim&(z<-1.5)
    # The flesh hangs from here: just under the lip in front, the cheekbones at the side, the nape behind.
    from_=np.where(y>MIDDLE,1.35+4.2*smooth((np.abs(x)-1.7)/2.6),2.5)
    still=z>from_
    hang=net.between(still|neck,np.where(neck,1.,0.))
    hang[still]=0
    rim=np.where(neck)[0]
    order=rim[np.argsort(angle[rim])]
    turn_=np.concatenate([angle[order]-2*np.pi,angle[order],angle[order]+2*np.pi])
    low=np.interp(angle,turn_,np.tile(z[order],3))
    wide=np.interp(angle,turn_,np.tile(np.hypot(x,y-MIDDLE)[order],3))
    high=from_+(low-from_)*hang
    k=want['square']
    s,c=np.abs(np.sin(angle)),np.cos(angle)
    far=np.where(c>0,curve(want['front'],high),curve(want['back'],high))
    side=curve(want['side'],high)
    r=((s/side)**k+(np.abs(c)/far)**k)**(-1/k)
    r=r+(wide-r)*smooth((hang-.8)/.2)
    goal=np.c_[np.sin(angle)*r,MIDDLE+np.cos(angle)*r,high]
    on=smooth(hang/.3)
    move=(goal-p)*on[:,None]
    move[neck]=0
    # Let the change run out softly into the cheeks, and stay off the lips and eyes.
    keep=neck|((y>4)&(np.abs(x)<2.4)&(z>1.5))|(z>6.8)
    for _ in range(6):
        move=np.where((keep)[:,None],np.where(hang[:,None]>0,move,0),.5*move+.5*net.A@move)
    return shape+move[net.one]

# The clothes, in the game's own standing pose with the arms held out: how much wider and deeper by height, and how thick the sleeves.


GIRTH={'gizmo':{'wide':[(4,1.),(20,1.12),(50,1.24),(62,1.3),(70,1.42),(78,1.55),(86,1.5),(94,1.36),(102,1.2),(107,1.2),(111,1.42),(115,1.42)],
                'front':[(4,1.),(20,1.1),(50,1.3),(62,1.6),(70,2.0),(78,2.25),(86,2.1),(94,1.7),(102,1.35),(107,1.35),(111,1.5),(115,1.5)],
                'back':[(4,1.),(20,1.1),(50,1.25),(62,1.3),(78,1.2),(94,1.15),(104,1.1),(115,1.25)],'sleeve':1.32}}
HEAD_AT=np.array([-.004,.29,112.843])


def fatten(who,v):
    """Where a point of the clothes goes. It depends on nothing but the point, so pieces that met still meet."""
    g=GIRTH[who]
    x,y,z=v.T
    side=np.sign(x)
    a=np.abs(x)
    wide=curve(g['wide'],z)
    deep=np.where(y>1.5,curve(g['front'],z),curve(g['back'],z))
    body=np.c_[x*wide,1.5+(y-1.5)*deep,z]
    leg=smooth((64-z)/14)
    legs=np.c_[side*(7+(a-7)*wide),1+(y-1)*deep,z]
    trunk=body+(legs-body)*leg[:,None]
    out=np.clip((a-13)/34,0,1)
    ay,az=-3+3*out,103.5-19*out
    fat=1+(g['sleeve']-1)*(1-smooth((a-36)/9))
    shift=(curve(g['wide'],np.array([100.]))[0]-1)*13*(1-smooth((a-14)/26))
    arm=np.c_[side*(a+shift),ay+(y-ay)*fat,az+(z-az)*fat]
    on=smooth((a-12.5)/6)*smooth((z-80)/4)
    return trunk+(arm-trunk)*on[:,None]


def lean(f,v,step=.02):
    """How the change turns and stretches the skin at each point, for its shading."""
    return np.stack([(f(v+np.eye(3)[k]*step)-f(v-np.eye(3)[k]*step))/(2*step) for k in range(3)],2)


def unit(v):
    return v/(np.linalg.norm(v,axis=1,keepdims=True)+1e-9)


def triples(rows):
    return np.array([(q.x,q.y,q.z) for q in rows]).reshape(-1,3)


def put(raw,g,v,normals,tangents=None):
    """New points in the place of the old ones, inside a finished model. Nothing else in the file moves."""
    d=g.data
    n=d.num_vertices
    old=triples(d.vertices).astype('<f4').tobytes()
    at=bytes(raw).find(old)
    assert at>0 and bytes(raw).count(old)==1,g.name
    raw[at:at+12*n]=v.astype('<f4').tobytes()
    at+=12*n+2
    assert raw[at]==1
    at+=1
    raw[at:at+12*n]=normals.astype('<f4').tobytes()
    at+=12*n
    if len(d.tangents):
        for rows in tangents:
            raw[at:at+12*n]=rows.astype('<f4').tobytes()
            at+=12*n
    assert np.allclose(np.frombuffer(raw[at:at+16],'<f4'),[d.center.x,d.center.y,d.center.z,d.radius])
    c=(v.min(0)+v.max(0))/2
    raw[at:at+16]=np.array([*c,np.linalg.norm(v-c,axis=1).max()],'<f4').tobytes()


def shapes(raw):
    import io
    d=L.N.Data()
    d.read(io.BytesIO(bytes(raw)))
    return [g for r in d.roots for g in r.tree() if isinstance(g,L.N.NiTriShape)]


HEAD='meshes/characters/head/headhuman'


def head_files(who,total):
    """The head's own files. ``total`` is every slider the game will add to it by itself, the race's and the person's."""
    head=L.Head()
    move=sculpt(who,head,head.shape(numbers(who,head)[0]))-head.shape(total)
    v=head.points+move
    read=L.mesh().read
    raw=bytearray(read(HEAD+'.nif'))
    g=max(shapes(raw),key=lambda g:g.data.num_vertices)
    net=Net(head)
    f=head.faces
    shown=v+np.tensordot(total,head.moves[:len(total)],1)
    n=np.zeros((net.n,3))
    c=np.cross(shown[f[:,1]]-shown[f[:,0]],shown[f[:,2]]-shown[f[:,0]])
    for k in range(3):
        np.add.at(n,net.one[f[:,k]],c)
    n=unit(n)[net.one]
    t=[]
    if len(g.data.tangents):
        t=[unit(q-n*(q*n).sum(1,keepdims=True)) for q in (triples(g.data.tangents),triples(g.data.bitangents))]
    put(raw,g,v,n,t)
    # The lips and moods are changes, and stay as they are. The blinks are places, and go along with the skin around them.
    tri=bytearray(read(HEAD+'.tri'))
    count,places=(int.from_bytes(tri[a:a+4],'little') for a in (8,44))
    assert tri[:8]==b'FRTRI003' and count==len(v)
    a=np.frombuffer(tri,'<f4',(count+places)*3,64).reshape(-1,3).copy()
    near=np.linalg.norm(a[count:,None]-head.points[None],axis=2).argmin(1)
    a[:count]+=move
    a[count:]+=move[near]
    tri[64:64+a.nbytes]=a.astype('<f4').tobytes()
    return {'.nif':bytes(raw),'.tri':bytes(tri),'.egm':read(HEAD+'.egm'),'.egt':read(HEAD+'.egt')}


def suit_file(who,model):
    raw=bytearray(L.mesh().read(('meshes/'+model).lower().replace('\\','/')))
    go=lambda v:fatten(who,v)
    for g in shapes(raw):
        v=triples(g.data.vertices)
        # the inside of a head, kept where the head is
        if v[:,2].max()<60:
            continue
        J=lean(go,v)
        n=unit(np.einsum('nji,nj->ni',np.linalg.inv(J),triples(g.data.normals)))
        t=[unit(np.einsum('nij,nj->ni',J,triples(q))) for q in (g.data.tangents,g.data.bitangents)] if len(g.data.tangents) else []
        put(raw,g,go(v),n,t)
    return bytes(raw)


def dress(folk,looks,outfit,folder):
    """A race of one with that head, and that suit, as records of the world being built. Gives both form numbers."""
    from ..crosscountry import records as R
    from ..crosscountry.records import sub,rec
    from .target import sources
    who=looks.person.script
    if who in folk.heavy:
        return folk.heavy[who]
    source=next(sources())
    race=next((i,r) for i,r in source.named(b'RACE') if R.text(dict(r)[b'EDID'])==looks.race)
    suit=next((i,r) for i,r in source.named(b'ARMO') if R.text(dict(r).get(b'EDID',b'')).lower()==outfit.lower())
    name=f'{folk.key}_{who}_'
    folder.mkdir(parents=True,exist_ok=True)
    n=len(folk.heavy)*2
    ids=folk.own|0x33f000|n,folk.own|0x33f001|n
    out=b''
    kept={b'FGGS':np.zeros(50),b'FGGA':np.zeros(30)}
    sex=part=None
    zone=swap=False
    for k,v in race[1]:
        if k==b'NAM0':
            zone=True
        elif k==b'NAM1':
            zone=False
        elif k in (b'MNAM',b'FNAM'):
            sex=k
        elif k==b'INDX':
            part=R.ui(v[:4])
        if k in kept and sex==b'MNAM':
            kept[k]=np.frombuffer(v,'<f4').astype(float)
        if k==b'EDID':
            out+=sub('EDID',name+looks.race)
            continue
        if k==b'MODL' and zone and sex==b'MNAM' and part==0:
            assert R.text(v).lower().replace('\\','/')==HEAD[7:]+'.nif',R.text(v)
            out+=sub('MODL',f'FCWorlds\\people\\{who}_head.nif')
            swap=True
            continue
        if swap and k==b'MODT':
            swap=False
            continue
        out+=sub(k.decode(),v)
    folk.own_records['RACE']+=rec('RACE',ids[0],out)
    total=np.concatenate([kept[b'FGGS']+looks.face.even,kept[b'FGGA']+looks.face.uneven])
    for end,data in head_files(who,total).items():
        (folder/f'{who}_head{end}').write_bytes(data)
    out=b''
    swap=False
    for k,v in suit[1]:
        if k==b'EDID':
            v=(name+outfit).encode()+b'\0'
        if k==b'FULL':
            v=(looks.person.name+"'s Suit").encode()+b'\0'
        if swap and k==b'MODT':
            swap=False
            continue
        if k==b'MODL':
            (folder/f'{who}_suit.nif').write_bytes(suit_file(who,R.text(v)))
            v=f'FCWorlds\\people\\{who}_suit.nif'.encode()+b'\0'
            swap=True
        out+=sub(k.decode(),v)
    folk.own_records['ARMO']+=rec('ARMO',ids[1],out)
    folk.heavy[who]=ids
    return ids
