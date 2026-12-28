"""Put the opening together: the map's points for Blender, our own score and ironwork sounds, and the film.

python -m wastes.classic.opening_film <scratch folder> <out.mp4> [--look 40,90,...]
"""
import ast,json,math,subprocess,sys
from pathlib import Path
import numpy as np
from . import america
from .america import COAST,STATES,RANGES,DEAD,ROAD,MOJAVE,CAPITAL,geo,project,rough,track,places
from wastes.crosscountry.score import Mix,axis,env,TAU,tone
from wastes.crosscountry.teaser import drumkit,pulse

BLENDER='D:/SteamLibrary/steamapps/common/Blender/blender.exe';HERE=Path(__file__).resolve().parent;FPS=24
SPOTS=dict(dc=(-77.04,38.9),arch=(-90.2,38.63),plains=(-101.8,35.25),vegas=(-115.0,36.35),coal=(-82.2,37.9),ozark=(-93.8,36.6),desert=(-109.6,35.0),river=(-113.2,34.5))
RUINS=[(-94.6,39.1),(-95.9,41.25),(-90.05,35.15),(-86.8,36.15),(-84.5,39.1),(-86.15,39.77),(-81.7,41.4),(-87.95,43.05),(-97.5,35.47),(-106.65,35.1),(-116.2,43.6),(-108.5,45.8),(-104.8,41.15),(-93.6,41.6),(-92.3,34.75),(-86.8,33.5),(-80.85,35.2),(-85.75,38.25),(-96.8,46.9),(-96.7,43.55),(-98.5,29.4),(-106.45,31.8),(-101.85,33.6),(-97.3,37.7),(-100.8,46.8),(-112.0,46.6),(-117.4,47.65),(-110.9,32.2),(-108.55,39.1),(-103.2,44.1),(-77.45,37.55),(-81.6,38.35),(-90.6,41.5),(-89.0,40.5),(-82.45,27.95),(-81.65,30.3),(-84.3,30.4),(-78.65,35.8),(-73.8,42.65),(-71.4,43.),(-76.15,43.05),(-83.0,39.96),(-93.3,37.2),(-99.7,32.45),(-111.65,35.2)]
# Our two built Californias, squeezed on to the real one: the box each fills, in the film's own units.
CALIFORNIA=dict(one=('fallout-1',(-8.35,-1.25,-6.75,.72),dict(v13='Vault 13',shady='Shady Sands',v15='Vault 15',raiders='Raiders',mbase='Military Base',bros='Brotherhood',junk='Junktown',necro='Necropolis',hub='Hub',bone='Boneyard',cath='Cathedral',glow='Glow')),
    two=('fallout-2',(-8.95,1.45,-6.95,3.75),dict(arroyo='Arroyo',klam='Klamath',den='Den',redding='Redding',modoc='Modoc',gecko='Gecko',vcity='Vault City',sierra='Sierra Army Base',hills='Broken Hills',reno='New Reno',ncr='NCR',navarro='Navarro',frisco='San Francisco',enclave='Enclave')))
ROUND=dict(dc=(CAPITAL,'The Capitol',1.15e-5,dict(gnr='Galaxy News Radio',rivet='Rivet City',citadel='The Citadel',megaton='Megaton',v101='Vault 101',tenpenny='Tenpenny Tower',paradise='Paradise Falls',raven='Raven Rock',dave='Republic of Dave')),
    vegas=(MOJAVE,'The Strip',.95e-5,dict(good='Goodsprings',primm='Primm',novac='Novac',hoover='Hoover Dam',black='Black Mountain',helios='Helios One',fort='The Fort',nellis='Nellis')))

def timing():
    """The clock is written once, in the scene."""
    t=ast.parse((HERE/'opening.py').read_text(encoding='utf8'));out={}
    for n in t.body:
        if isinstance(n,ast.Assign):
            k=n.targets[0]
            if isinstance(k,ast.Name) and k.id in ('PLACES','VIEWS','NUKES','SAVES'):out[k.id]=ast.literal_eval(n.value)
            elif isinstance(k,ast.Tuple) and k.elts[0].id=='FINALE':out['FINALE'],out['END']=ast.literal_eval(n.value)
    out['TIMES']={k:v[2:4] for k,v in out['PLACES'].items()};return out

def flat(p):k=23.9/america.SCALE;return [round((p[0]-1280)*k,4),round((770-p[1])*k,4)]
def inside(p,poly):
    """For many points at once: is each on the land?"""
    a=np.array(poly);b=np.roll(a,-1,0);y=p[:,1,None];over=(a[:,1]>y)!=(b[:,1]>y);x=(b[:,0]-a[:,0])*(y-a[:,1])/np.where(b[:,1]==a[:,1],1e9,b[:,1]-a[:,1])+a[:,0];return (over&(p[:,0,None]<x)).sum(1)%2==1
