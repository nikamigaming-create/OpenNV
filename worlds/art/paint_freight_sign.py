"""Paint the original Sandy Valley Freight lane sign; no retail image bytes."""
from pathlib import Path
import os, random
from PIL import Image,ImageDraw,ImageFont,ImageFilter
root=Path(__file__).resolve().parents[2]
p=root/"local/worlds/work/art/Data/textures/shatteredamerica"
p.mkdir(parents=True,exist_ok=True)
N=(1024,512)
r=random.Random(178)
im=Image.new("RGB",N,(56,70,61));d=ImageDraw.Draw(im)
for i in range(60000):
    x=r.randrange(N[0]);y=r.randrange(N[1]);v=r.randrange(-15,17)
    d.point((x,y),fill=(max(0,56+v),max(0,70+v),max(0,61+v)))
d.rounded_rectangle((25,26,999,485),radius=48,outline=(196,177,141),width=10)
d.line((104,285,902,285),fill=(190,168,131),width=3)
fontroot=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
def bold(size):return ImageFont.truetype(str(fontroot/'arialbd.ttf'),size)
d.text((510,104),"SANDY VALLEY",fill=(216,193,151),font=bold(87),anchor="mm",stroke_width=0)
d.text((513,209),"FREIGHT",fill=(214,193,146),font=bold(91),anchor="mm")
d.text((454,355),"SERVICE ROAD",fill=(212,189,146),font=bold(45),anchor="mm")
d.polygon([(778,330),(881,330),(881,301),(948,354),(881,407),(881,378),(778,378)],fill=(216,191,142))
for x in (61,961):
    for y in (61,448):d.ellipse((x-8,y-8,x+8,y+8),fill=(106,94,76),outline=(47,45,39),width=4)
for _ in range(260):
    x=r.randrange(35,984);y=r.randrange(36,480)
    d.line((x,y,x+r.randrange(1,11),y+r.choice((-1,0,0,1))),fill=r.choice([(115,105,77),(94,84,68),(71,70,54)]),width=1)
im.save(p/'freight_lane.dds',pixel_format='DXT1')
Image.new('RGB',N,(128,128,255)).save(p/'freight_lane_n.dds',pixel_format='DXT1')
im.save(root/'local/worlds/work/art/Freight_Lane_Paint.png')
print(p)
