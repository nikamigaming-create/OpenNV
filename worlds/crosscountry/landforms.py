"""Seeded erosion fields and vegetation bands for eight landscape surveys.

The fields stay fixed for a district. The surveyor blends them into road
shoulders before the cell compiler quantizes the result to LAND heights.
"""
import numpy as np
from PIL import Image

# The engine keeps its grass by x and y. Who goes straight from one outdoor world to the same place of another one still sees the
# grass of the first there; after a room inside it is gone. Our tunnels come out far from where they went in, so the lands may
# have grass of their own (countries.py). A new door from outdoors to outdoors has to lead at least 20,000 units away.

# The plant cover of each stretch of the long road in one piece. The stretches themselves have lands (countries.py).
FOLIAGE=(0xa795a,0x61eae,0x63a8d,0x357be,0x1695b7,0x103ffa,0x4316d,0x112815)
BRUSH=FOLIAGE

TOOTH=96                                        # a point of the land that stands so far over all its neighbours is no hill

def fade(s):
    s=np.clip(s,0.,1.)
    return s*s*(3.-2.*s)

def bands(shape,seed):
    rows,cols=shape
    rng=np.random.default_rng(seed)
    def cloud(width,depth=None):
        buf=rng.normal(0,.435,(int(rows*128/(depth or width))+2,int(cols*128/width)+2))
        return np.asarray(Image.fromarray(buf.astype('f')).resize((cols,rows),Image.Resampling.BICUBIC))
    return cloud

def mottling(r,shape):
    # Mineral seams, road dust and close granules at independent scales.
    # Carry the exact same fields through to the distant-land diffuse map.
    cloud=bands(shape,607*r.seed+1223)
    wet=cloud(3410,4210)
    dust=cloud(1130,1740)
    veins=cloud(410,658)
    grit=cloud(174,209)
    patch=np.clip(.22*wet+.219*dust+.164*veins+.087*grit,-.33,.33)
    relief=.064*wet+.067*veins+.085*grit-.034*dust
    return patch,relief

def rough(r,shape):
    """The small unevenness of open ground, between -1 and 1 or so, without any rhythm in it."""
    cloud=bands(shape,911*r.seed+77)
    return cloud(1900,1500)+.62*cloud(820,960)+.4*cloud(410,370)

# How long the rain has run over each stretch: deep in the red canyons and the coal hills, little on the plains.
RAIN=(1.25,1.7,1.5,.45,1.1,.6,1.5,.8)
ROUNDS=5

def rained(r,land,shoulder):
    """How far the rain has cut into the land. Water runs down the steepest way and gathers; where much of it runs fast, it digs.

    The river law of Braun and Willett (2013): solved from the foot upwards, so that it holds for any span of time.
    """
    first=land[::2,::2];h=first.copy();rows,cols=h.shape;free=shoulder[::2,::2]>200
    free[[0,-1]]=False;free[:,[0,-1]]=False
    ways=[(a,b) for a in (-1,0,1) for b in (-1,0,1) if a or b];far=[256*np.hypot(a,b) for a,b in ways]
    number=np.arange(rows*cols).reshape(rows,cols)
    rng=np.random.default_rng(r.seed*131+5);cloud=bands(h.shape,r.seed*17+3)
    for _ in range(ROUNDS):
        # No slope is so even that all its water runs straight down side by side.
        lie=h+free*(26*cloud(900)+14*cloud(420))
        drop=np.stack([(lie-np.roll(lie,(-a,-b),(0,1)))/d*rng.uniform(.6,1.4,h.shape) for (a,b),d in zip(ways,far)])
        way=drop.argmax(0);falls=drop.max(0)>0
        to=np.where(falls&free,number+np.array([a*cols+b for a,b in ways])[way],number).ravel().tolist()
        apart=np.array(far)[way].ravel()
        order=np.argsort(lie,axis=None).tolist();water=[1.]*len(to)
        for i in reversed(order):
            j=to[i]
            if j!=i:water[j]+=water[i]
        dig=(RAIN[r.number-1]*26*np.sqrt(water)/apart).tolist();level=h.ravel().tolist()
        for i in order:
            j=to[i]
            if level[j]<level[i]:level[i]=(level[i]+dig[i]*level[j])/(1+dig[i])
        h=np.array(level).reshape(rows,cols)
        # Loose earth slides until it lies.
        h=np.where(free,h+.12*(np.roll(h,1,0)+np.roll(h,-1,0)+np.roll(h,1,1)+np.roll(h,-1,1)-4*h),h)
    cut=np.minimum(0,h-first)
    y,x=np.arange(land.shape[0])/2,np.arange(land.shape[1])/2
    v,u=np.minimum(y.astype(int),rows-2),np.minimum(x.astype(int),cols-2);q,p=np.minimum(y-v,1)[:,None],np.minimum(x-u,1)[None]
    fine=(cut[v][:,u]*(1-p)+cut[v][:,u+1]*p)*(1-q)+(cut[v+1][:,u]*(1-p)+cut[v+1][:,u+1]*p)*q
    return fine*fade((shoulder-250)/1700)

