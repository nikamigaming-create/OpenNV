"""A compact reference for the actual module choices in Filthy Casuals."""
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image,ImageDraw
from .installer import BASE,CONFIG,NAME,config
from .campaign import PAPER,GOLD,NIGHT,EMBER,PETROL,spark,italic,face,OUT

SECTIONS=(
 ('Make it fit',(
    (23,'Seated height','Raise the view and hands together.'),
    (24,'Grip pressure','Tune the squeeze and release points.'),
    (25,'Stick response','Control when a walk becomes a run.'),
    (7,'Articulated fingers','Curl fingers with grip and touch.'),
    (8,'FILTHY tab','Use the wrist or full Pip-Boy.'),
    (9,'Saved controls','Switch between controller profiles.'),
    (10,'HUD & dialogue','Keep choices beside the speaker.'))),
 ('Gear up',(
    (3,'Weapon wheel','Touch a weapon to draw it.'),
    (4,'Aid wheel','Take food, medicine or a drink in hand.'),
    (5,'Mouth gestures','Eat or drink from the aid wheel.'),
    (6,'Holsters','Preview a draw and save your slots.'),
    (11,'Auto reload','Choose automatic or hands-on reloads.'),
    (12,'Reload tutorials','Learn the manual steps for each gun.'),
    (0,'Wrist light','Point the beam with your hand.'))),
 ('Take a break',(
    (1,'Empty bottles','Keep the glass when you finish a drink.'),
    (2,'Saloon recipes','Make six supplies at a workbench.'),
    (15,'Saloon pool','Play a rack at the Prospector.'),
    (14,'Eyebot camera','Frame, record and watch your clips.'))),
 ('Put down roots',(
    (19,'Settlement builder','Place buildings where you point.'),
    (20,'Free build & plans','Lay out a town without paying for parts.'),
    (21,'Recruitment','Hire guards and post them on watch.'),
    (22,'Field Kit','Direct troops with markers and orders.'))),
 ('Get moving',(
    (16,'Ground driving','Steer supported cars with both hands.'),
    (17,'Vertibird flight','Pilot from a working cockpit.'),
    (18,'Riding','Saddle up or try to tame a wild mount.'))),
 ('Find your feet',(
    (13,'Controls book','Open the illustrated guide in your hands.'),
    (26,'Player manual','Keep a printable copy nearby.'),
    (27,'Support logger','Record a local log for troubleshooting.'))),
)
def manifest():
    with ZipFile(BASE) as z:
        source=z.read(CONFIG)
    options=[p.get('name') for p in ET.fromstring(source).findall('.//plugin')]
    ids=sorted(i for _,section in SECTIONS for i,_,_ in section)
    if ids!=list(range(len(options))):raise ValueError('The module list changed')
    actual=[p.get('name') for p in ET.fromstring(config(source,True)).findall('.//plugin')]
    if sorted(actual)!=sorted(options+[NAME]):raise ValueError('Check The Long Haul checkbox')
    return actual

def handbill():
    options=manifest()
    w,h=1800,2250
    c=Image.new('RGB',(w,h),NIGHT)
    d=ImageDraw.Draw(c)
    def text(x,y,string,size,bold=False,color=PAPER,anchor='lm',limit=None):
        font=face('arialnb' if bold else 'arial',size)
        width=font.getlength(string)
        if limit and width>limit:raise ValueError((string,width,limit))
        d.text((x,y),string,anchor=anchor,font=font,fill=color)
    for delta in (18,27):d.rounded_rectangle((delta,delta,w-delta,h-delta),24,outline=PETROL,width=3)
    for x in (108,1692):
        spark(d,x,98,26,GOLD)
        spark(d,x,216,15,EMBER)
    italic(c,'TALE OF TWO REALITIES    /    1.2             VR PLAYTEST',(900,99),31,GOLD,0,'center','arialnb',gap=6)
    for offset,color in ((13,EMBER),(0,PAPER)):
        italic(c,'FILTHY CASUALS',(900-offset*.62,273+offset),189,color,.17,'center',width=1410,gap=5)
    italic(c,f'PICK FROM {len(options)} INSTALLER OPTIONS',(900,456),41,GOLD,.1,'center',gap=3)
    for x in (92,1334):d.line((x,455,x+374,455),PETROL,4)
    d.line((900,548,900,1685),PETROL,3)
    for k,(title,entries) in enumerate(SECTIONS):
        left=93+(k%2)*846
        y=[557,1070,1410][k//2]
        d.polygon([(left,y-20),(left+27,y-20),(left+14,y+20),(left-13,y+20)],EMBER)
        italic(c,title.upper(),(left+45,y),47,GOLD,.14,gap=1)
        y+=75
        for _,name,desc in entries:
            text(left,y,name,33,True,PAPER,limit=255)
            text(left+274,y,desc,25,False,'#cfdbd0',limit=495)
            y+=56
    d.rounded_rectangle((80,1718,1720,1990),12,fill=PETROL)
    d.rectangle((80,1718,97,1990),fill=EMBER)
    italic(c,'THE LONG HAUL',(135,1825),81,GOLD,.14)
    italic(c,'OPTIONAL ADVENTURE',(144,1932),25,PAPER,0,'left','arialnb',gap=3)
    for n,s in enumerate(['Walk or drive between Vegas and D.C. through eight regions.',
                          'Roads change between trips. Take jobs, loot dead ends and',
                          'keep the car running. You can still take the usual train.']):
        text(628,1795+n*57,s,34,limit=1066)
    text(900,2074,'Start with a working TTR 1.2 setup. Select your modules in Mod Organizer 2.',39,True,PAPER,'mm',1630)
    text(900,2141,'Cars, flight, pool, settlement and troop features need separate mods. Check each option before installing.',28,False,'#c8d6d1','mm',1630)
    rng=np.random.default_rng(1719)
    art=np.array(c)
    art[:488][rng.random((488,w))<.006]=[10,30,32]
    art=np.clip(art.astype(np.int16)+rng.integers(-3,4,(h,w,1),dtype=np.int16),0,255).astype('uint8')
    Image.fromarray(art).save(OUT/'Filthy-Casuals-Lineup.png',optimize=True)
    print('Reviewed options',len(options))

if __name__=='__main__':handbill()
