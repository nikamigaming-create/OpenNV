"""Turn the export's surface descriptions into textures New Vegas can draw.

New Vegas has no box projection, no grain over paint and no mirrored tiles, so
those are worked out here once, on the player's computer.
"""
from pathlib import Path
import hashlib,io,struct
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from threading import BoundedSemaphore
import numpy as np
from PIL import Image
from .nif import Skin
FOLDER='textures/FCWorlds'  # Each world adds its own number: both games use the same names for different pictures.
LUMA=np.array([.2126,.7152,.0722],'f4')
def linear(c):c=np.asarray(c,'f4');return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def gamma(c):c=np.clip(np.asarray(c,'f4'),0,1);return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)

def lift(im):
    """The old games' props are painted for a flat bright map, and most come out near black in the sun here. Raise those, highlights least."""
    a=np.asarray(im.convert('RGBA'));colours=a[a[...,3]>.4*255][:,:3]
    if not len(colours):return im
    many=np.bincount(colours.ravel(),minlength=256)/colours.size;level=np.arange(256)/255;m=many@level*255
    if m>=78 or (colours.max(1)<.02*255).mean()>.4:return im  # Light enough, or mostly black on purpose, like a glow.
    want=(41+.52*m)/255;lo,hi=.2,1.
    for _ in range(18):
        g=(lo+hi)/2
        if many@level**g>want:lo=g
        else:hi=g
    raised=(level**g*255+.5).astype('u1');return Image.fromarray(np.dstack((raised[a[...,:3]],a[...,3]))).convert(im.mode)

def dds(im,path,cutout=False):
    im=lift(im);stream=bytearray();n=0
    while True:
        f=io.BytesIO();im.save(f,format='DDS',pixel_format='DXT5' if cutout else 'DXT1');stream.extend(f.getvalue()[128 if n else 0:]);n+=1
        if im.width==1 and im.height==1:break
        im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.BOX)
    for pos,bits in ((8,0x20000),(108,0x400008)):struct.pack_into('<I',stream,pos,struct.unpack_from('<I',stream,pos)[0]|bits)
    struct.pack_into('<I',stream,28,n);path.parent.mkdir(parents=True,exist_ok=True);fresh=path.with_suffix('.new');fresh.write_bytes(stream);fresh.replace(path)

class Look:
    """How one material is drawn: its skin, how it is laid on, and what colour lies over it."""
    def __init__(self,skin,lay='uv',scale=1.,tint=(1,1,1),shade='white',both=False,skip=False,turned=False):
        self.skin,self.lay,self.scale,self.tint,self.shade,self.both,self.skip,self.turned=skin,lay,scale,tint,shade,both,skip,turned