def worn(land,free):
    """Where two steep walls meet, single points are left standing like teeth. Takes them down, and fills the single holes.

    Only what differs from most of what lies round it is touched, so the edge of a cliff stays as sharp as it is.
    """
    round_it=[(a,b) for a in (-1,0,1) for b in (-1,0,1) if a or b]
    for _ in range(6):
        middle=np.median(np.stack([np.roll(land,step,(0,1)) for step in round_it]),0)
        tooth=(np.abs(land-middle)>TOOTH)&free
        tooth[[0,-1]]=tooth[:,[0,-1]]=False
        land[tooth]=(.25*land+.75*middle)[tooth]


STEEP=.85                                      # a slope along one of the two ways of the grid: 40 degrees, and 50 across it
CLIFF=1.05                                      # a mountain or a canyon side: steeper than that the ground shows its picture drawn out
RIM=1.45                                        # the side of a crater, which is fresh
CARRIES=4                                       # the cliff under a yard
WALL=6.5                                        # and a gorge. The game keeps a step of at most 1016 between two points of the land

def settled(land,free,steepest):
    """Lets every slope slide down until it is no steeper than it may be there. What is taken off above comes to rest at its foot.

    The engine draws the picture of the ground out from top to bottom on a wall. Where one is wanted, rock stands before it (cliffs.py).
    """
    gives=free.astype('f4')
    most=128*steepest.astype('f4')
    pairs=[(upper,lower,np.maximum(most[upper],most[lower])) for upper,lower in ((np.s_[:-1],np.s_[1:]),(np.s_[:,:-1],np.s_[:,1:]))]
    lies=land.astype('f4')
    for _ in range(260):
        for upper,lower,limit in pairs:
            fall=lies[upper]-lies[lower]
            slides=.25*(fall-np.clip(fall,-limit,limit))
            # What may not move takes nothing off, but something can come to rest at it.
            down=np.maximum(slides,0)*gives[upper]
            up=np.maximum(-slides,0)*gives[lower]
            lies[upper]+=(up-down)*gives[upper]
            lies[lower]+=(down-up)*gives[lower]
    land+=np.where(free,lies-land,0)


def swell(r,shape,shoulder):
    """Long low waves of the ground, that lead no straight line along with the road."""
    cloud=bands(shape,151*r.seed+31)
    return (90,60,60,330,60,250,60,230)[r.number-1]*(cloud(6300,5200)+.4*cloud(2300,2600))*fade((shoulder-250)/2400)

# What the land does beside the road: (where its foot is, how far it takes to rise, how high it gets against the peaks of the
# stretch). A fall goes down instead: the road runs along an edge, and one looks out over what lies below.
LIE=dict(
 plain=(9000,9000,.3),                          # open country, with hills only far out
 basin=(4800,7000,.8),                          # a wide hollow with a rim
 hill=(0,6260,1.),                              # what rises from the shoulder on
 wall=(-60,1900,.62),                           # a cliff close beside the road
 fall=(350,3600,None))
