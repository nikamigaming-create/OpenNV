"""Put the export's pieces together as New Vegas meshes."""
import numpy as np
from .nif import Mesh,unit
from .source import M
from .thin import thin

def noise(p):
    """Broad wear, the same wherever a model is used."""
    a=np.sin(p[:,0]*3.1+np.sin(p[:,2]*2.3)*1.7)+np.sin(p[:,1]*2.7+np.sin(p[:,0]*1.9)*1.3)+np.sin(p[:,2]*3.7+p[:,1]*1.1)
    return a/3

def solid(v,o):
    """Triangles as loose corners."""
    return v[o.reshape(-1)]

def lay(points,normals,uvs,tones,order,look,local,at,turn):
    """One surface in game units. ``local`` is where the pattern is fixed: the model or the ground of the town."""
    p=points@at[:3]+at[3];linearmap=at[:3];flip=np.linalg.det(linearmap)<0
    try:back=np.linalg.inv(linearmap).T
    except np.linalg.LinAlgError:return None
    n=normals@back if len(normals)==len(points) else None;o=order.reshape(-1,3)
    if flip:o=o[:,::-1]
    if n is None or not len(n):
        c=np.cross(p[o[:,2]]-p[o[:,0]],p[o[:,1]]-p[o[:,0]]);n=np.zeros_like(p)
        for i in range(3):np.add.at(n,o[:,i],c)
    n=unit(n)
    if look.lay=='box':
        if len(o)>70:
            # The pattern is laid on afterwards, so here only the shape and its wear have to stay.
            worn=np.zeros((len(p),4),'f4');has=len(tones)==len(points)
            if has:worn[:]=tones
            big=float(np.ptp(p,axis=0).max());less=thin([((p*M).astype("f4"),n.astype('f4'),np.zeros((len(p),2),'f4'),worn,o)],max(36,int(len(o)*.22)),most=min(1.3,.45+.2*big),index=True)
            o=less
        q=(points if local else p);face=np.cross(q[o[:,2]]-q[o[:,0]],q[o[:,1]]-q[o[:,0]]);axis=np.abs(face).argmax(1)
        corners=o.reshape(-1);axis=np.repeat(axis,3);q=q[corners]
        uv=np.where((axis==0)[:,None],q[:,[2,1]],np.where((axis==1)[:,None],q[:,[0,2]]+.37,q[:,[0,1]]+.71))
        if look.turned:uv=uv[:,::-1]
        scale=np.broadcast_to(np.asarray(look.scale,'f4'),(2,));uv=uv*scale;uv=uv*[1,-1]
        p,n=p[corners],n[corners];tone=tones[corners] if len(tones)==len(points) else None;o=np.arange(len(corners)).reshape(-1,3)
    else:
        if len(uvs)!=len(points):uvs=np.zeros((len(points),2),'f4')
        uv=uvs[:,::-1] if look.turned else uvs;uv=uv*np.broadcast_to(np.asarray(look.scale,'f4'),(2,));tone=tones if len(tones)==len(points) else None
    colour=np.ones((len(p),4),'f4');colour[:,:3]=look.tint
    if look.shade=='worn' and tone is not None:
        colour[:,:3]*=(((.42+.58*tone[:,:1])*(1+.22*noise(p)[:,None]))**(1/1.5)).astype('f4')
    elif look.shade=='mesh' and tone is not None:colour*=tone
    elif look.shade=='glass':colour[:,3]=.38
    colour=np.clip(colour,0,1)
    # Godot's front faces wind clockwise, the game's the other way. The turn of the axes keeps the handedness.
    v=(p@turn.T)*M;n=n@turn.T;t=o[:,::-1]
    return v.astype('f4'),n.astype('f4'),uv.astype('f4'),colour,t.astype('i4')

def tidy(v,n,uv,c,t):
    """Join equal corners again."""
    row=np.concatenate((np.round(v,2),np.round(n,2),np.round(uv,4),np.round(c,2)),1).astype('f4')+0.
    key=row.view(np.dtype((np.void,row.dtype.itemsize*row.shape[1]))).ravel();_,first,back=np.unique(key,return_index=True,return_inverse=True)
    t=back.reshape(-1)[t];t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,2]!=t[:,0])]
    return v[first],n[first],uv[first],c[first],t

class Pile:
    """Surfaces of one mesh file, joined by what they are made of."""
    def __init__(self):self.rows={};self.hard=[]
    def add(self,skin,made,both=False,hard=True,separate=False):
        v,n,uv,c,t=made
        if hard:self.hard.append((v,t))
        if both:t=np.concatenate((t,t[:,::-1]+len(v)));v=np.concatenate((v,v));n=np.concatenate((n,-n));uv=np.concatenate((uv,uv));c=np.concatenate((c,c))
        key = len(self.rows) if separate else repr(skin)
        self.rows.setdefault(key,(skin,[]))[1].append((v,n,uv,c,t))
    def meshes(self):
        out=[]
        for skin,parts in self.rows.values():
            base=np.cumsum([0]+[len(p[0]) for p in parts[:-1]]);t=np.concatenate([p[4]+b for p,b in zip(parts,base)]);v,n,uv,c=(np.concatenate([p[i] for p in parts]) for i in range(4))
            v,n,uv,c,t=tidy(v,n,uv,c,t)
            if len(t):out.append(Mesh(skin,v,n,uv,c,t))
        return out
    def solid(self):
        if not self.hard:return None
        base=np.cumsum([0]+[len(p[0]) for p in self.hard[:-1]]);return np.concatenate([p[0] for p in self.hard]),np.concatenate([p[1]+b for p,b in zip(self.hard,base)])