def spread(spots,size,coast):
    """Give neighbours elbow room without losing who is west of whom, and keep everybody but the rig on dry land."""
    names=list(spots);p=np.array([spots[n] for n in names],'f8');home=p.copy();r=np.array([size[n]*(.60 if size[n]<.5 else .74) for n in names]);firm=np.array([{'dc':0,'vegas':0,'arch':.1,'plains':.1}.get(n,1.) for n in names])
    for step in range(900):
        d=p[:,None]-p[None];far=np.hypot(d[...,0],d[...,1])+np.eye(len(p))*9;gap=r[:,None]+r[None]+.05-far;push=np.where(gap>0,gap,0)[...,None]*d/np.maximum(far,1e-3)[...,None]*.25;p+=push.sum(1)*firm[:,None]+(home-p)*.012*firm[:,None]
        if step%6==0:
            for u in np.array([[math.cos(a),math.sin(a)] for a in np.arange(8)*math.pi/4]):p-=((~inside(p+u*r[:,None]*.8,coast))&(firm>0)&(np.array(names)!='enclave'))[:,None]*u*.03
    return {n:[round(float(v),4) for v in q] for n,q in zip(names,p)}

def said(path):
    clock=timing();main,one,two=track();coast=[flat(p) for p in rough(geo(COAST+[COAST[0]]),amount=1.2)[:-1]];spots={k:flat(project(*v)) for k,v in SPOTS.items()}
    for name,(x0,y0,x1,y1),keys in CALIFORNIA.values():
        towns=dict(places(name)[0]);p=np.array([towns[v] for v in keys.values()],'f8');lo,hi=p.min(0),p.max(0)
        for k,q in zip(keys,(p-lo)/(hi-lo)):spots[k]=[x0+(x1-x0)*q[0],y0+(y1-y0)*q[1]]
    for hero,(table,zero,k,keys) in ROUND.items():
        for n,v in keys.items():spots[n]=[spots[hero][i]+(table[v][i]-table[zero][i])*k for i in (0,1)]
    spots['enclave']=[-9.75,1.75];spots=spread(spots,{k:v[1] for k,v in clock['PLACES'].items()},coast)
    m=[flat(p) for p in main];S=spots;bend=lambda a,c,k:[[a[0]+(c[0]-a[0])*i/12+k*math.sin(math.pi*i/12),a[1]+(c[1]-a[1])*i/12] for i in range(13)]
    way=lambda *n:[p for a,b,k in zip(n,n[1:],(.05,-.05)*9) for p in bend(S[a],S[b],k)];dead=[(a,*flat(project(x,y))) for a,x,y,_ in DEAD]+[(a,*flat(project(x,y))) for a,x,y in (('WASHINGTON',-77.04,38.9),('LOS ANGELES',-118.2,34.05),('SAN FRANCISCO',-122.2,37.75),('PHOENIX',-112.07,33.45))]
    roads=[(way('v13','shady','junk','hub','bone','glow'),5.6,12.0),(way('hub','necro'),8.2,9.2),(way('bone','cath'),10.6,11.4),(way('arroyo','klam','den','redding','modoc','vcity','gecko'),14.9,17.9),(way('vcity','hills','reno','ncr'),17.6,20.8),(way('ncr','frisco'),20.6,22.4),(bend(S['bone'],S['vegas'],.0) if 0 else way('necro','good','vegas'),FIN(clock),FIN(clock)+1.6),(way('ncr','necro'),FIN(clock),FIN(clock)+1.6),(m,31.6,41.0)]
    path.write_text(json.dumps(dict(font='C:/Windows/Fonts/impact.ttf',coast=coast,states=[[flat(p) for p in geo(s)] for s in STATES],ranges=[[flat(p) for p in geo(s)] for s in RANGES],dead=dead,ruins=[flat(project(x,y)) for x,y in RUINS],spots=spots,roads=roads)));return clock
def FIN(clock):return clock['FINALE']+.6

