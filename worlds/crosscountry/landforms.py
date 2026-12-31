"""Seeded erosion fields and vegetation bands for eight landscape surveys.

The fields stay fixed for a district. The surveyor blends them into road
shoulders before the cell compiler quantizes the result to LAND heights.
"""
import numpy as np
from .records import rec,sub,SELF
from PIL import Image

# The engine caches grass by XY between worldspaces. Our LTEX records use
# the local soil material but no automatic GNAM. Keep roads and porches
# clear. Native plants are placed on the finished LAND in verges.py.
FOLIAGE=(0xa795a,0x61eae,0x63a8d,0x357be,0x1695b7,0x103ffa,0x4316d,0x112815)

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

def thick(r,shape):
    """Where plants stand close together: 1 inside a thicket, 0 on the open ground between."""
    cloud=bands(shape,523*r.seed+19)
    return np.clip(.3+2.3*cloud(3300,3900)+1.2*cloud(1250,1400),0,1)

def swell(r,shape,shoulder):
    """Long low waves of the ground, that lead no straight line along with the road."""
    cloud=bands(shape,151*r.seed+31)
    return (90,60,60,330,60,250,60,230)[r.number-1]*(cloud(6300,5200)+.4*cloud(2300,2600))*fade((shoulder-250)/2400)

def stony(r,shape):
    """Where rock comes to the surface: in fields, with open ground between them. Above 0 there is some."""
    cloud=bands(shape,389*r.seed+61)
    return 1.5*cloud(7400,9100)+1.1*cloud(2300,2700)-(.34,.26,.2,.75,.5,.6,.3,.55)[r.number-1]

def escarpment(r,x,y,shoulder):
    n=r.number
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
    run=climate(11200,6800)
    cuts=climate(5670,3190)
    shelf=np.clip(1.+.66*run+.34*cuts-.15*a,.5,1.95)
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
        hollows=fade(.54+.61*run-.33*cuts)
        crest=.14+.53*erosion+.36*(1-seams)+.22*hollows+.025*c
        base=fade(shoulder/np.clip(6940+2210*cuts-2210*run,4880,10340))
    else:         # subdued cuts before the city
        # Rain has cut gullies into them since nothing grows there.
        crest=.22+.79*erosion+.09*c-.24*np.exp(-(np.sin(x/3300+1.7*b+y/2900+a)/.3)**2)
        base=fade(shoulder/6300.)
    height=r.peak*base*np.clip(crest+.031*d,.06,1.39)
    # Cover is a separate, much smaller pattern so bushes don't map out
    # identical contour lines around every peak. Leave open rock at altitude.
    fringe=fade((shoulder+355)/440)*fade((3940-shoulder)/2050)
    wet=(.12,.16,.21,.49,.52,.42,.45,.27)[n-1]
    patches=fade(wet+.78*cloud(1190,1750)+.46*d-.17*c)
    green=fringe*patches
    return height,erosion,green

BRUSH=tuple(SELF+0x1700+i for i in range(8))

def soils(files):
    found={i:(src,dict(fields)) for src in files for i,fields in src.named(b'LTEX') if i in FOLIAGE}
    data=bytearray()
    for n,(old,new) in enumerate(zip(FOLIAGE,BRUSH,strict=True),1):
        src,d=found[old]
        body=sub('EDID',f'FCWGround{n}')+sub('TNAM',src.form(d[b'TNAM']))
        data+=rec('LTEX',new,body+sub('HNAM',d[b'HNAM'])+sub('SNAM',d[b'SNAM']))
    return bytes(data)
