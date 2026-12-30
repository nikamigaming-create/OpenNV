"""The skin of every face, made on the player's PC: python -m worlds.classic.skin fallout-1

The later games never colour a face while they run. They look for a small picture beside each plugin that says how one
person's skin differs from the plain head, and without it everybody is smooth and young. Here it is made for all of ours
from the numbers they carry. Those who had a talking portrait get the lines, stubble and colouring of that portrait too:
the picture is laid on the fitted head, its painted light is taken out, and what is left is the skin.
"""
import io,struct,sys
from functools import lru_cache
import numpy as np
from PIL import Image
from . import likeness as L,owned
from .target import sources
from .likeness import R
from ..cinematic.crossing_assets import BSA
SIDE=256


@lru_cache(None)
def pictures():
    return [BSA(p) for p in sorted(L.HOME.glob('Fallout - Textures*.bsa'))]


@lru_cache(None)


def texture(name):
    n=name.lower().replace('\\','/')
    n=n if n.startswith('textures/') else 'textures/'+n
    for b in pictures():
        if n in b.index:
            return np.asarray(Image.open(io.BytesIO(b.read(n))).convert('RGB').resize((SIDE,SIDE),Image.LANCZOS)).astype(float)


@lru_cache(None)


def modes(model):
    """The skin sliders of a head, as changes of colour, the way up the texture is."""
    raw=L.mesh().read(model.lower().replace('\\','/').rsplit('.',1)[0]+'.egt')
    rows,cols,even=struct.unpack('<3I',raw[8:20])
    assert raw[:8]==b'FREGT003' and rows==cols==SIDE
    row=np.frombuffer(raw,np.dtype([('s','<f4'),('d','i1',(3,rows,cols))]),even,64)
    return (row['s'][:,None,None,None]*row['d'].astype('f4'))[:,:,::-1].transpose(0,2,3,1)


@lru_cache(None)


def races():
    """What a race's head looks like by sex: its model, its picture and its own skin numbers."""
    out={}
    for n,src in enumerate(sources()):
        for i,r in src.named(b'RACE'):
            if i in out:
                continue
            who=out[i]={'name':R.text(dict(r)[b'EDID']),'m':{},'f':{}}
            head=False
            sex=None
            part=None
            for k,v in r:
                if k==b'NAM0':
                    head=True
                elif k==b'NAM1':
                    head=False
                elif k in (b'MNAM',b'FNAM'):
                    sex='m' if k==b'MNAM' else 'f'
                elif k==b'INDX':
                    part=R.ui(v[:4])
                elif head and sex and part==0 and k==b'MODL':
                    who[sex]['model']='meshes/'+R.text(v)
                elif head and sex and part==0 and k==b'ICON':
                    who[sex]['picture']=R.text(v)
                elif k==b'FGTS' and sex:
                    who[sex]['tints']=np.frombuffer(v,'<f4').astype(float)
    return out


def flat(head,points):
    """For every dot of the texture, where on the head it is: (point, normal), and which dots are on it at all."""
    f=head.faces
    n=np.cross(points[f[:,1]]-points[f[:,0]],points[f[:,2]]-points[f[:,0]])
    vn=np.zeros_like(points)
    for k in range(3):
        np.add.at(vn,f[:,k],n)
    vn/=np.linalg.norm(vn,axis=1,keepdims=True)+1e-9
    where=np.zeros((SIDE,SIDE,6))
    got=np.zeros((SIDE,SIDE),bool)
    uv=head.uv*SIDE-.5
    for a,b,c in f:
        x,y=uv[[a,b,c]].T
        x0,x1,y0,y1=max(0,int(x.min())),min(SIDE,int(x.max())+2),max(0,int(y.min())),min(SIDE,int(y.max())+2)
        area=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0])
        if x1<=x0 or y1<=y0 or abs(area)<1e-9:
            continue
        gx,gy=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1))
        w1=((gx-x[0])*(y[2]-y[0])-(x[2]-x[0])*(gy-y[0]))/area
        w2=((x[1]-x[0])*(gy-y[0])-(gx-x[0])*(y[1]-y[0]))/area
        w0=1-w1-w2
        ok=(w0>-.02)&(w1>-.02)&(w2>-.02)
        both=np.concatenate([points,vn],1)
        where[y0:y1,x0:x1][ok]=(w0[...,None]*both[a]+w1[...,None]*both[b]+w2[...,None]*both[c])[ok]
        got[y0:y1,x0:x1]|=ok
    return where,got


