import sys
from art import *
# sheet.py out cols file...
out=sys.argv[1]; cols=int(sys.argv[2]); fs=sys.argv[3:]
ims=[(f,(Image.open(f) if os.path.exists(f) else art(f)).convert('RGBA')) for f in fs]
rows=[ims[i:i+cols] for i in range(0,len(ims),cols)]
W=max(sum(i.width+8 for _,i in r) for r in rows); H=sum(max(i.height for _,i in r)+18 for r in rows)
o=Image.new('RGB',(W,H),(90,0,90)); d=ImageDraw.Draw(o); y=0
for r in rows:
    x=0
    for f,i in r:
        d.text((x,y),f,fill=(255,255,0)); o.paste(i,(x,y+14),i); x+=i.width+8
    y+=max(i.height for _,i in r)+18
o.save(out); print(o.size)
