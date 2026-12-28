"""Local film editor for the optional module showcase. Always preserve the complete eye."""
from __future__ import annotations
import subprocess,math,json,sys
from collections import namedtuple
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np
from .records import ROOT,WORK,OUT
from .score import HZ,TAU,axis,env,ramp,excite,rms,level,tone,Mix

BIN=WORK/'shots'
W,H,FPS=1080,1350,24
NIGHT='#09191c'
PAPER='#fff2d0'
GOLD='#ffc055'
EMBER='#f14e2a'
PETROL='#214247'
INK='#020b0d'
FONT=Path('C:/Windows/Fonts')
@lru_cache(None)
def face(kind,size):return ImageFont.truetype(str(FONT/(kind+'.ttf')),size)

def italic(canvas,word,point,high,fill=PAPER,lean=.18,anchor='left',kind='impact',width=None,gap=0):
    font=face(kind,high*2)
    size=font.getbbox(word)
    raw=Image.new('L',(round(font.getlength(word))+len(word)*gap*2+40,high*4),0)
    d=ImageDraw.Draw(raw)
    pos=8
    for c in word:
        d.text((pos,high*2),c,font=font,anchor='ls',fill=255)
        pos+=font.getlength(c)+gap*2
    x=raw.crop(raw.getbbox())
    wide=round(x.width*high/x.height) if width is None else width
    w=wide+round(high*lean)
    src=x.resize((wide*2,high*2),Image.Resampling.LANCZOS)
    m=src.transform((w*2,high*2),Image.Transform.AFFINE,(1,lean,-2*lean*high,0,1,0),
                    resample=Image.Resampling.BICUBIC).resize((w,high),Image.Resampling.LANCZOS)
    cx,cy=point
    if anchor=='center':cx-=w/2
    elif anchor=='right':cx-=w
    canvas.paste(fill,(round(cx),round(cy-high/2),round(cx)+w,round(cy-high/2)+high),m)
    return w
def spark(d,x,y,r,color):
    vertices=[]
    for i in range(8):
        a=i*math.pi/4
        u=(1 if i%2==0 else .25)*r
        vertices.append((x+u*math.cos(a),y+1.25*u*math.sin(a)))
    d.polygon(vertices,color)

@lru_cache(None)
def stock():
    rng=np.random.default_rng(41)
    Y,X=np.mgrid[:H,:W].astype(np.float32)
    wash=np.exp(-((X-440)/696)**2-((Y-460)/757)**2)
    grain=rng.normal(0,2.3,(H,W))
    return (wash[:,:,None]*np.array([10,24,23])+[6,16,19]+grain[:,:,None]).clip(0,255).astype('uint8')
def paper():return Image.fromarray(stock().copy())
def grit(base,amt=1.):
    a=np.array(base)
    rng=np.random.default_rng(32)
    dust=rng.random((H,W))
    mask=dust<.0055*amt
    flecks=cv2.GaussianBlur(dust.astype('f'),(0,0),1.2)
    mask|=flecks<.33
    a[mask]=stock()[mask]
    return Image.fromarray(a)

@lru_cache(None)
def band(title,view):
    c=paper()
    d=ImageDraw.Draw(c)
    spark(d,56,49,21,GOLD)
    italic(c,'FILTHY',(90,48),39,PAPER,.19)
    italic(c,'CASUALS',(233,48),39,GOLD,.19)
    italic(c,'TTR 1.2    /    XR SIMULATOR',(1034,49),24,PAPER,0,'right','arialnb',gap=1)
    if view:
        width=italic(c,view,(1030,1300),22,GOLD,0,'right','arialnb',gap=1)
        d.line((1010-width,1283,1010-width,1317),EMBER,3)
    else:width=0
    if italic(c,title.upper(),(45,1300),40,PAPER,.14,gap=1)>925-width:raise ValueError(title)
    d.line((0,97,W,97),GOLD,2)
    d.line((0,1251,W,1251),GOLD,2)
    return np.array(c)[:,:,::-1].copy()