def score(out,clock):
    """Three slow strings and a drum, over ratchets and falling iron. In five, so nobody takes it for another show's waltz."""
    T,F,E=clock['TIMES'],clock['FINALE'],clock['END'];m=Mix(E);rng=np.random.default_rng(7);m.wind(0,E,-42)
    def ratchet(at,long,db):
        p=at
        while p<at+long:
            t=axis(.07);m.add(p,(m.noise(t,1400,6800)*np.exp(-t*95)+.6*np.sin(TAU*float(rng.uniform(900,1500))*t)*np.exp(-t*70))*env(t,.001,.02),db+float(rng.uniform(-3,2)),float(rng.uniform(-.6,.6)),.18);p+=float(rng.uniform(.055,.10))
    def fall(at,db):
        t=axis(1.9);m.add(at,m.noise(t,45,900)*np.exp(-t*2.6)*env(t,.02,.4),db,0,.5);m.hit(at+.18,db+1,38,1.5)
        for _ in range(11):m.metal(at+float(rng.uniform(.05,1.2)),db-9,float(rng.uniform(-.8,.8)),float(rng.uniform(140,520)))
    size={k:v[1] for k,v in clock['PLACES'].items()}
    for c,(a,b) in T.items():big=size[c]>.5;ratchet(a,2.1 if big else 1.2,-33 if big else -37);m.hit(a,-22 if big else -30,44 if big else 58,1.4 if big else .8);fall(b,-22 if big else -31) if b<F else None
    ratchet(F,2.6,-30)
    for t0,where,k in clock['NUKES']:
        db=-17 if t0>5 else -24;t=axis(3.6);m.add(t0+.02,(m.noise(t,22,240)*np.exp(-t*1.1)+.5*m.noise(t,200,2600)*np.exp(-t*4.5))*env(t,.004,1.2),db,float(rng.uniform(-.5,.5)),.6);m.hit(t0,db+1,30,2.4)
    for t0,*_ in clock['SAVES']:t=axis(1.1);m.add(t0,m.noise(t,60,1900)*np.exp(-t*5)*env(t,.002,.3),-25,float(rng.uniform(-.7,.7)),.6);m.surge(t0-.5,.5,-36)
    beat=60/132;bar=beat*5;n=0;p=3.6;roots=(38,38,34,36,38,41,43,34,36,38)
    while p<F-.4:
        r=roots[n%len(roots)];full=p>T['bone'][0]-1;big=p>T['dc'][0]-.4
        for k,note in enumerate((r+12,r+19,r+24,r+22,r+19)):
            m.wire(p+k*beat,note,.9,-29 if full else -31,(-.35,.35,-.15,.3,0)[k],0,.75)
            if big:m.wire(p+(k+.5)*beat,note-12,.42,-33,.25,0,1.2)
        m.drone(p,r-12,bar+.5,-31 if full else -34);pulse(m,p,r-12,1.5,-24 if full else -28,0)
        for k in ((0,3) if full else (0,)):m.hit(p+k*beat,-22 if k==0 else -26,50 if k==0 else 62,.9)
        if big:
            for k in (2,4):drumkit(m,p+k*beat,'snare',-29)
            m.wire(p,r+24,bar*.95,-29,.45,-.4,1.5)
        n+=1;p+=bar
    m.surge(F-1.4,1.4,-25);w=F+.05
    for k,(r,long) in enumerate(((38,1.45),(41,.9),(43,.9),(46,1.3),(38,4.0))):
        for q,db,pan in ((r,-23,-.35),(r+7,-26,.35),(r+12,-27,.1)):m.wire(w,q,long+.6,db,pan,0,1.7)
        m.drone(w,r-12,long+.4,-28);m.hit(w,-18,44,1.7);w+=long*.93
    for i in range(5):m.hit(F+1.5+.28*i+.55,-19,52-3*i,1.1);m.metal(F+1.5+.28*i+.57,-29,-.5+.25*i,170+20*i)
    m.save(out)

def frames(box,first,last,width=1920):return [BLENDER,'-b','--factory-startup','--python-exit-code','1','-P',str(HERE/'opening.py'),'--',str(box/'map.json'),str(box/'frames'),str(first),str(last),str(width)]
def main():
    box=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);(box/'frames').mkdir(parents=True,exist_ok=True);clock=said(box/'map.json');n=round(clock['END']*FPS)
    if '--look' in sys.argv:
        look=box/'look';look.mkdir(exist_ok=True);a=frames(box,sys.argv[sys.argv.index('--look')+1],0,960);a[-4]=str(look);subprocess.run(a,check=True,stdout=subprocess.DEVNULL);return
    # With --join the pictures and the score are already there and only the film is put together.
    jobs=[] if '--join' in sys.argv else [subprocess.Popen(frames(box,n*i//2,n*(i+1)//2),stdout=subprocess.DEVNULL) for i in range(2)]
    if jobs:score(box/'opening.wav',clock)
    if any(j.wait() for j in jobs):raise SystemExit('Blender did not finish')
    lost=[i for i in range(n) if not (box/'frames'/f'{i:05}.jpg').is_file()]
    if lost:raise SystemExit(f'{len(lost)} pictures missing')
    glow='split[a][b];[b]eq=brightness=-0.05,scale=480:-1,gblur=9,scale=1920:1080,setsar=1,format=gbrp[c];[a]setsar=1,format=gbrp[d];[d][c]blend=all_mode=screen:all_opacity=0.55,vignette=PI/6,eq=gamma=1.16,noise=alls=2:allf=t,fade=t=in:d=0.5,fade=t=out:st=%.2f:d=0.6,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p'%(clock['END']-.6)
    subprocess.run(['ffmpeg','-v','error','-y','-framerate',str(FPS),'-i',str(box/'frames/%05d.jpg'),'-i',str(box/'opening.wav'),'-filter_complex','[0:v]'+glow+'[v];[1:a]loudnorm=I=-16:TP=-1.5[s]','-map','[v]','-map','[s]','-c:v','libx264','-crf','19','-maxrate','12M','-bufsize','24M','-preset','medium','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-c:a','aac','-b:a','224k','-ar','48000','-movflags','+faststart',str(out)],check=True)

if __name__=='__main__':main()
