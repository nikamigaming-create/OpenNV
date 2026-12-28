"""The Pip-Boy map of an optional world, drawn from the same land, roads and water that are walked on."""
import numpy as np
from PIL import Image,ImageDraw
from ..crosscountry.cartography import Chart
from ..crosscountry.records import sub,P
from ..crosscountry.signs import font,dds
from .ground import CELL,SEA,smooth

def paper(g):
    """Squares keep their shape: the sheet is square, or twice as long one way, and the land sits in its middle."""
    wide,high=2*g.hx,2*g.hy;w,h=(2048,1024) if wide>1.5*high else (1024,2048) if high>1.5*wide else (2048,2048)
    k=max(wide/w,high/h);wide=2*int(np.ceil(k*w/2));high=2*int(np.ceil(k*h/2))
    return Chart(-wide//2,high//2-1,wide//2-1,-high//2,w,h)

def header(g,key):
    c=paper(g)
    return sub('ICON',f'interface\\worldmap\\{key}_1024_no_map.dds')+sub('MNAM',P('<2I4h',c.width//2,c.height//2,c.west,c.north,c.east,c.south))+sub('ONAM',P('<3f',1,0,0))

def draw(g,key,title,data):
    c=paper(g);inset=104/1024
    # The middle of every pixel, in game units, then its place in the terrain grid.
    u=((np.arange(c.width)+.5)/c.width-inset)/(1-2*inset);v=((np.arange(c.height)+.5)/c.height-inset)/(1-2*inset)
    X,Y=np.meshgrid((c.west+u*(c.east-c.west+1))*CELL,(c.north+1-v*(c.north-c.south+1))*CELL);on=(abs(X)<g.hx*CELL)&(abs(Y)<g.hy*CELL)
    fx=np.clip((X-g.x0)/128+1,1,len(g.x)-3);fy=np.clip((Y-g.y0)/128+1,1,len(g.y)-3);i,j=fx.astype(int),fy.astype(int);a,b=fx-i,fy-j
    def look(field):return field[j,i]*(1-a)*(1-b)+field[j,i+1]*a*(1-b)+field[j+1,i]*(1-a)*b+field[j+1,i+1]*a*b
    z=look(g.heights.astype('f4')*8);wet=z<SEA;step=(X[0,1]-X[0,0]);gy,gx=np.gradient(z,step);dry=z[on&~wet];low,high=np.percentile(dry,(2,99.5))
    tone=40+38*np.clip((z-low)/max(1,high-low),0,1)+np.clip(150*(gx-gy),-20,44);line=(high-low)/9;tone+=16*(np.abs(np.gradient(np.floor(z/line))).sum(0)>0)
    tone=np.where(wet,22+8*(((X+Y)//(step*9)).astype(int)%2),tone);edge=np.abs(np.gradient(wet.astype('f4'))).sum(0)>0;tone[edge]=170
    road=look(g.road);thin=1.6*step/70;tone=np.where(road<thin*2.6,10,tone);tone=tone+(235-tone)*smooth(thin*1.5,thin*.8,road)
    tone=np.where(on,tone,14);pic=Image.fromarray(np.clip(tone,4,250).astype('u1'));d=ImageDraw.Draw(pic)
    for n in range(c.west,c.east+2,4):x=c.xy(n*CELL,0)[0];d.line([(x,0),(x,c.height)],44)
    for n in range(c.south,c.north+2,4):y=c.xy(0,n*CELL)[1];d.line([(0,y),(c.width,y)],44)
    p,q=c.xy(-g.hx*CELL,g.hy*CELL);r,s=c.xy(g.hx*CELL,-g.hy*CELL);d.rectangle((p,q,r,s),outline=150,width=4)
    d.text((p+26,s-24),title.upper(),font=font(54),anchor='ls',fill=235,stroke_width=6,stroke_fill=6);folder=data/'textures/interface/worldmap';folder.mkdir(parents=True,exist_ok=True);pic=pic.convert('RGB')
    dds(pic,f'{key}_2048_no_map',folder);dds(pic.resize((c.width//2,c.height//2),Image.Resampling.LANCZOS),f'{key}_1024_no_map',folder)
    return pic
