"""slice.py <glb> <mesh> <height> ...: draws level cuts through the front of a head, in metres; out/zoom.png."""
import sys,json,struct,subprocess,numpy as np
b=open(sys.argv[1],'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);B=b[28+n:]
def acc(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'f4',5123:'u2',5125:'u4',5121:'u1'}[a['componentType']];w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];return np.frombuffer(B,t,a['count']*w,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w)
p=[m for m in j['meshes'] if sys.argv[2] in m['name']][0]['primitives'][0];P=acc(p['attributes']['POSITION']).astype(float);I=acc(p['indices']).reshape(-1,3);S=700;im=np.full((S,S*len(sys.argv[3:]),3),30,'u1')
for c,h in enumerate(map(float,sys.argv[3:])):
    T=P[I];s=T[:,:,1]-h;hit=(s.min(1)<0)&(s.max(1)>0)
    for t,d in zip(T[hit],s[hit]):
        e=[t[a]+(t[(a+1)%3]-t[a])*d[a]/(d[a]-d[(a+1)%3]) for a in range(3) if d[a]*d[(a+1)%3]<0]
        if len(e)<2:continue
        q=e[0]+(e[1]-e[0])*np.linspace(0,1,200)[:,None];X=((-q[:,0]/.10+.5)*S).astype(int);Y=((q[:,2]+.16)/.10*S).astype(int);o=(X>=1)&(X<S-1)&(Y>=1)&(Y<S-1);X,Y=X[o]+c*S,Y[o]
        for a in (0,1):
            for g in (0,1):im[Y+a,X+g]=(120,230,140)
f=im.shape;subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{f[1]}x{f[0]}','-i','-','out/zoom.png'],input=im.tobytes())
