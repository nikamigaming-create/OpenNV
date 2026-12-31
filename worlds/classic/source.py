"""Read the neutral export. Metres, Y up, the scene turned 30 degrees from the map."""
import json,math,re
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
FRAME=np.array([[1.,0,0],[0,0,-1],[0,1,0]])  # a model's own axes, without the turn of the map

FAR=3                                                # how many plots away from its town a quarter may stand

def place(tile):
    """The middle of a tile in the scene, in metres."""
    x = tile % 200
    return np.array([-x * .8660254, 0., tile // 200 - .5 * (x % 2)])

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
        """The other open-air quarters of each town, which the old game reached by a map change, stand beside it, a short walk away."""
        from .ways import Ways,belonging,on_foot
        ways=Ways(self.campaign);places=self.said['places']
        for place in places:
            for way in place['ways']:way['elevation']=ways.floor(way)[1]
        homes,walked=belonging(places,ways),on_foot(places,ways)
        for town in list(places):
            for floor in homes.get(town['name'],())[1:]:
                if outdoors(self.campaign,floor):self._beside(town,floor,ways)
        for town in list(places):
            for floor in homes.get(town['name'],()):
                if floor not in walked[town['name']] and not outdoors(self.campaign,floor):self._cave(town,floor,ways)
    def _beside(self,town,floor,ways):
        """A place of its own for a floor of a town, a short walk away from it."""
        way=next((w for w in town['ways'] if ways.floor(w)==floor),None) or dict(town['ways'][0],map=ways.paths[floor[0]],elevation=floor[1],name=ways.names[floor])
        at,level=self._plot(town,floor[0]);place=dict(town,name=self._called(town['name'],way['name']),at=list(at),level=level,ways=[way],of=town['name'])
        self.said['places'].append(place);self.said['roads'].append([tuple(town['at']),tuple(at)]);return place
    def _cave(self,town,floor,ways):
        """The mouth of a cave that nobody in the old town could walk to, only be led. It opens towards the town."""
        place=self._beside(town,floor,ways);there,here=(np.array([*self.world(p['at']),0.]) for p in (town,place));way=TURN.T@(there-here);place.update(under=True,opens=[float(way[0]),float(way[2])])
    def _called(self,town,quarter):
        """A name for a quarter that no other place has."""
        name=quarter if quarter.startswith(town) else f'{town} {quarter}';taken={p['name'] for p in self.said['places']}
        return next(n for n in (name,*(f'{name} {k}' for k in range(2,99))) if n not in taken)
    def _plot(self,town,stem,radius=FAR):
        """Keep land districts dry and keep offshore decks in the parent sea."""
        hx,hy=(v/3 for v in self.said['half']);places=self.said['places'];sx,sy=2*hx+7,2*hy+7;x,y=town['at'];found=[]
        offshore = town.get('sea', False)
        near=[n/2 for n in range(-2*radius,2*radius+1)]
        for a in near:
            for b in near:
                if max(abs(a),abs(b))<1:continue
                u,v=round(x+a*sx),round(y+b*sy);box=np.s_[int(v-hy-4):int(v+hy+5),int(u-hx-4):int(u+hx+5)]
                if u-hx<45 or v-hy<45 or u+hx>self.width-45 or v+hy>self.height-45:continue
                if offshore:
                    if not self.water[box].all():continue
                    # A straight link to the parent must not cross the coast.
                    t = np.linspace(0, 1, 1 + math.ceil(max(abs(u - x), abs(v - y))))
                    if not self.water[np.rint(y + (v-y)*t).astype(int), np.rint(x + (u-x)*t).astype(int)].all():
                        continue
                elif self.water[box].any():continue
                if any(abs(u-q['at'][0])<sx-1 and abs(v-q['at'][1])<sy-1 for q in places):continue
                if any(abs(u-q['at'][0])<hx+q['clear']/3+4 and abs(v-q['at'][1])<hy+q['clear']/3+4 for q in self.said['sites']):continue
                if offshore:
                    found.append((math.hypot(a,b),u,v,town['level']))
                else:
                    h=self.heights[box];found.append((float(np.ptp(h))*.6+float((self.road[box]>.3).mean())*160+11*math.hypot(a,b)**1.5,u,v,float(np.median(h))))
        # Dense inland districts can exhaust the original search after
        # reserving all country sites. Preserve every successful placement
        # and try one more ring with the same clearance and coast tests.
        if not found and radius==FAR:return self._plot(town,stem,radius+1)
        if not found:raise ValueError(('No room beside the town for',stem))
        _,u,v,level=min(found);return (u,v),level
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

def outdoors(campaign,floor):
    """Whether an exported floor lies under the open sky. The page says so in its first words."""
    path=EXPORT/campaign/'maps'/f'{floor[0]}-{floor[1]}.json'
    if not path.is_file():return False
    with path.open(encoding='utf8') as f:said=re.search(r'"outdoors":\s*(true|false)',f.read(2000))
    return said[1]=='true'

def page(way):
    """The file that holds the level a way leads to, as a pattern. Without a level of its own it is the one the map starts on."""
    level=way['elevation'] if way['elevation']>=0 else '*'
    return f"{stem(way['map'])}-{level}.json"

def beside(tile):
    """The six tiles round a tile."""
    down=-200 if tile%2 else 200;return tile+1,tile-1,tile+200,tile-200,tile+1+down,tile-1+down

BIG=0x800                                            # what the old map says of a creature that takes up the tiles beside it as well

class Export:
    """One town map, or all of the hand-made roadside places."""
    def __init__(self,campaign,name):
        self.name=name
        stem=EXPORT/campaign/'maps'/name
        self.said=json.loads(stem.with_suffix('.json').read_text(encoding='utf8'))
        if self.said['schema']!='opennv-classic-map-export/v1':raise ValueError('Unknown map export')
        self.raw=np.fromfile(stem.with_suffix('.bin'),'u1')
        self.pictures=EXPORT/campaign/'textures'
        # A big creature stands on open ground too, but the old game counts it as taken.
        if 'walkable' in self.said:self.said['walkable']=sorted({*self.said['walkable'],*(t for o in self.said['objects'] if o['type']==1 and o['flags']&BIG and o['tile']>=0 for t in (o['tile'],*beside(o['tile'])))})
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