class Painter:
    def __init__(self,data,hands=0):
        """``hands``: how many pictures are painted side by side. Then ``finish`` has to be called in the end."""
        self.data=data;self.made={};self.folder=FOLDER[:-1]+Path(data).parent.name[-1];self.pool=ThreadPoolExecutor(hands) if hands else None;self.painting=[];self.room=BoundedSemaphore(4*hands or 1)
    def _name(self,*key):return hashlib.sha1(repr(key).encode()).hexdigest()[:16]
    def _put(self,key,make,cutout=False):
        """Write a texture once and answer its path as a mesh wants it."""
        name=self._name(*key)
        if name not in self.made:
            path=self.data/self.folder/(name+'.dds')
            if not path.is_file():self._start(make,path,cutout)
            self.made[name]=f'{self.folder}/{name}.dds'.replace('/','\\')
        return self.made[name]
    def _start(self,make,path,cutout):
        def paint():dds(Image.fromarray(np.clip(make()*255+.5,0,255).astype('u1')),path,cutout)
        if not self.pool:return paint()
        self.room.acquire();one=self.pool.submit(paint);one.add_done_callback(lambda _:self.room.release());self.painting.append(one)
    def finish(self):
        """Wait for the last picture. Whatever went wrong with one is raised here."""
        for one in self.painting:one.result()
        self.pool.shutdown();self.pool=None                  # a late one is painted at once
    @lru_cache(256)
    def _pixels(self,path):
        """A picture as it is stored. As fractions it would take four times the memory."""
        with Image.open(path) as im:return np.asarray(im.convert('RGBA'))
    def pixels(self,x,row):return self._pixels(x.pictures/x.said['pictures'][row['picture']]['file']).astype('f4')/255
    @lru_cache(2)
    def _sheet(self,path):
        with Image.open(path) as im:return np.asarray(im.convert('RGB'))
    def sheet(self,x,row):
        """All floor tiles of a map, in bytes. It is far too large to be kept for every map."""
        return self._sheet(x.pictures/x.said['pictures'][row['picture']]['file'])
    def usable(self,row):return bool(row) and row.get('picture',-1)>=0
    def plain(self,x,row):
        """A picture as it is. Those from New Vegas keep their format and size."""
        if not self.usable(row):return ''
        file=x.said['pictures'][row['picture']]['file'];name=file[:-4]
        if name not in self.made:
            path=self.data/self.folder/(name+'.dds')
            if not path.is_file():
                path.parent.mkdir(parents=True,exist_ok=True)
                if file.endswith('.dds'):path.write_bytes((x.pictures/file).read_bytes())
                else:
                    im=Image.open(x.pictures/file).convert('RGBA');size=[max(4,2**round(np.log2(max(1,s)))) for s in im.size];dds(im.resize(size),path,True)
            self.made[name]=f'{self.folder}/{name}.dds'.replace('/','\\')
        return self.made[name]
    def flat(self):
        return self._put(('flat',),lambda:np.broadcast_to(np.array([.5,.5,1,.12],'f4'),(8,8,4)),True)

    def grit(self):
        """Sand, chips and hairline cracks to lie over any floor. Mostly clear, so the old picture shows through."""
        def make():
            n=1024;rng=np.random.default_rng(5);f=np.fft.fftfreq(n)*n;r=np.hypot(*np.meshgrid(f,f));noise=np.fft.fft2(rng.standard_normal((n,n)))
            def band(lo,hi):a=np.real(np.fft.ifft2(noise*np.exp(-(r/hi)**2)*(1-np.exp(-(r/lo)**2))));return a/a.std()
            fine,mid,wide=band(130,400),band(34,110),band(3,8);turned=np.roll(band(7,26)[::-1].T,97,0);crack=np.exp(-(np.abs(turned)/.035)**1.4)*np.clip((wide-.1)*2.5,0,1)
            d=.55*fine+.45*mid;chips=np.clip(band(60,110)-1.8,0,1);tone=np.where(d>0,.62,.07);tone=np.where(chips>.05,.7,tone);tone=np.where(crack>.3,.03,tone)
            clear=np.clip(np.abs(d)*.27-.03,0,.5)+np.clip(chips*1.8,0,.7)+crack*.72;out=np.empty((n,n,4),'f4');out[...,:3]=tone[...,None]*np.array([1.,.93,.82]);out[...,3]=np.clip(clear,0,.8);return out
        return self._put(('grit',3),make,True)

    def grainy(self,x,row,tint,weight=1.,size=512):
        """Grain of an owned texture around its own mean, in the colour the maker asked for."""
        file=x.said['pictures'][row['picture']]['file']
        def make():
            a=np.asarray(Image.fromarray((self.pixels(x,row)[...,:3]*255).astype('u1')).resize((size,size),Image.Resampling.LANCZOS),'f4')/255
            a=linear(a);usual=np.maximum(a.reshape(-1,3).mean(0),.004);stuff=np.clip(a/usual,.12,3.2);stuff=stuff*.7+(stuff.mean(2,keepdims=True))*.3
            return gamma(linear(tint)*(1+(stuff-1)*(.55+.35*weight)))
        return self._put(('grain',file,tuple(np.round(tint,3)),round(weight,2)),make)

    def folded(self,x,v,normal=False):
        """The clean part of a sheet folded back on itself, coloured as the prop asks."""
        part=v['part'];row=v['bumps' if normal else 'surface'];file=x.said['pictures'][row['picture']]['file'];n=256
        def make():
            a=self.pixels(x,row);h,w=a.shape[:2];l,t,r,b=int(part[0]*w),int(part[1]*h),max(int(part[2]*w),int(part[0]*w)+2),max(int(part[3]*h),int(part[1]*h)+2)
            a=np.asarray(Image.fromarray((a[t:b,l:r,:3]*255).astype('u1')).resize((n,n),Image.Resampling.LANCZOS),'f4')/255
            if normal:
                q=np.tile(a[...,None],1)[...,0]
                def side(fx,fy):
                    k=q[::-1 if fy else 1,::-1 if fx else 1].copy()
                    if fx:k[...,0]=1-k[...,0]
                    if fy:k[...,1]=1-k[...,1]
                    return k
                out=np.block([[[side(0,0)],[side(1,0)]],[[side(0,1)],[side(1,1)]]]) if False else np.concatenate((np.concatenate((side(0,0),side(1,0)),1),np.concatenate((side(0,1),side(1,1)),1)),0)
                return np.dstack((out,np.full(out.shape[:2],.2+.5*v.get('metallic_value',0),'f4')))
            a=linear(a);mean=np.maximum(np.array(v['mean'],'f4'),.004);light=(a@LUMA)/(np.array(v['mean'],'f4')@LUMA)
            d=light[...,None]*(1-v['hue'])+a/mean*v['hue'];d=np.minimum(np.maximum(d,.02)**v['contrast'],2.6)
            d=gamma(np.array(v['tint'],'f4')*d);d=np.concatenate((d,d[:,::-1]),1);return np.concatenate((d,d[::-1]),0)
        key=('fold',normal,file,tuple(np.round(part,4)),tuple(np.round(v['tint'],4)),v['hue'],v['contrast'])
        return self._put(key,make,normal)

    def drawn(self,x,v,metres):
        """An original wall picture with real grain in it. Lives on the player's computer only."""
        row=v['albedo_map'];grain=v.get('finish_map');weight=v.get('finish_weight',0);file=x.said['pictures'][row['picture']]['file']
        a=self.pixels(x,row);cut=a[...,3].min()<.5;h,w=a.shape[:2];size=[min(512,max(16,2**int(np.ceil(np.log2(s*3))))) for s in (w,h)]
        def make():
            im=Image.fromarray((a*255).astype('u1'));b=np.asarray(im.resize(size,Image.Resampling.BICUBIC),'f4')/255;look=linear(b[...,:3])
            blur=np.asarray(im.resize((max(1,w//9),max(1,h//9)),Image.Resampling.BOX).resize(size,Image.Resampling.BICUBIC),'f4')/255;wide=linear(blur[...,:3])
            if self.usable(grain):
                g=linear(self.pixels(x,grain)[...,:3]);usual=np.maximum(g.reshape(-1,3).mean(0),.004);n,o=g.shape[1],g.shape[0]
                u=(np.arange(size[0])/size[0]*metres[0]*v['finish_scale']*n).astype(int)%n;t=(np.arange(size[1])/size[1]*metres[1]*v['finish_scale']*o).astype(int)%o
                s=np.clip(g[t[:,None],u[None]]/usual,.12,3.2);s=s*.7+s.mean(2,keepdims=True)*.3
                tone=np.array(v.get('finish_tone',(0,0,0,0)),'f4');deep=(look@np.array([.3,.55,.15],'f4'));broad=np.maximum(wide@np.array([.3,.55,.15],'f4'),.004)
                own=tone[:3]*(np.clip(1+(deep/broad-1)*.8,.3,1.5)*np.clip(.72+broad*1.6,.72,1.12))[...,None]
                look=look+(own-look)*tone[3];wide=wide+(own-wide)*tone[3]
                look=(look*(1+(s-1)*.75))*(1-weight)+(wide*(.4*s.mean(2,keepdims=True)+.6*s))*weight
            out=gamma(look*linear(v.get('tint',(1,1,1,1))[:3]))
            return np.dstack((out,b[...,3])) if cut else out
        return self._put(('drawn',file,tuple(np.round(metres,1)),weight,v.get('finish_scale'),tuple(v.get('finish_tone',()))),make,cut),cut

    def look(self,x,index,metres=(2.,3.)):
        m=x.said['materials'][index] if index>=0 else {'kind':'none','values':{}};v=m['values'] if 'values' in m else {};kind=m['kind'];both='cull_disabled' in m.get('mode','')
        if 'source_tiles' in v:return Look(None,'ground')
        if 'surface' in v and 'part' in v:
            f=v['base_factor'];tint=tuple(float(np.clip(c,0,1))**(1.6/2.2) for c in f[:3]);span=v['metres']
            normal=self.folded(x,v,True) if self.usable(v.get('bumps')) and v.get('relief',0)>0 else self.flat()
            return Look(Skin(self.folded(x,v),normal,shine=.25*v.get('metallic_value',0)+.04,gloss=20),'uv' if v.get('grain') else 'box',(1/(2*span[0]),1/(2*span[1])),tint,'worn',both,turned=v.get('turned',False))
        if 'texture_scale' in v:
            if v.get('source_uv') and self.usable(v.get('albedo_map')):
                path,cut=self.drawn(x,v,metres);return Look(Skin(path,self.flat(),alpha=110 if cut else -1),'uv',1.,both=both)
            if v.get('finished') and self.usable(v.get('finish_map')):
                return Look(Skin(self.grainy(x,v['finish_map'],v['tint'][:3],v.get('finish_weight',1)),self.plain(x,v.get('finish_normal')) or self.flat()),'box',v['finish_scale'],both=both)
            if self.usable(v.get('albedo_map')):
                return Look(Skin(self.plain(x,v['albedo_map']),self.plain(x,v.get('normal_map')) or self.flat()),'box',v['texture_scale'][0],tuple(np.minimum(1,v['tint'][:3])),both=both)
        if 'texture_map' in v:
            glow=v.get('glow',0);colour=v.get('paint',(.5,.5,.5,1))[:3]
            if 'paint' not in v:return Look(Skin(self.grainy(x,v['texture_map'],(.42,.55,.57)),self.flat(),blend=True,gloss=60,shine=.5),'box',1.,shade='glass',both=True)
            return Look(Skin(self.grainy(x,v['texture_map'],colour,.6),self.plain(x,v.get('normal_texture')) or self.flat(),glow=tuple(min(1,c*glow*.4) for c in colour) if glow else (0,0,0),shine=.3*v.get('metal',0)),'box',v.get('grain') or .5,both=both)
        if 'base_map' in v:
            if not self.usable(v['base_map']):return Look(None,skip=True)
            f=v.get('base_factor',(1,1,1,1));flags=m.get('alpha',-1);test=flags>=0 and flags&0x200;blend=flags>=0 and flags&1 and not test
            return Look(Skin(self.plain(x,v['base_map']),self.plain(x,v.get('normal_map')) or self.flat(),alpha=100 if test else -1,blend=bool(blend),shine=min(.4,max(v.get('source_specular',(0,0,0))[:3])),gloss=v.get('source_glossiness',10)),'uv',1.,tuple(min(1,c) for c in f[:3]),'mesh' if v.get('use_vertex_color',True) else 'white',both)
        if 'base_color' in v:
            c=v['base_color'];return Look(Skin(self.flatcolour(gamma(c[:3]) if False else c[:3]),self.flat()),'box',1.,both=both)
        if kind=='standard':
            c=v['albedo'];blend=v['transparency'] in (1,4) and c[3]<.98;glow=v['emission'][:3] if v['emission'] else (0,0,0)
            if v['unlit'] and c[3]<.7:return Look(None,skip=True)
            if self.usable(v['albedo_map']):
                lay='box' if v['triplanar'] else 'uv';return Look(Skin(self.plain(x,v['albedo_map']),self.plain(x,v['normal_map']) or self.flat(),alpha=110 if v['transparency'] in (2,3) else -1,glow=tuple(min(1,g) for g in glow)),lay,v['uv_scale'][0],tuple(min(1,k) for k in c[:3]),'mesh' if v['vertex_paint'] else 'white',v['cull']==2)
            return Look(Skin(self.flatcolour(c[:3]),self.flat(),blend=blend,glow=tuple(min(1,g) for g in glow),shine=.3*v['metallic']),'box',.5,shade='mesh' if v['vertex_paint'] else 'glass' if blend else 'white',both=v['cull']==2)
        return Look(None,skip=True)
    def flatcolour(self,c):
        c=tuple(round(float(k),2) for k in c)
        def make():
            r=np.random.default_rng(7);n=np.asarray(Image.fromarray((r.random((16,16))*255).astype('u1')).resize((128,128),Image.Resampling.BICUBIC),'f4')/255
            return np.array(c,'f4')*(.86+.24*n[...,None]+.05*(r.random((128,128,1))-.5)).astype('f4')
        return self._put(('colour',c),make)