def logo(title='FILTHY CASUALS',kicker='TALE OF TWO REALITIES   /   1.2',foot='CHOOSE YOUR MODULES'):
    c=paper()
    d=ImageDraw.Draw(c)
    for j in range(7):
        y=480+j*62
        dx=42+41*abs(j-3)
        d.polygon([(dx,y),(W-dx+67,y-50),(W-dx+41,y-16),(dx-9,y+32)],'#1d4041')
    for j in (-1,1):
        for n in range(3):
            x=540+j*(139+n*25)
            a=540+j*(391+28*n)
            y=328-13*n
            d.polygon([(x,y),(a,y-2),(a-3*j,y+4),(x,y+6)],EMBER)
    spark(d,540,315,47,GOLD)
    for j in (-1,1):spark(d,540+83*j,315,14,PAPER)
    italic(c,kicker,(540,190),31,PAPER,0,'center','arialnb',gap=5)
    # Two independently sized words share the same shallow skew.
    top,base=title.split(' ',1)
    for i,(word,y,w,h,fill) in enumerate(((top,520,708,214,PAPER),(base,769,900,231,GOLD))):
        for dx,dy,color in ((-9,18,INK),(-6,12,EMBER),(0,0,fill)):
            italic(c,word,(540+dx,y+dy),h,color,.17,'center',width=w,gap=3)
    d.line((154,997,926,997),PETROL,2)
    italic(c,foot,(540,1090),42,PAPER,.14,'center',gap=2)
    d.line((419,1180,661,1180),EMBER,5)
    return grit(c)

# Durations and source in-points in 24 Hz frames. Keep all original samples,
# including any repeats. Reject bad segments. No re-timing, crop or inpainting.
Cut=namedtuple('Cut','clip start count title view gain',defaults=('RIGHT EYE',None))
def check(c):
    p=BIN/(c.clip+'.json')
    m=json.loads(p.read_text())
    if m['transportVersion']!=2 or m['eye']!='right' or not m['pid'] or m['fps'] not in (24,30):
        raise RuntimeError('Not a live eye '+c.clip)
    rate=m['fps']
    a,b=round(c.start*rate/FPS),round((c.start+c.count)*rate/FPS)
    if not 0<=a<b<=m['encodedFrames'] or any(f['projectionViews']!=2 for f in m['frames']):
        raise RuntimeError(('Partial source',c,m['encodedFrames']))
    frames=m['frames'][a:b]
    times=np.array([f['sourceQpc']/f['qpcFrequency'] for f in frames])
    repeated=sum(np.diff(times)==0)
    if repeated>len(frames)*.05 or any(f.get('readRetryExhausted',False) for f in frames) or np.max(np.diff(times))>.165:
        raise RuntimeError(('Frame gap',c,repeated,round(np.max(np.diff(times)),3)))
    print('Edit',c.clip,c.title,'PID',m['pid'],'source',a,b,'repeats',repeated,flush=True)
    return m
def frames(c,m):
    if c.clip in ('slate','waste-title'):
        if c.clip=='waste-title':
            from .titles import stamp
            slate=stamp(subtitle=c.title)
        else:slate=logo(foot=c.title)
        plate=cv2.cvtColor(np.array(slate),cv2.COLOR_RGB2BGR)
        # The artwork is original. Slow push here only, never on a gameplay eye.
        for n in range(c.count):
            v=n/(c.count-1)
            matrix=cv2.getRotationMatrix2D((W/2,H/2),0,1.0+.09*v-.045*v*v)
            color=cv2.warpAffine(plate,matrix,(W,H),flags=cv2.INTER_LINEAR)
            if n>c.count-9:color=cv2.convertScaleAbs(color,alpha=max(0,c.count-1-n)/8)
            yield color
        return
    cap=cv2.VideoCapture(str(BIN/(c.clip+'.mp4')))
    try:
        cadence=cap.get(cv2.CAP_PROP_FPS)
        if abs(cadence-m['fps'])>.01:raise RuntimeError('Frame rate')
        first=round(c.start*cadence/FPS)
        cap.set(cv2.CAP_PROP_POS_FRAMES,first)
        last=first-1
        base=band(c.title,c.view)
        for n in range(c.count):
            k=round((c.start+n)*cadence/FPS)
            while last<k:
                ok,frame=cap.read()
                if not ok:raise RuntimeError('Decoder stopped early')
                last+=1
            if frame.shape[:2]!=(m['height'],m['width']) or frame.shape[0]*43!=frame.shape[1]*46:
                raise RuntimeError(('Eye shape',frame.shape))
            dest=base.copy()
            dest[100:1250,2:1077]=cv2.resize(frame,(1075,1150),interpolation=cv2.INTER_LANCZOS4)
            yield dest
    finally:cap.release()