def blur(a,r):
    """Soften a picture of numbers."""
    a=(a if a.ndim==3 else a[...,None]).astype(float)
    n=max(1,int(r*3))
    k=np.exp(-.5*(np.arange(-n,n+1)/r)**2)
    k/=k.sum()
    for axis in (0,1):
        p=np.pad(a,[(n,n) if x==axis else (0,0) for x in range(3)],mode='edge')
        a=sum(w*np.take(p,np.arange(i,i+a.shape[axis]),axis) for i,w in enumerate(k))
    return a


def head_picture(campaign,name):
    b=owned.read(campaign,f'art\\heads\\{name}nf1.frm')
    w,h=struct.unpack_from('>HH',b,62)
    a=np.frombuffer(b,'u1',w*h,74).reshape(h,w)
    pal=np.minimum(255,np.frombuffer(owned.read(campaign,'color.pal')[:768],'u1').reshape(256,3).astype(int)*4).astype(float)
    return pal[a],a>0


def drawn(campaign,who,plain):
    """How the skin of a talking portrait differs from ``plain``, the head's own colours; and how sure of it we are."""
    from .portraits import MARKS
    sex,picture,marks=MARKS[who]
    head=L.Head()
    _,people=L.population()
    numbers,x,_,_=L.fit(head,marks,people[sex],.6)
    ids=L.points(head)
    home=head.points+np.tensordot(people[sex].mean(0),head.moves,1)
    centre=(home[ids['eyeIL']]+home[ids['eyeIR']])/2
    spin=L.turn(*x[:3])
    from . import bulk
    heavy=who in bulk.HEAVY
    if heavy:
        numbers,x=bulk.numbers(who,head)
        spin=L.turn(*x[:3])
    where,got=flat(head,bulk.sculpt(who,head,head.shape(numbers)) if heavy else head.shape(numbers))
    at=(where[...,:3]-centre)@spin.T
    px=x[4]-at[...,0]*x[3]
    py=x[5]-at[...,2]*x[3]
    n=where[...,3:]@spin.T
    n/=np.linalg.norm(n,axis=2,keepdims=True)+1e-9
    im,on=head_picture(campaign,picture)
    h,w=on.shape
    im=blur(np.where(on[...,None],im,im[on].mean(0)),.6)
    ix,iy=np.clip(px,0,w-1.01),np.clip(py,0,h-1.01)
    a,b=ix.astype(int),iy.astype(int)
    fx,fy=(ix-a)[...,None],(iy-b)[...,None]
    seen=(im[b,a]*(1-fx)+im[b,a+1]*fx)*(1-fy)+(im[b+1,a]*(1-fx)+im[b+1,a+1]*fx)*fy
    # Only what faces us, is on the head and lies between the hairline and the chin. Ears and the back of the head keep the plain skin.
    tall=marks['chin'][1]-(marks['eyeIL'][1]+marks['eyeIR'][1])/2
    top=min(marks[k][1] for k in marks if k.startswith(('brow','eye')))-tall*.22
    sure=got*on[b,a]*np.clip((n[...,1]-.25)/.35,0,1)*np.clip((py-top)/(tall*.12),0,1)*np.clip((marks['chin'][1]+tall*(.17 if heavy else .05)-py)/(tall*.08),0,1)*np.clip((at[...,1]+4.2)/1.2,0,1)
    # past the jowls it is coat
    if heavy:
        sure=sure*np.clip((tall*.56-np.abs(px-x[4]))/(tall*.14),0,1)
    nx,ny,nz=n[...,0],n[...,1],n[...,2]
    Y=np.stack([np.ones_like(nx),nx,ny,nz,nx*ny,ny*nz,nz*nx,nx*nx-ny*ny,3*nz*nz-1],2)
    w_=sure.copy()
    shade=np.ones_like(seen)
    for _ in range(8):
        for c in range(3):
            A=Y*plain[...,c:c+1]
            q=w_.ravel()>.02
            s=np.sqrt(w_.ravel()[q])[:,None]
            M=A.reshape(-1,9)[q]*s
            shade[...,c]=Y@np.linalg.solve(M.T@M+np.eye(9)*np.trace(M.T@M)*2e-3,M.T@(seen[...,c].ravel()[q]*s[:,0]))
        shade=np.maximum(shade,.12*shade[sure>.3].mean(0))
        off=np.log((seen.mean(2)+4)/((shade*plain).mean(2)+4))
        w_=sure/(1+(off/.35)**2)
    ratio=np.log((seen+6)/(shade*plain+6)).clip(-1.4,1.0)
    # Coloured lamps in the picture are not the colour of the skin either.
    light=ratio.mean(2,keepdims=True)
    ratio=light+(ratio-light)*.3
    # Broad patches left over are the picture's cast shadows, not the person. Both halves of the face help each other out.
    soft=lambda v,r:blur(v*sure[...,None],r)/(blur(sure,r)+1e-3)
    low=soft(ratio,20)
    ratio=ratio-low*.75
    other,trust=ratio[:,::-1],sure[:,::-1]
    lit=np.clip(shade.mean(2)/shade[sure>.3].mean(),.15,1.3)
    a,b=sure*lit**2,trust*lit[:,::-1]**2
    whole=(a[...,None]*ratio+.6*b[...,None]*other)/(a+.6*b+1e-3)[...,None]
    sure=blur(np.maximum(sure,trust*.8),2)[...,0]
    # The most dramatic paintings would leave a mask of stripes. Keep every face about as strongly drawn as the calmer ones.
    q=sure>.5
    return numbers,whole*min(1,.34/(whole[q].mean(1).std()+1e-6)),sure


