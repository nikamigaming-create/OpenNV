"""mappic.py <game> <map> <level> [roof]: a town of the owned game as its own screen drew it, to look at beside our models. Stays in out/maps."""
import sys,struct;sys.path.insert(0,'D:/code/OpenNV/local/bench/cast');sys.dont_write_bytecode=True;sys.stdout.reconfigure(encoding='utf8')
import dat,maps,numpy as np
from collections import Counter
game,name,level=sys.argv[1],sys.argv[2],int(sys.argv[3]);roof='roof' in sys.argv;g=maps.Game(game);raw=dat.read(game,f'maps\\{name}.map');objs,_=maps.objects(g,raw)
pal=np.frombuffer(dat.read(game,'color.pal')[:768],np.uint8).reshape(256,3).astype(np.uint16);pal=np.clip(pal*4,0,255).astype(np.uint8)
KIND=('items','critters','scenery','walls','tiles','misc');lists={k:maps.lst(game,f'art\\{k}\\{k}.lst') for k in KIND};cache={}
def art(k,i,rot=0,frame=0):
    key=(k,i,rot)
    if key not in cache:
        try:
            d=dat.read(game,f'art\\{KIND[k]}\\{lists[KIND[k]][i]}');dx,dy=struct.unpack_from('>h',d,10+2*rot)[0],struct.unpack_from('>h',d,22+2*rot)[0];o=62+struct.unpack_from('>I',d,34+4*rot)[0];w,h=struct.unpack_from('>HH',d,o);fx,fy=struct.unpack_from('>hh',d,o+8);cache[key]=(np.frombuffer(d,np.uint8,w*h,o+12).reshape(h,w),dx,dy)
        except Exception as e:cache[key]=None
    return cache[key]
W,H=48*100+32*100+400,12*100+24*100+700;ox,oy=200,1200+300;im=np.zeros((H,W,3),np.uint8)
def put(a,x,y):
    h,w=a.shape;x0,y0=max(0,x),max(0,y);x1,y1=min(W,x+w),min(H,y+h)
    if x1<=x0 or y1<=y0:return
    s=a[y0-y:y1-y,x0-x:x1-x];m=s>0;im[y0:y1,x0:x1][m]=pal[s[m]]
head=struct.unpack_from('>I16s9i',raw,0);local,world,flags=head[5],head[9],head[7];p=236+4*(max(0,local)+max(0,world));tiles=None
for e,b in enumerate((2,4,8)):
    if not flags&b:
        if e==level:tiles=np.frombuffer(raw,'>u4',10000,p)
        p+=40000
def floor(shift,lift):
    for s in range(10000):
        t=int(tiles[s])>>shift&0xfff
        if t<=1:continue
        a=art(4,t)
        if a:c,r=99-s%100,s//100;put(a[0],ox+48*c+32*r-16,oy-12*c+24*r-2-lift)
floor(0,0);seen=Counter();box=[]
for flat in (True,False):
    for o in sorted((o for o in objs if o['level']==level and o['tile']>=0),key=lambda o:o['tile']):
        k=o['fid']>>24&15
        if k not in (0,2,3) or o['flags']&1 or bool(o['flags']&8)!=flat:continue
        a=art(k,o['fid']&0xfff,o['rot'])
        if not a or lists[KIND[k]][o['fid']&0xfff]=='block.frm':continue
        q,r=199-o['tile']%200,o['tile']//200;x=ox+48*(q//2)+(32 if q&1 else 0)+16*r;y=oy-12*(q//2)+12*r;i,dx,dy=a;h,w=i.shape;put(i,x+16+dx-w//2,y+8+dy-h+1);seen[KIND[k]+'/'+lists[KIND[k]][o['fid']&0xfff]]+=1;box.append((x,y))
if roof:floor(16,96)
ys,xs=np.where(im.any(2));im=im[ys.min():ys.max()+1,xs.min():xs.max()+1];out=f'out/maps/{name}_{level}.ppm';open(out,'wb').write(b'P6 %d %d 255\n'%(im.shape[1],im.shape[0])+im.tobytes());xs=np.array(box);print(name,im.shape,xs.min(0),xs.max(0),len(box),' '.join(f'{a}×{n}' for a,n in seen.most_common(200)))