# How deep a fall goes, stretch by stretch. In the two river countries there is water at the foot of it.
DEPTH=(900,1500,1300,900,1150,900,1550,700)
# The story of each stretch in rooms, west to east: where along it from 1 to -1, and how the land lies there on the far side of
# the main road, between the two roads, and beyond the low road. Each room opens into the next one.
ROOMS=(
 # Sandy Valley: out of the hills onto a dry lake, past the town, through the Narrows, and out into the next basin.
 ((1.,'hill','hill','hill'),(.74,'basin','hill','wall'),(.5,'plain','plain','hill'),(.2,'plain','hill','hill'),(-.16,'hill','hill','plain'),
  (-.42,'wall','wall','hill'),(-.6,'fall','basin','basin'),(-.86,'plain','basin','hill')),
 # The Colorado: the road hangs on the rim of the canyon, goes over it, and climbs out between red walls.
 ((1.,'wall','hill','hill'),(.76,'wall','wall','hill'),(.52,'fall','hill','hill'),(.3,'fall','basin','hill'),(.0,'hill','hill','hill'),
  (-.3,'fall','hill','wall'),(-.58,'wall','wall','fall'),(-.84,'fall','hill','hill')),
 # The High Desert: mesas far out on the flat, then the cut through one of them.
 ((1.,'hill','hill','basin'),(.72,'plain','plain','basin'),(.46,'plain','basin','wall'),(.1,'hill','hill','hill'),(-.22,'basin','wall','fall'),
  (-.5,'plain','plain','plain'),(-.72,'wall','wall','hill'),(-.92,'fall','hill','basin')),
 # The High Plains: nothing for miles, and then the edge where the plains end.
 ((1.,'basin','plain','plain'),(.7,'plain','plain','plain'),(.3,'plain','plain','basin'),(.0,'plain','hill','plain'),(-.34,'plain','plain','plain'),
  (-.62,'fall','plain','plain'),(-.86,'fall','basin','plain')),
 # The Ozarks: hollow after hollow, close woods, and now and then a look out over them.
 ((1.,'hill','hill','wall'),(.8,'wall','hill','fall'),(.58,'hill','basin','hill'),(.36,'fall','hill','hill'),(.06,'hill','hill','hill'),
  (-.28,'basin','hill','hill'),(-.5,'wall','wall','hill'),(-.7,'fall','basin','hill'),(-.9,'hill','wall','fall')),
 # The Great Rivers: a road on a levee, with the flood on one side, on the other, and at last on both.
 ((1.,'basin','plain','hill'),(.72,'fall','plain','plain'),(.42,'fall','basin','plain'),(.14,'hill','hill','basin'),(-.18,'plain','plain','plain'),
  (-.44,'hill','basin','fall'),(-.74,'fall','fall','plain'),(-.95,'basin','plain','hill')),
 # Coal Country: up a narrow hollow, along the shelf over the great pit, and over the back of the ridge.
 ((1.,'hill','wall','hill'),(.76,'wall','wall','wall'),(.5,'fall','hill','wall'),(.3,'fall','wall','hill'),(.06,'hill','hill','hill'),
  (-.28,'wall','hill','hill'),(-.54,'fall','fall','hill'),(-.72,'fall','hill','hill'),(-.9,'wall','wall','hill')),
 # Capital Fringe: old suburbs on open ground, one cut, and then the city on the sky.
 ((1.,'hill','hill','basin'),(.74,'basin','plain','plain'),(.5,'plain','plain','hill'),(.34,'wall','wall','hill'),(.0,'plain','hill','hill'),
  (-.3,'hill','hill','plain'),(-.56,'plain','basin','plain'),(-.84,'plain','plain','basin')),
)

def lie(r,x,y,main,alt,low):
    """Foot, run and height of the land at every point, and how much of it is a fall."""
    rooms=ROOMS[r.number-1]
    at=np.array([-place for place,*_ in rooms])*r.fork                 # np.interp wants them rising
    side=r.side
    # Nobody sees where a room ends: the line between two of them wanders.
    cloud=bands((y.shape[0],x.shape[1]),r.seed*211+5)
    wander=8200*cloud(8600,7800)+2600*cloud(3100,2700)
    along=-y+wander
    u=x*side
    inner,outer=np.minimum(main*side,alt*side),np.maximum(main*side,alt*side)
    zone=np.where(u<(inner+outer)/2,0,np.where(u<low*side,1,2))
    shape=[np.zeros(along.shape,dtype='f') for _ in range(4)]
    for k in range(3):
        here=zone==k
        for field,value in zip(shape,zip(*((foot,run,1. if tall is None else tall,float(tall is None)) for foot,run,tall in (LIE[room[1+k]] for room in rooms)))):
            # Smooth from room to room, so that a wall ends in a slope and not in a corner.
            place=np.interp(along[here],at,np.arange(len(at)))
            step=np.minimum(place.astype(int),len(at)-2)
            value=np.array(value)
            field[here]=value[step]+(value[step+1]-value[step])*fade((place-step-.12)/.76)
    return shape

