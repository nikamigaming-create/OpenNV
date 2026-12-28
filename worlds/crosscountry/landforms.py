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
    shelf=np.clip(1.+.32*run+.135*cuts-.09*a,.72,1.43)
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
        crest=.14+.9*erosion+.34*(1-np.abs(np.sin(x/1880+a+y/5390)))
    elif n==6:    # low, broad floodplain
        crest=.14+.73*erosion+.11*b
        base=fade(shoulder/7400.)
    elif n==7:    # parallel outcrops and transverse hollows
        seams=np.sin(x/4110+y/3480+a+.35*b)**2
        hollows=fade(.54+.61*run-.33*cuts)
        crest=.14+.53*erosion+.36*(1-seams)+.22*hollows+.025*c
        base=fade(shoulder/np.clip(6940+2210*cuts-2210*run,4880,10340))
    else:         # subdued cuts before the city
        crest=.22+.79*erosion+.09*c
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