def synced(mix,cut,begin,db):
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(BIN/(cut.clip+'.mp4')),
        '-map','0:a:0','-ac','2','-ar',str(HZ),'-f','f32le','-'])
    start=cut.start*(HZ//FPS)
    frames=cut.count*(HZ//FPS)
    source=np.frombuffer(raw,'<f4').reshape(-1,2)[start:start+frames]
    if len(source)!=frames or rms(source)<1.e-6:raise RuntimeError('Incomplete game sound')
    start=begin*(HZ//FPS)
    volume=min(10**(db/20)/rms(source),.8/max(abs(source).max(),.001))
    mix.bed[start:start+frames]+=source*volume*env(axis(frames/HZ),.035,.101)[:,None]

def title_track(cues,size):
    def timestamp(t):
        v=round(t*1000)
        return f'{v//3600000:02d}:{v//60000%60:02d}:{v//1000%60:02d},{v%1000:03d}'
    rows=[]
    prev=0.
    for no,(begin,end,words) in enumerate(sorted(cues),1):
        if not prev<=begin<end<=size/FPS:raise ValueError(('Check caption time',begin,end,words))
        lines=[words]
        if len(words)>39:
            def balance(pair):
                a,b=pair
                return abs(len(a)-len(b))-(24 if a[-1] in '.!?' else 13 if a.endswith(',') else 0)
            choices=[[words[:i],words[i+1:]] for i,v in enumerate(words)
                     if v==' ' and max(i,len(words)-i-1)<=39]
            if not choices:raise ValueError(('Split long caption',words))
            lines=min(choices,key=balance)
        rows.extend([str(no),timestamp(begin)+' --> '+timestamp(end),*lines,''])
        prev=end
    return '\n'.join(rows)+'\n'

def master(stem,cuts,music,*,subtitles=None):
    assert all(c.count>1 and c.start>=0 for c in cuts)
    size=sum(c.count for c in cuts)
    data=[check(c) if c.clip not in ('slate','waste-title') else None for c in cuts]
    print('Delivery',stem,size,'frames',size/FPS,'seconds',flush=True)
    dest=OUT/(stem+'.mp4')
    partial=WORK/'printing.mp4'
    wav=WORK/'stems.wav'
    track=WORK/'dialogue.srt'
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-s',f'{W}x{H}',
        '-pixel_format','bgr24','-framerate',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264',
        '-preset','fast','-crf','17','-tune','film','-threads','6','-maxrate','10500k','-bufsize','14M',
        '-g','48','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv',
        '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
        '-c:a','aac','-b:a','224k','-metadata','title=Filthy Casuals | Tale of Two Realities 1.2',
        '-metadata','comment=In-engine VR simulator footage. Independent cameras are labelled.',
        '-movflags','+faststart',str(partial)]
    try:
        cv2.setNumThreads(3)
        mix=Mix(size/FPS)
        music(mix,cuts)
        pos=0
        for c in cuts:
            if c.gain is not None:synced(mix,c,pos,c.gain)
            pos+=c.count
        mix.save(wav)
        if subtitles:
            track.write_text(title_track(subtitles(),size),encoding='utf8')
            # Optional dialogue text stays outside the recorded eye.
            idx=cmd.index(str(wav))+1
            cmd[idx:idx]=['-i',str(track),'-map','0:v','-map','1:a','-map','2:s',
                '-c:s','mov_text','-metadata:s:s:0','language=eng','-disposition:s:0','0']
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for c,m in zip(cuts,data):
                for f in frames(c,m):proc.stdin.write(f)
            proc.stdin.close()
            if proc.wait():raise RuntimeError('Encode fault')
        cap=cv2.VideoCapture(str(partial))
        try:
            count=0
            while cap.grab():count+=1
            if count!=size:raise RuntimeError('Unfinished print')
        finally:cap.release()
        partial.replace(dest)
        if subtitles:track.replace(dest.with_suffix('.srt'))
        print(dest,dest.stat().st_size,flush=True)
    finally:
        partial.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)
        track.unlink(missing_ok=True)
