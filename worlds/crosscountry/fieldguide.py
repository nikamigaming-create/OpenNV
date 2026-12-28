"""Build the offline driver's map from the same surveyed coordinates as the plugin.

A diagram can show the switches without loading a save. Only real, accepted
right-eye recordings can populate the optional photographs in this guide.
"""
from __future__ import annotations
from base64 import b64encode
import io
import json
from pathlib import Path
import numpy as np
from PIL import Image
from .atlas import REGIONS,Surface,spurs
from .cartography import routes
from .switches import wash
from .roadside import NAMES,tolls
from .stories import JOBS
from .interiors import ROOMS
from .records import OUT,WORK

WIDTH=1600
HEIGHT=564

def payload(blob):
    return 'data:image/jpeg;base64,'+b64encode(blob).decode('ascii')

def relief(t):
    # Rotate the native map 90 degrees counterclockwise so west is at left.
    # The long axis is compressed to keep both diverging lanes legible.
    r=t.r
    bed=t.heights[1:-1,1:-1].T[::-1,::-1].astype('f')*8
    field=np.asarray(Image.fromarray(bed).resize((WIDTH,HEIGHT),Image.Resampling.BICUBIC))
    gx,gy=np.gradient(field)
    vibe=(12*gx-17*gy)/np.sqrt(12+gx*gx+gy*gy)
    contours=(np.remainder(field+42,350)<17)
    rough=np.random.default_rng(r.seed).normal(0,3,field.shape)
    h=np.clip(field/r.peak,0,1)
    base=np.array([233.,215.,172.])
    ink=np.array([[140,103,66],[154,98,59],[161,103,59],[159,127,66],
                  [89,110,78],[92,122,114],[99,96,73],[113,123,92]])[r.number-1]
    levels=h*.85
    color=base*(1-levels[:,:,None])+ink*levels[:,:,None]
    color+=(vibe-12*contours+rough)[:,:,None]
    if r.water>-4096:
        pools=field<r.water
        color[pools]=np.array([104.,143.,139.])+rough[pools,None]
    buf=io.BytesIO()
    Image.fromarray(np.clip(color,0,255).astype('u1')).save(buf,'JPEG',quality=83,optimize=True)
    return payload(buf.getvalue())

def draw(t):
    r=t.r
    j=JOBS[r.number-1]
    room=ROOMS[r.number-1]
    low,high=np.asarray(r.bounds[0])*4096
    west=r.bounds[1][1]*4096
    def pt(x,y,*z):return [round((west-y)*WIDTH/(2*west),1),round((high-x)*HEIGHT/(high-low),1)]
    def track(points):
        orig=np.array(points)
        indices=[0]
        def split(a,b):
            if b-a<2:return
            c=orig[b]-orig[a]
            n=np.hypot(*c)
            d=orig[a+1:b]-orig[a]
            k=abs(d[:,0]*c[1]-d[:,1]*c[0])/max(n,.1)
            i=np.argmax(k)
            if k[i]<24:return
            mid=a+i+1
            split(a,mid)
            indices.append(mid)
            split(mid,b)
        split(0,len(orig)-1)
        indices.append(len(orig)-1)
        return 'M'+' '.join('%g,%g'%tuple(pt(*orig[k])) for k in indices)
    fixed=[dict(kind=k,d=track(p)) for k,p in routes(t) if k in ('link','spur') or
           k=='trail' and (min(y for x,y in p)==0 or max(y for x,y in p)==0)]
    paths=[]
    for bit in range(4):
        sign=1-2*(bit%2)
        branch=bit>=2
        y=np.arange(0,r.mouths+1,128)*sign
        for v in (0,1):
            line=[(t.route(yy,branch,v)[0],yy) for yy in y]
            length=np.diff([(x,y_,t.route(y_,branch,v)[1]) for x,y_ in line],axis=0)
            metres=round(float(np.linalg.norm(length,axis=1).sum())/70,1)
            paths.append(dict(bit=bit,value=v,d=track(line),m=metres,
                              wash=pt(*wash(t,sign,v)) if branch else None))
    lots=[dict(name=p.title,pt=pt(p.x,p.y),through=p.through or
               r.number==4 or (r.number==7 and p.sign<=0)) for p in spurs.lots(r)]
    risk=[dict(pt=pt(p.x,p.y),name=name) for p,name in zip(tolls(t),NAMES[r.number-1],strict=True)]
    return dict(id=r.number,name=r.name,high=r.high,low=r.low,job=j.name,lead=j.lead,
                day=j.hello,night=j.dark,offer=j.offer,room=room.name,letter=room.letter,
                town=r.town,street=pt(r.lane,r.town_y),end=r.end,dead=pt(r.end_x,r.town_y),
                lots=lots,risk=risk,fixed=fixed,paths=paths,relief=relief(t))

def build():
    folder=Path(__file__).parent
    base=(folder/'fieldguide.html').read_text(encoding='utf-8')
    data=[draw(Surface(r)) for r in REGIONS]
    for d in data:
        assert len(d['paths'])==8 and len(d['risk'])==2
        assert d['end'] and d['town'] and d['room']
    target=OUT/'The-Long-Haul-Atlas.html'
    base=base.replace('/*data*/[]',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    target.write_text(base,encoding='utf-8')
    print(target,target.stat().st_size)

if __name__=='__main__':build()