def tint(plain,add,whole=None,sure=None,strength=1.):
    """The little picture itself: grey is no change, and it counts double."""
    skin=np.clip(plain+add,1,255)
    if whole is not None:
        add=add+(skin*np.exp(whole*strength)-skin)*sure[...,None]
    return np.rint(np.clip(128+add/2,0,255)).astype('u1')


def dds(a):
    """The way the game keeps its own: plain colours, never compressed, with every smaller size behind the big one."""
    side=len(a)
    im=Image.fromarray(a)
    n=side.bit_length()
    out=b'DDS '+struct.pack('<31I',124,0x2100f,side,side,side*3,1,n,*[0]*11,32,64,0,24,0xff0000,0xff00,0xff,0,0x401008,0,0,0,0)
    return out+b''.join(np.asarray(im.resize((side>>k,)*2,Image.BOX))[...,::-1].tobytes() for k in range(n))


@lru_cache(None)


def shown():
    """Who has a portrait, by campaign: {name: script}"""
    from .cast import everybody
    from .portraits import MARKS
    out={}
    for (campaign,script),people in everybody().items():
        if script in MARKS:
            out.setdefault(campaign,{})[people[0].name]=script
    return out


def make(campaign):
    """A skin for everybody of a finished world, in an archive of its own."""
    import hashlib
    from collections import Counter
    from pathlib import Path
    from .archive import write
    from .build import payload
    from .source import EXPORT,output
    esp,files=payload(campaign)
    raw=next(p for r,p in files.items() if r.name==esp).read_bytes()
    store=EXPORT/campaign/'skins'
    store.mkdir(parents=True,exist_ok=True)
    known=dict(races())
    out={}
    count=Counter()
    faces=shown().get(campaign,{})
    used=set()
    for t,i,fl,p,n,path in R.records(raw,tops=(b'RACE',)):
        # A race of one: the same skin, on a head of its own shape.
        if t==b'RACE':
            known[i]=next(r for r in list(known.values()) if r['name']==R.text(dict(R.fields(R.body(raw,fl,p,n)))[b'EDID']).split('_')[-1])
    for t,i,fl,p,n,path in R.records(raw,tops=(b'NPC_',)):
        if t!=b'NPC_':
            continue
        d=dict(R.fields(R.body(raw,fl,p,n)))
        r=known.get(R.ui(d[b'RNAM'][:4]),{}).get('f' if R.ui(d[b'ACBS'][:4])&1 else 'm') or {}
        name=R.text(d.get(b'FULL',b''))
        if not {'model','picture','tints'}<=set(r) or len(d.get(b'FGTS',b''))!=200:
            count['left plain']+=1
            continue
        try:
            sliders=modes(r['model'])
        except KeyError:
            count['no sliders for '+r['model'].rsplit('\\',1)[-1]]+=1
            continue
        plain=texture(r['picture'])
        if plain is None:
            count['no picture']+=1
            continue
        numbers=np.frombuffer(d[b'FGTS'],'<f4')+r['tints']
        who=faces.get(name)
        f=store/(hashlib.sha1(repr((r['model'],r['picture'],numbers.round(4).tolist(),who,7 if who else 2)).encode()).hexdigest()[:20]+'.dds')
        if not f.is_file():
            add=np.tensordot(numbers,sliders,1)
            f.write_bytes(dds(tint(plain,add,*(drawn(campaign,who,np.clip(plain+add,1,255))[1:] if who else ()))))
        out[f'textures\\characters\\facemods\\{esp.lower()}\\{i&0xffffff:08x}_0.dds']=f
        used.add(f.name)
        count['from a portrait' if who else 'from their numbers']+=1
    for f in store.glob('*.dds'):
        if f.name not in used:
            f.unlink()
    pack=output(campaign)/(Path(esp).stem+' - Faces.bsa')
    n,kept=write(pack,out,2)
    print(campaign,dict(count),pack.name,f'{pack.stat().st_size/1e6:.1f} MB',flush=True)
    return count


if __name__=='__main__':
    make(sys.argv[1])
