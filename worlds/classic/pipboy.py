"""What the Wrist-Boy's old pages read: the places of a world, and an automap of each town from its own tiles."""
import numpy as np
from .source import EXPORT,Export
# The day each story opens on, for the page's calendar.
OPENS={'fallout-1':(2161,12,5),'fallout-2':(2241,7,25)}

def tiles(x):
    """200 by 200 tiles as the old automap had them: 1 scenery, 2 wall, 3 door."""
    out=np.zeros(40000,'u1')
    for o in x.objects:
        t=o['tile']
        if not 0<=t<40000 or o['art'].endswith(('block.frm','scrblk.frm')):continue
        out[t]=max(out[t],3 if o['door'] else 2 if o['type']==3 else 1 if o['type']==2 else 0)
    return out

def write(land,key,title,data):
    folder=data/'NVSE/Plugins/FilthyClassic';folder.mkdir(parents=True,exist_ok=True);maps=EXPORT/land.campaign/'maps';m=land.said['middle']
    out=['fc-classic 1','title '+title,'opens %d %d %d'%OPENS[land.campaign],'middle %r %r'%(float(m[0]),float(m[2])),'half %r %r'%tuple(70.*v for v in land.said['half'])]
    for n,place in enumerate(land.said['places']):
        if place['under'] or not place['ways']:continue
        stem=place['ways'][0]['map'].split('/')[-1].split('.')[0];files=sorted(maps.glob(stem+'-*.json'))
        if not files:continue
        name=f'{key}-{n:02}.map';(folder/name).write_bytes(tiles(Export(land.campaign,files[0].stem)).tobytes());wx,wy=land.world(place['at']);out.append(f"place {wx:.1f} {wy:.1f} {name} {place['name']}")
    (folder/(key+'.txt')).write_text('\n'.join(out)+'\n',encoding='ascii',errors='replace');return len(out)-5
