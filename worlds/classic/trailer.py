"""The T4WVR trailer: our own lettering and score around takes from the headset's right eye.

python -m worlds.classic.trailer <folder of takes> <out.mp4> [--sheet]

Nothing in it is taken from the old games' films: the cards, the words and the music are made here.
A take that is missing is named and the edit refused, so a gap never ships as a black hole.
"""
import subprocess,sys,tempfile
from dataclasses import dataclass
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
from worlds.crosscountry.score import Mix,axis,env,TAU,tone
from worlds.crosscountry.teaser import drumkit,pulse

FPS=24;W,H=1920,1080;FONT=Path('C:/Windows/Fonts')
BONE,AMBER,RUST,INK=(238,226,200),(246,176,64),(178,62,30),(9,8,7)

@dataclass
class Take:
    clip:str
    start:float
    long:float
    text:str=''
    view:str=''          # said on screen when it is not the player's own eye
    db:float=-7          # the game's own sound under the score
    close:float=1        # how far to come in on the middle of the picture
    across:float=.5      # where that middle is, from the left
    light:float=1        # and how much to open it up
    high:float=.42       # which part of the tall eye picture fills the wide screen: 0 top, 1 bottom

@dataclass
class Card:
    lines:tuple
    long:float
    small:str=''
    size:int=132

def edit():
    """Two known worlds, the road, the two old worlds, the name."""
    return [
        Card(('THEY SAY WAR NEVER CHANGES.',),2.6,size=112),
        Take('strip',.4,2.4,'THE MOJAVE'),
        Take('face-victor',.4,1.8,'VICTOR',close=1.3),
        Take('monument',.4,2.2,'THE CAPITAL WASTELAND'),
        Take('face-threedog',.4,1.8,'THREE DOG',close=1.3,light=1.28),
        Card(('THE ROAD DOES.',),2.2),
        Take('road-a',.5,2.6,'THE LONG HAUL'),
        Take('road-b',.5,2.2,'A ROGUELITE ROAD'),
        Take('road-c',.5,2.2,'DIFFERENT EVERY CROSSING'),
        Take('road-d',.5,2.4),
        Card(('AND NOW IT GOES','ALL THE WAY BACK.'),2.4,size=112),
        Take('fcf1-boneyard',.3,3.4,'FALLOUT 1   /   SOUTHERN CALIFORNIA'),
        Take('fcf1-hub',.4,2.6,'THE HUB'),
        Take('face-ian',.4,1.6,'IAN',close=1.35),
        Take('face-tandi',1.1,1.6,'TANDI',close=1.35),
        Take('fcf1-junktown',.4,2.2,'JUNKTOWN'),
        Take('face-killiandarkwater',.4,1.6,'KILLIAN',close=1.35),
        Take('face-gizmo',.4,1.6,'GIZMO',close=1.35),
        Take('face-tycho',.4,1.6,'TYCHO',close=1.35),
        Take('face-dogmeat',.4,1.8,'DOGMEAT',close=1.5,high=.95),
        Take('fcf1-necro',1.2,2.2,'NECROPOLIS'),
        Take('fcf1-wrist-necro',1.0,3.0,'THE OLD PIP-BOY, ON YOUR WRIST'),
        Take('fcf1-fight-mutants',1.0,3.0),
        Take('fcf2-sanfran2',.4,2.8,'FALLOUT 2   /   NORTHERN CALIFORNIA'),
        Take('fcf2-reno2',1.6,2.8,'NEW RENO'),
        Take('face-sulik',.4,1.6,'SULIK',close=1.35),
        Take('face-marcus',.4,1.8,'MARCUS',close=2.1,across=.36),
        Take('face-johncassidy',.4,1.6,'CASSIDY',close=1.35),
        Take('face-harold',.4,1.8,'HAROLD',close=1.35),
        Take('fcf2-fight-geckoden',.35,2.4,close=1.3),
        Take('fcf1-cathedral',.5,4.2,'THE CATHEDRAL'),
        Card(('T4WVR',),4.6,'TALE OF FOUR WASTELANDS',430),
        Card(('WORK IN PROGRESS',),3.6,'Recorded in a VR simulator. Bring your own Fallout 1, Fallout 2 and Tale of Two Wastelands.',96)]

