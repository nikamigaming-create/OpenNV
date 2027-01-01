"""What the road signs of the Long Haul say. The boards themselves are the game's own: see boards.py.
"""
import time
time.clock=getattr(time,'clock',time.perf_counter)
import io
from functools import lru_cache
import struct

from PIL import Image,ImageFont
from pyffi.formats.nif import NifFormat as N

from .records import DATA,SELF
from .atlas import REGIONS

FOLDER='FCTheLongHaul'
HAVOK=6.999125                           # game units to one of the physics
MESH=DATA/'meshes'/FOLDER
TEX=DATA/'textures'/FOLDER
LOT_SUBS=('OPEN TIL DUSK','CASH ONLY','PARTS & WATER','NO TRESPASSING',
          'WATCH YOUR STEP','KEEP MOVING','SALVAGE YARD','CHECK TIRES')

def catalog():
    for k,(a,b) in enumerate([('WEST PASS','Freight Yard'),('JEAN','Quarry Road'),
                               ('SPRINGVALE','Motor Pool'),('FAIRFAX','Valley Road')]):
        yield 0x1100+k,'US ROUTE 66',a,b,'mile',0
    from .lots import lots,board,through
    for r in REGIONS:
        for p in lots(r):
            tag='SERVICE ROAD' if through(r,p) else 'NO OUTLET'
            sub_line=LOT_SUBS[(r.number*3+p.number)%len(LOT_SUBS)]
            yield board(r,p),tag,p.title.upper(),sub_line,'west' if through(r,p) else 'quiet',0
    yield 0x1104,'CASH ONLY','TOLL AHEAD','KILL YOUR LIGHTS','war',0
    yield 0x1105,'ROAD OUT','TURN BACK','NO THROUGH TRAFFIC','war',0
    yield 0x1106,'ROAD CREW','SERVICE','PARTS · WATER · BEDS','quiet',0
    yield 0x1107,'BACK ROAD','ROUGH GRADE','WATCH FOR TRUCKS','spur',0
    yield 0x1108,'ROAD RADIO','DISPATCH','PARK FIRST','west',0
    yield 0x1109,'ROAD CLOSED','WASHOUT','FOLLOW DETOUR','war',0
    yield 0x110a,'THRU TRAFFIC','DETOUR','FOLLOW THE BARRELS','spur',-1
    yield 0x110b,'THRU TRAFFIC','DETOUR','FOLLOW THE BARRELS','spur',1
    yield 0x110c,'OLD TRAIL','KEEP RIGHT','DEAD END AHEAD','spur',1
    yield 0x110d,'OLD TRAIL','KEEP LEFT','DEAD END AHEAD','spur',-1
    yield 0x110e,'WHEEL RUTS','CROSSING','KEEP IN LOW GEAR','quiet',2
    yield 0x110f,'HAUL ROAD','STEEP GRADE','SLOW FOR TRAFFIC','spur',2
    yield 0x1411,'UNDERPASS','Lower Beltway','VALLEY ROAD', 'west',2
    yield 0x1412,'WEST LOOP','Lower Beltway','FIVE CORNERS','mile',1
    yield 0x1413,'WEST LOOP','Lower Beltway','FIVE CORNERS','mile',-1
    yield 0x1414,'OLD ROUTE 66','Five Corners','SERVICE & FUEL','mile',2
    yield 0x1415,'NEXT JUNCTION','Valley Road','FAIRFAX & D.C.','west',2
    for r in REGIONS:
        n=0x1200+16*r.number
        serial=f'MILE {r.number*28}'
        for i,d in enumerate((1,-1)):
            yield n+i,'BYPASS',r.town,r.low,'mile',r.side*d
            yield n+2+i,'DEAD END',r.end,'NO OUTLET','spur',r.side*d
            name='WESTBOUND' if d==1 else 'EASTBOUND'
            dest='Mojave' if d==1 else 'D.C.'          # which land is next changes from trip to trip
            yield n+4+i,name,dest,'THRU TRAFFIC','west',2
        yield n+6,serial,r.name,r.high,'mile',0
        yield n+7,'POP. ---',r.town,'LOCAL TRAFFIC','quiet',0
        yield n+8,'DANGER',r.cut,'RAIDER TERRITORY','war',0
        yield n+9,'END OF LINE',r.end,'KEEP ROAD CLEAR','quiet',0
        yield n+10,'FRONTAGE',r.low,'LOCAL SERVICES','mile',0
        yield n+11,'EXPRESS',r.high,'HIGH ROAD','west',0
        yield n+12,'BYPASS',r.town,r.low,'mile',2
        yield n+13,'HIGH ROAD',r.high,'THROUGH ROUTE','west',2

@lru_cache(None)
def font(size):return ImageFont.truetype('C:/Windows/Fonts/arialnb.ttf',size)

def dds(im,name,folder=TEX,*,cutout=False):
    # Populate the complete mip chain for distant oblique text in both eyes.
    stream=bytearray()
    n=0
    while True:
        f=io.BytesIO()
        im.save(f,format='DDS',pixel_format='DXT5' if cutout else 'DXT1')
        stream.extend(f.getvalue()[128 if n else 0:])
        n+=1
        if im.width==1 and im.height==1:break
        im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.LANCZOS)
    for pos,bits in ((8,0x20000),(108,0x400008)):
        struct.pack_into('<I',stream,pos,struct.unpack_from('<I',stream,pos)[0]|bits)
    struct.pack_into('<I',stream,28,n)
    (folder/(name+'.dds')).write_bytes(stream)

PAINT=0x700                                # a sign's own paint is this far from it
DETOUR = range(0x110a, 0x110e)
BLANK_DETOUR = 0x1110
BLANK_NAME = f'FCWroad{BLANK_DETOUR:04x}'


def blank_detour():
    from .boards import GREEN, sheet, with_holes
    dds(with_holes(*sheet(GREEN)), BLANK_NAME)


def definitions():
    """The signs and the paint they wear."""
    from .boards import PLAIN,CREAM,GREEN,records
    signs=paints=b''
    for idx,*_,sort,arrow in catalog():
        name=f'road{idx:04x}'
        assert (TEX/f'FCW{name}.dds').exists()
        sign,paint=records(SELF+idx,SELF+idx+PAINT,'FCW'+name,CREAM if sort in PLAIN else GREEN,FOLDER)
        signs+=sign
        paints+=paint
    if not (TEX/f'{BLANK_NAME}.dds').exists():
        blank_detour()
    sign,paint=records(SELF+BLANK_DETOUR,SELF+BLANK_DETOUR+PAINT,BLANK_NAME,GREEN,FOLDER)
    return signs+sign,paints+paint

def generate():
    from .boards import board
    TEX.mkdir(parents=True,exist_ok=True)
    MESH.mkdir(parents=True,exist_ok=True)
    for i,*words in catalog():dds(board(i,*words)[1],f'FCWroad{i:04x}')
    blank_detour()
    # The boards we once drew and modelled ourselves.
    for old in (*TEX.glob('road????.dds'),*MESH.glob('road????.nif'),TEX/'creosote.dds',MESH/'track.nif',MESH/'joint.nif'):
        old.unlink(missing_ok=True)
    print(len(list(catalog())),'signs on the boards of the game')

if __name__=='__main__':generate()
