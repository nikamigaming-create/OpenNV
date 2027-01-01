"""Reads the model files that we write ourselves, far sooner than a reader of all models could."""
import struct
import numpy as np

def nif_rows(d):
    """(points, normals, picture, wear, triangles, texture, whether it blends) of one of our own model files."""
    for *row,alpha in nif_parts(d):yield *row,alpha&1

def nif_parts(d):
    """The same with the flags of its alpha: 1 blends, 512 cuts out."""
    p=d.index(b'\n')+1;n,=struct.unpack_from('<I',d,p+9);p+=17
    for _ in range(3):p+=1+d[p]
    k,=struct.unpack_from('<H',d,p);p+=2;kinds=[]
    for _ in range(k):l,=struct.unpack_from('<I',d,p);p+=4;kinds.append(d[p:p+l].decode());p+=l
    idx=struct.unpack_from(f'<{n}H',d,p);p+=2*n;size=struct.unpack_from(f'<{n}I',d,p);p+=4*n;s,=struct.unpack_from('<I',d,p);p+=8
    for _ in range(s):l,=struct.unpack_from('<I',d,p);p+=4+l
    p+=4+4*struct.unpack_from('<I',d,p)[0];at=[]
    for i,z in zip(idx,size):at.append((kinds[i&0x7fff],p,z));p+=z
    for kind,p,z in at:
        if kind!='NiTriShape':continue
        q=p+4;e,=struct.unpack_from('<I',d,q);q+=4+4*e+4+4+52;m,=struct.unpack_from('<I',d,q);props=struct.unpack_from(f'<{m}i',d,q+4);q+=4+4*m+4;data,=struct.unpack_from('<i',d,q);file='';alpha=0
        for r in props:
            name,a,_=at[r]
            if name=='NiAlphaProperty':alpha,=struct.unpack_from('<H',d,a+12)
            if name=='BSShaderPPLightingProperty':
                t=at[struct.unpack_from('<i',d,a+34)[0]][1]+4;l,=struct.unpack_from('<I',d,t);file=d[t+4:t+4+l].decode('cp1252')
        a=at[data][1];nv,=struct.unpack_from('<H',d,a+4);q=a+9;get=lambda c,q:(np.frombuffer(d,'<f4',nv*c,q).reshape(nv,c),q+4*nv*c)
        v,q=get(3,q);nm,q=get(3,q+3);q+=24*nv+16;c=np.ones((nv,4),'f4');has=d[q];q+=1
        if has:c,q=get(4,q)
        uv,q=get(2,q);nt,=struct.unpack_from('<H',d,q+6);yield v,nm,uv,c,np.frombuffer(d,'<u2',nt*3,q+13).reshape(-1,3).astype('i4'),file,alpha

def largest(v,t,most):
    """Which faces stay when only the ``most`` largest do."""
    if len(t)<=most:return np.arange(len(t))
    area=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1);return np.sort(np.argsort(-area)[:most])