def letters(d,y,s,size,color,face='impact',gap=.06):
    f=ImageFont.truetype(str(FONT/(face+'.ttf')),size);w=[f.getlength(c) for c in s];g=size*gap;x=(W-sum(w)-g*(len(s)-1))/2
    for c,n in zip(s,w):d.text((x,y),c,font=f,fill=color,anchor='lm');x+=n+g

def card(c,out):
    """Letters with the sand rubbed into them."""
    ink=Image.new('L',(W,H),0);d=ImageDraw.Draw(ink);step=c.size*1.25;top=H/2-step*(len(c.lines)-1)/2-(60 if c.small and c.size>200 else 24 if c.small else 0)
    for i,s in enumerate(c.lines):letters(d,top+i*step,s,c.size,255,gap=.02 if c.size>200 else .06)
    rng=np.random.default_rng(len(c.lines[0])*97+c.size);grit=sum(np.asarray(Image.fromarray((rng.random((H//k+2,W//k+2))*255).astype('u1')).resize((W,H),Image.BICUBIC),'f4')*w for k,w in ((2,.35),(7,.35),(31,.3)))/255
    a=np.asarray(ink,'f4')/255*np.clip((grit-.27)*9,0,1);y=np.linspace(0,1,H)[:,None];face=np.array(BONE,'f4')*(1-y[...,None])+np.array(AMBER,'f4')*y[...,None]
    glow=np.exp(-(((np.linspace(-1,1,W)[None])/.8)**2+((y-.5)/.34)**2))[...,None]*np.array((30,17,8),'f4')*(.7+.6*grit[...,None])
    pic=Image.fromarray(np.clip(np.array(INK,'f4')+glow+(face-np.array(INK,'f4'))*a[...,None],0,255).astype('u1'));d=ImageDraw.Draw(pic)
    if c.small:letters(d,top+step*(len(c.lines)-1)+c.size*.62+44,c.small,58 if c.size>200 else 40,AMBER,'AGENCYB' if c.size>200 else 'AGENCYR',.14 if c.size>200 else .03)
    pic.save(out)

def label(t,out):
    """Words over a take, inside the eye's own picture."""
    pic=Image.new('RGBA',(W,H));d=ImageDraw.Draw(pic)
    for s,y,size,color in ((t.text,H-84,50,BONE),(t.view,54,30,AMBER)):
        if not s:continue
        f=ImageFont.truetype(str(FONT/'AGENCYB.TTF'),size);gap=size*.10;w=sum(f.getlength(c) for c in s)+gap*(len(s)-1);x=(W-w)/2
        d.rounded_rectangle((x-26,y-size*.72,x+w+26,y+size*.72),6,fill=(9,8,7,150))
        for c in s:d.text((x,y),c,font=f,fill=(*color,255),anchor='lm');x+=f.getlength(c)+gap
    pic.save(out)

def song(cuts,out):
    """Slow wire and wind, a drum on every card, then a half-time march that opens up at each old world."""
    total=sum(c.long for c in cuts);m=Mix(total);at=np.cumsum([0]+[c.long for c in cuts]);cards=[i for i,c in enumerate(cuts) if isinstance(c,Card)]
    m.wind(0,total,-41);t0,road,old,name,end=(at[i] for i in cards);two=next(at[i] for i,c in enumerate(cuts) if isinstance(c,Take) and c.clip=='fcf2-sanfran2')
    m.drone(0,26,road+1,-30);m.wire(.3,38,3.4,-27,.3,-1);m.wire(2.6,45,3.,-30,-.3)
    for i in cards:m.hit(at[i]+.02,-19,42,1.9);m.metal(at[i]+.03,-31,-.3,190)
    for i,c in enumerate(cuts):
        if isinstance(c,Take):m.hit(at[i]+.01,-27,58,.7)
    m.surge(road-1.1,1.1,-27);m.surge(old-1.,1.,-26);m.surge(name-1.8,1.8,-23)
    beat=.6
    def march(a,b,keys,heat,hats):
        k=0;p=a
        while p<b-.3:
            note=keys[(k//8)%len(keys)]
            if k%4==0:m.hit(p,-22,48,.9);pulse(m,p,note-12,1.1,-23,0.)
            if k%4==2:drumkit(m,p+.012,'snare',-26)
            if hats:drumkit(m,p+beat/4,'hat',-37)
            if k%8==0:m.wire(p+.01,note,2.3,-25,-.42,.6,heat);m.wire(p+.03,note+7,2.1,-28,.42,-.4,heat)
            if heat>1.5 and k%8 in (3,5,6):m.wire(p,note+(12,15,10)[(3,5,6).index(k%8)],.5,-31,.3,0,heat)
            k+=1;p=a+k*beat/2
    march(road+2.2,old-.1,(38,41,36,43),1.3,True)
    m.drone(old,26,name-old,-31);march(old+2.4,two,(38,38,41,43,36,41),1.7,True);march(two,name-.9,(41,43,38,46,43,38),2.,True)
    m.wire(name+.02,38,4.2,-23,-.25,-1,1.8);m.wire(name+.05,50,4.,-26,.3,0,1.6);m.wire(name+.08,57,3.8,-29,.55,0,1.2);m.drone(name,26,total-name,-28)
    m.save(out)

def run(*a):subprocess.run([str(x) for x in a],check=True)

def heard(clip):
    """Nobody spoke and nothing fell: some takes have no sound of their own."""
    return bool(subprocess.run(['ffprobe','-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',str(clip)],capture_output=True,text=True).stdout.strip())

def make(takes,out):
    cuts=edit();lost=sorted({c.clip for c in cuts if isinstance(c,Take) and not (takes/(c.clip+'.mp4')).is_file()})
    if lost:raise SystemExit('No such take: '+' '.join(lost))
    with tempfile.TemporaryDirectory() as box:
        box=Path(box);song(cuts,box/'song.wav');given=[];graph=[];join='';n=0
        for i,c in enumerate(cuts):
            f=round(c.long*FPS)
            if isinstance(c,Card):
                card(c,box/f'{i}.png');given+=['-loop','1','-framerate',FPS,'-t',c.long,'-i',box/f'{i}.png','-f','lavfi','-t',c.long,'-i','anullsrc=r=48000:cl=stereo']
                graph.append(f'[{n}:v]scale=2112:1188,zoompan=z=1.1-.1*on/{f}:x=(iw-iw/zoom)/2:y=(ih-ih/zoom)/2:d=1:s={W}x{H}:fps={FPS},fade=t=in:d=0.12,fade=t=out:st={c.long-.2}:d=0.2,format=yuv420p,setsar=1,trim=end_frame={f},setpts=PTS-STARTPTS[v{i}];[{n+1}:a]atrim=0:{c.long}[a{i}]');n+=2
            else:
                clip=takes/(c.clip+'.mp4');ear=f'[{n}:a]' if heard(clip) else f'anullsrc=r=48000:cl=stereo,atrim=0:{c.long},';label(c,box/f'{i}.png');given+=['-ss',c.start,'-t',c.long,'-i',clip,'-loop','1','-framerate',FPS,'-t',c.long,'-i',box/f'{i}.png']
                graph.append(f'[{n}:v]fps={FPS},crop=iw/{c.close}:ih/{c.close}:(iw-ow)*{c.across}:(ih-oh)*0.44,scale={W}:-2:flags=lanczos,crop={W}:{H}:0:(ih-oh)*{c.high},eq=gamma={c.light}[p{i}];[{n+1}:v]format=rgba,fade=t=in:d=0.25:alpha=1,fade=t=out:st={c.long-.3}:d=0.3:alpha=1[l{i}];[p{i}][l{i}]overlay,tpad=stop_mode=clone:stop_duration=1,format=yuv420p,setsar=1,trim=end_frame={f},setpts=PTS-STARTPTS[v{i}];'
                             f'{ear}aresample=48000,aformat=channel_layouts=stereo,volume={c.db}dB,apad,atrim=0:{c.long},afade=t=in:d=0.06,afade=t=out:st={c.long-.1}:d=0.1[a{i}]');n+=2
            join+=f'[v{i}][a{i}]'
        given+=['-i',box/'song.wav'];graph.append(f'{join}concat=n={len(cuts)}:v=1:a=1[v][g];[g][{n}:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5,alimiter=limit=0.7:level=0[a]')
        run('ffmpeg','-v','error','-y',*given,'-filter_complex',';'.join(graph),'-map','[v]','-map','[a]','-c:v','libx264','-crf',17,'-preset','medium','-pix_fmt','yuv420p','-c:a','aac','-b:a','224k','-ar',48000,'-movflags','+faststart',out)

if __name__=='__main__':
    if '--cards' in sys.argv:
        for i,c in enumerate(edit()):
            if isinstance(c,Card):card(c,Path(sys.argv[1])/f'card-{i}.png')
    else:make(Path(sys.argv[1]),Path(sys.argv[2]))
