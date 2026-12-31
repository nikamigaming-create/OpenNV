"""Fewer triangles for the towns. The old exports carry film-size detail that a headset never shows."""
import ctypes,functools,subprocess
from pathlib import Path
import numpy as np
from .source import M
from .target import CACHE
HERE=Path(__file__).with_suffix('.cpp');PACKED=Path(__file__).with_suffix('.dll');LIB=PACKED if PACKED.is_file() else CACHE/'thin.dll'
VSWHERE=r'C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe'

def compile():
    """Once, with the compiler that builds everything else here. A packed copy of the builder has it ready."""
    LIB.parent.mkdir(parents=True,exist_ok=True);where=subprocess.run([VSWHERE,'-latest','-products','*','-property','installationPath'],capture_output=True,text=True,check=True).stdout.strip()
    bat=LIB.with_name('thin.cmd');bat.write_text(f'@call "{where}\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n@cl /nologo /O2 /EHsc /std:c++17 /LD "{HERE}" /Fe:"{LIB}" /Fo:"{LIB.with_suffix(".obj")}"\n')
    r=subprocess.run(['cmd','/c',str(bat)],capture_output=True,text=True)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)

@functools.lru_cache(None)
def lib():
    if LIB!=PACKED and (not LIB.is_file() or LIB.stat().st_mtime<HERE.stat().st_mtime):compile()
    f=ctypes.CDLL(str(LIB)).thin;f.argtypes=[ctypes.c_void_p]*4+[ctypes.c_int]+[ctypes.c_void_p]*3+[ctypes.c_int]*2+[ctypes.c_double]*2;return f

def budget(size):
    """Triangles for something this many metres across, on its longest side."""
    return int(np.clip(700+900*size,900,12000))

def soften(v,n,uv,c,t):
    """Models that were made facet by facet get one smooth skin, with an edge only where there is one."""
    if len(t)<24:return v,n,uv,c,t
    places=len(np.unique(np.round(v,1),axis=0));faced=len(np.unique(np.round(np.c_[v,n],1),axis=0))
    if faced<places*2.2:return v,n,uv,c,t
    v=np.ascontiguousarray(v,'f4');t=np.ascontiguousarray(t,'i4');out=np.empty((len(t)*3,3),'f4');lib();f=ctypes.CDLL(str(LIB)).soften;f.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_double]
    f(v.ctypes,len(v),t.ctypes,len(t),out.ctypes,.62);o=t.reshape(-1);return v[o],out,uv[o],c[o],np.arange(len(o)).reshape(-1,3)

def walls(solid):
    """What stops people needs the shape only, to within a few centimetres."""
    v,t=solid;one=np.zeros((len(v),4),'f4');up=one[:,:3].copy();up[:,2]=1;size=float(np.ptp(v,axis=0).max())/M
    (v,_,_,_,t),=thin([(np.asarray(v,'f4'),up,one[:,:2],one,np.asarray(t,'i4'))],max(200,budget(size)//3),.4,min(3.5,1+.3*size)) if len(t) else ((v,0,0,0,t),);return v,t

def thin(rows,target=None,fine=.12,most=None,index=False):
    """Rows of (points, normals, picture, wear, triangles). ``fine`` and ``most`` are how far, in units, a surface may ever move."""
    if not sum(len(r[4]) for r in rows):return [None]*len(rows)
    base=np.cumsum([0]+[len(r[0]) for r in rows]);v,n,uv,c=(np.ascontiguousarray(np.concatenate([r[i] for r in rows]),'f4') for i in range(4))
    t=np.ascontiguousarray(np.concatenate([r[4]+b for r,b in zip(rows,base)]),'i4');mat=np.repeat(np.arange(len(rows)),[len(r[4]) for r in rows]).astype('i4');keep=np.empty(len(t),'i4')
    size=float(np.ptp(v,axis=0).max())/M;most=most or min(2.,.45+.22*size);want=target or budget(size);go=lambda m:lib()(v.ctypes,n.ctypes,uv.ctypes,c.ctypes,len(v),t.ctypes,mat.ctypes,keep.ctypes,len(t),want,fine,m);got=go(most);out=[]
    if got>want*1.5 and not index:t,mat=np.ascontiguousarray(t[keep[:got]]),np.ascontiguousarray(mat[keep[:got]]);keep=np.empty(got,'i4');got=go(most*2.2) # still far too rich for its size
    keep=keep[:got]
    if not got:return np.ascontiguousarray(np.concatenate([r[4] for r in rows]),'i4') if index else [r if len(r[4]) else None for r in rows]
    if index:return t[keep].astype('i4')
    for i in range(len(rows)):
        f=t[keep[mat[keep]==i]]
        if len(f):used,again=np.unique(f,return_inverse=True);out.append((v[used],n[used],uv[used],c[used],again.reshape(-1,3).astype('i4')))
        else:out.append(None)
    return out
