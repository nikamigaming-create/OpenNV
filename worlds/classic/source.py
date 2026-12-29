"""Read the neutral export. Metres, Y up, the scene turned 30 degrees from the map."""
import json,math
from functools import cached_property
import numpy as np
from .target import BUILT,EXPORT
# Never inside The Long Haul's own Data folder, which is what gets packaged.
def output(campaign):return BUILT/campaign/'Data'
M=70.            # game units in a metre
PX=3*M           # game units in one step of the world map
# From the scene (x, y up, z) to the game's axes with the map's east as +X and its north as +Y.
C,S=.8660254,.5
TURN=np.array([[C,0,S],[S,0,-C],[0,1,0]])
# The open-air quarters of a town that the old game reached by a map change. Each stands beside its town, a short walk away.
QUARTERS={'fallout-1':{'Shady Sands':('shadye',),'Junktown':('junkkill','junkcsno'),'Necropolis':('hallded','watrshd'),'Hub':('hubdwntn','huboldtn','hubheigt','hubwater'),
                       'Boneyard':('lablades','lafollwr','laripper','lagunrun')},
          'fallout-2':{'Arroyo':('arvillag','artemple','argarden'),'Klamath':('klamall','klatrap','klagraz','klacanyn')}}
FRAME=np.array([[1.,0,0],[0,0,-1],[0,1,0]])  # a model's own axes, without the turn of the map

class Land:
    def __init__(self,campaign):
        self.campaign=campaign
        self.folder=EXPORT/campaign
        self.said=json.loads((self.folder/'land.json').read_text(encoding='utf8'))
        if self.said['schema']!='opennv-classic-land-export/v1':raise ValueError('Unknown land export')
        self.width,self.height=self.said['width'],self.said['height']
        shape=(self.height,self.width)
        self.heights=np.fromfile(self.folder/'heights.f32','<f4').reshape(shape)
        self.road=np.fromfile(self.folder/'road.f32','<f4').reshape(shape)
        self.water=np.fromfile(self.folder/'water.u8','u1').reshape(shape)>0
        self.colours=np.fromfile(self.folder/'colours.rgba8','u1').reshape(shape+(4,))[...,:3]
        self._quarters()
    def _quarters(self):
        """Finds each quarter the flattest free plot beside its town, off the old roads, and a road to it."""
        hx,hy=(v/3 for v in self.said['half']);places=self.said['places'];sx,sy=2*hx+7,2*hy+7
        for town in list(places):
            for stem in QUARTERS[self.campaign].get(town['name'],()):
                if not (self.folder/f'maps/{stem}-0.json').is_file():continue
                way=next(w for w in town['ways'] if w['map'].endswith('/'+stem+'.map'));x,y=town['at'];found=[]
                for a in (-2,-1.5,-1,-.5,0,.5,1,1.5,2):
                    for b in (-2,-1.5,-1,-.5,0,.5,1,1.5,2):
                        if max(abs(a),abs(b))<1:continue
                        u,v=round(x+a*sx),round(y+b*sy);box=np.s_[int(v-hy-4):int(v+hy+5),int(u-hx-4):int(u+hx+5)]
                        if u-hx<45 or v-hy<45 or u+hx>self.width-45 or v+hy>self.height-45 or self.water[box].any():continue
                        if any(abs(u-q['at'][0])<sx-1 and abs(v-q['at'][1])<sy-1 for q in places):continue
                        if any(abs(u-q['at'][0])<hx+q['clear']/3+4 and abs(v-q['at'][1])<hy+q['clear']/3+4 for q in self.said['sites']):continue
                        h=self.heights[box];found.append((float(np.ptp(h))*.6+float((self.road[box]>.3).mean())*160+11*math.hypot(a,b)**1.5,u,v,float(np.median(h))))
                if not found:raise ValueError(('No room beside the town for',stem))
                _,u,v,level=min(found);places.append(dict(town,name=way['name'] if way['name'].startswith(town['name']) else f"{town['name']} {way['name']}",at=[u,v],level=level,ways=[way],of=town['name']))
                self.said['roads'].append([tuple(town['at']),(u,v)])
    def world(self,at):
        """Game units for a spot of the world map."""
        return (at[0]-self.width/2)*PX,(self.height/2-at[1])*PX
    def map(self,x,y):return x/PX+self.width/2,self.height/2-y/PX
    def level(self,at):
        x,y=np.asarray(at[0],'f8'),np.asarray(at[1],'f8')
        i=np.clip(np.floor(x).astype(int),0,self.width-2);j=np.clip(np.floor(y).astype(int),0,self.height-2)
        u=np.clip(x-i,0,1);v=np.clip(y-j,0,1);h=self.heights
        a,b,c,d=h[j,i],h[j,i+1],h[j+1,i],h[j+1,i+1]
        return np.where(u+v<=1,a+(b-a)*u+(c-a)*v,d+(c-d)*(1-u)+(b-d)*(1-v))

def stem(path):
    return path.rsplit('/',1)[-1].rsplit('.',1)[0]

def page(way):
    """The file that holds the level a way leads to, as a pattern. Without a level of its own it is the one the map starts on."""
    level=way['elevation'] if way['elevation']>=0 else '*'
    return f"{stem(way['map'])}-{level}.json"

class Export:
    """One town map, or all of the hand-made roadside places."""
    def __init__(self,campaign,name):
        self.name=name
        stem=EXPORT/campaign/'maps'/name
        self.said=json.loads(stem.with_suffix('.json').read_text(encoding='utf8'))
        if self.said['schema']!='opennv-classic-map-export/v1':raise ValueError('Unknown map export')
        self.raw=np.fromfile(stem.with_suffix('.bin'),'u1')
        self.pictures=EXPORT/campaign/'textures'
    def __getattr__(self,name):
        try:return self.__dict__['said'][name]
        except KeyError as e:raise AttributeError(name) from e
    def array(self,row,columns,kind='<f4'):
        start,count=row
        return self.raw[start:start+count*columns*4].view(kind).reshape(-1,columns)
    def piece(self,index):
        p=self.said['pieces'][index]
        return tuple(self.array(p[k],n,t) for k,n,t in (('points',3,'<f4'),('normals',3,'<f4'),('uvs',2,'<f4'),('tones',4,'<f4'),('order',1,'<i4')))
    def bounds(self,shape):
        """The lowest and highest corner of a shape, about its own middle."""
        lo,hi=np.full(3,np.inf),np.full(3,-np.inf)
        for part in self.shapes[shape]:
            points=self.piece(part['piece'])[0]
            if part['at']:at=np.array(part['at'],'f8').reshape(4,3);points=points@at[:3]+at[3]
            lo,hi=np.minimum(lo,points.min(0)),np.maximum(hi,points.max(0))
        return lo,hi
