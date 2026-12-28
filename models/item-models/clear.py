import struct,json,numpy as np
f='runtime/assets/classic/props/film_tanker.glb'
h=open(f,'rb');h.read(12);n,=struct.unpack('<I',h.read(4));h.read(4);j=json.loads(h.read(n));m,_=struct.unpack('<II',h.read(8));b=h.read(m)
def acc(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']]
    return np.frombuffer(b,np.float32,a['count']*3,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
P=np.concatenate([acc(p['attributes']['POSITION'])+np.array(x.get('translation',[0,0,0])) for x in j['nodes'] if 'mesh' in x for p in j['meshes'][x['mesh']]['primitives']])
def ship(t):
    s=np.clip((t-110)/10,0,1);c=1-s*s*(3-2*s); return np.stack([P[:,2]-106-30*c,P[:,1],-P[:,0]+12.7+1.6+3*c],1)
if __name__=='__main__':
    for t in (112,115,118,120):
        W=ship(t);print('t',t,'bow at',W[:,0].max().round(1))
        xs=range(-42,-8,4);print('y      '+' '.join(f'{x:6d}' for x in xs))
        for y in range(0,40,2):
            r=[]
            for x in xs:
                s=W[(W[:,0]>=x)&(W[:,0]<x+4)&(W[:,1]>=y)&(W[:,1]<y+2)]; r.append(f'{s[:,2].min():6.1f}' if len(s) else '     .')
            print(f'{y:3d}    '+' '.join(r))
