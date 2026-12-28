"""nose.py <glb> <mesh> <x0> <x1> <y0> <y1> <z0> <z1>: what the pictures hold at a place of a finished head (metres, as the engine stands it)."""
import sys,json,struct,subprocess,numpy as np
b=open(sys.argv[1],'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);B=b[28+n:]
def acc(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'f4',5123:'u2',5125:'u4',5121:'u1'}[a['componentType']];w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];o=v.get('byteOffset',0)+a.get('byteOffset',0)
    return np.frombuffer(B,t,a['count']*w,o).reshape(-1,w)
m=[m for m in j['meshes'] if sys.argv[2] in m['name']][0];p=m['primitives'][0];P=acc(p['attributes']['POSITION']);N=acc(p['attributes']['NORMAL']);U=acc(p['attributes']['TEXCOORD_0']);I=acc(p['indices']).reshape(-1,3)
print(m['name'],P.min(0),P.max(0),len(I))
R=np.array(sys.argv[3:9],float).reshape(3,2);C=P[I].mean(1);k=np.all((C>R[:,0])&(C<R[:,1]),1);T=I[k];print('faces here',len(T))
def raw(f):
    r=subprocess.run(['ffmpeg','-v','error','-i',f,'-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout;s=int((len(r)/3)**.5);return np.frombuffer(r,'u1').reshape(s,s,3)
u=U[T];e,f=u[:,1]-u[:,0],u[:,2]-u[:,0];sg=e[:,0]*f[:,1]-e[:,1]*f[:,0];q=P[T];real=np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1);fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);fn/=np.maximum(np.linalg.norm(fn,axis=1),1e-12)[:,None]
print('mirrored in the picture',int((sg>0).sum()),'of',len(sg),'| pixels a triangle, least/median',np.min(abs(sg))*2048**2/2,np.median(abs(sg))*2048**2/2)
print('shading normal against the face',np.sort((fn*N[T].mean(1)).sum(1))[:8].round(2))
c=u.mean(1)
for name in ('base','orm','normal'):
    im=raw(f'out/pulled_{name}.png');s=len(im);v=im[np.clip((c[:,1]*s).astype(int),0,s-1),np.clip((c[:,0]*s).astype(int),0,s-1)];d=np.argsort(v.sum(1))[:10];print(name,'median',np.median(v,0),'darkest',[(v[i].tolist(),C[k][i].round(4).tolist(),bool(sg[i]>0),round(abs(sg[i])*s*s/2,1)) for i in d[:6]])
f=P[P[:,2]>P[:,2].max()-.004];print('most forward',f.mean(0).round(4))
bad=(sg>0);w=C[k][bad];print('mirrored in front:',[(a.round(3).tolist(),round(float(g)*2048**2/2,1)) for a,g in zip(w,sg[bad]) if a[2]<-.06][:20])
back=(fn*N[T].mean(1)).sum(1)<.3;print('shaded away from their face, in front:',[a.round(3).tolist() for a in C[k][back] if a[2]<-.06][:20])