def escarpment(r,x,y,shoulder,main,alt,low):
    n=r.number
    foot,run,tall,fall=lie(r,x,y,main,alt,low)
    shoulder,near=(shoulder-foot)*6260/run,shoulder
    cloud=bands(shoulder.shape,773*r.seed+1068)
    # Unequal bands keep nearby gullies from looking like copies. The
    # The mountain country drains across the road. The plains open outward.
    a=cloud(9000,12800)
    b=cloud(4700,6700)
    c=cloud(1600,3100)
    d=cloud(625,915)
    slope=.58*a+.32*b+.16*c
    erosion=np.clip(.57+slope,0.,1.)
    # The shelf edge follows drainage. Never extrude a constant height
    # cross-section along the road or change a single road or lot sample.
    climate=bands(shoulder.shape,r.seed*41+299)
    long=climate(11200,6800)
    cuts=climate(5670,3190)
    shelf=np.clip(1.+.66*long+.34*cuts-.15*a,.5,1.95)
    base=fade(shoulder/(6260.*shelf))
    if n==1:      # desert ranges with broad sandy fans
        crest=.21+1.10*erosion+.09*c
    elif n==2:    # incised sandstone with two harder strata
        crest=.14+.47*erosion+.285*fade((erosion-.25)*4)+.185*fade((erosion-.63)*5)
        base=fade(shoulder/(5230.*shelf))
    elif n==3:    # mesa cap rock
        height=.28+.094*b+.047*c+.49*erosion
        crest=.095+.55*height+.465*fade((height-.49)*5)
        base=fade(shoulder/(5180.*shelf))**1.24
    elif n==4:    # long sight lines over short grass
        crest=.19+.68*erosion
        base=fade(shoulder/7600.)
    elif n==5:    # wooded hollows and rounded knobs
        # Knobs in no order: the ridges between them bend, end and have gaps to look through.
        crest=.14+.9*erosion+.34*(1-np.abs(np.sin(x/2260+2.4*a+1.3*b+y/6900)))*fade(.62+1.1*b-.5*c)
    elif n==6:    # low, broad floodplain
        crest=.14+.73*erosion+.11*b
        base=fade(shoulder/7400.)
    elif n==7:    # parallel outcrops and transverse hollows
        seams=np.sin(x/4110+y/3480+a+.35*b)**2
        hollows=fade(.54+.61*long-.33*cuts)
        crest=.14+.53*erosion+.36*(1-seams)+.22*hollows+.025*c
        base=fade(shoulder/np.clip(6940+2210*cuts-2210*long,4880,10340))
    else:         # subdued cuts before the city
        # Rain has cut gullies into them since nothing grows there.
        crest=.22+.79*erosion+.09*c-.24*np.exp(-(np.sin(x/3300+1.7*b+y/2900+a)/.3)**2)
        base=fade(shoulder/6300.)
    height=r.peak*tall*base*np.clip(crest+.031*d,.06,1.39)
    # Down there the land goes on: swells, dry channels, and hills that stand alone.
    lone=fade((a*.7+b*.9+.25*c-.42)*3.4)*fade((shoulder-5200)/2600)
    height=height*(1-fall)-fall*DEPTH[n-1]*base*(.8+.3*erosion+.16*b-(.75 if n not in (2,6) else .45)*lone)
    open_=np.clip(1.15-tall,0,1)*(1-fall)*fade((near-3800)/3000)
    height+=open_*(r.peak*.16+190)*lone
    # Cover is a separate, much smaller pattern so bushes don't map out
    # identical contour lines around every peak. Leave open rock at altitude.
    fringe=fade((near+355)/440)*fade((3940-near)/2050)
    wet=(.12,.16,.21,.49,.52,.42,.45,.27)[n-1]
    patches=fade(wet+.78*cloud(1190,1750)+.46*d-.17*c)
    green=fringe*patches
    return height,erosion,green

def soils(files):
    from .countries import soils as ground
    return ground(files)
