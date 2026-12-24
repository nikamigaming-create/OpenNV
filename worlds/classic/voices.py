"""Give the people of the old towns their voices: python -m wastes.classic.voices fallout-1 [--people killian ...]

Whoever was recorded for the old game speaks with that recording, read from the player's own copy. Everybody else, who
only ever had text, gets one of our own made voices. Both are made on this computer and stay on it.
"""
import argparse,hashlib,json,re,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from . import owned
from .archive import write
from .build import output
from .source import EXPORT

FOLDER={0x2d:'MaleAdult01Default',0x2e:'FemaleAdult01Default'}
# Two voices blended, how much of the second, and the pace.
CAST={'killian':('am_michael','am_onyx',.35,.98),'gizmo':('am_santa','am_onyx',.4,.9),'tycho':('am_fenrir','am_michael',.4,.97),'morbid':('bm_george','bm_lewis',.45,.94),'saul':('am_adam','am_santa',.3,.96),
 'lars':('am_onyx','am_adam',.45,1.),'marcelle':('af_nicole','af_kore',.75,.97),'sinthia':('af_bella','af_sarah',.5,.97),'trish':('af_heart','af_sky',.4,1.),'sherry':('af_nova','af_alloy',.5,1.04),'vinnie':('am_puck','am_eric',.4,1.06),
 'gustofer':('am_eric','am_onyx',.4,.95),'neal':('am_echo','am_fenrir',.45,.98),'jchidmem':('bm_daniel','am_echo',.5,.92),'jtgengrd':('am_liam','am_adam',.4,1.),'ismarc':('am_puck','am_liam',.55,1.06),'phil':('am_echo','am_puck',.4,1.02),
 'gizguard':('am_onyx','am_santa',.3,1.),'flash':('am_liam','am_puck',.3,1.03),'shark':('am_fenrir','am_onyx',.55,.97),'peasantc':('am_eric','am_michael',.5,1.),'victor':('am_adam','am_puck',.5,1.05),'andrew':('am_michael','am_liam',.5,1.),
 'cougar':('am_fenrir','am_adam',.5,1.),'lenore':('af_alloy','af_river',.5,1.),'boxguard':('am_onyx','am_liam',.5,1.),'barfly':('am_santa','am_eric',.5,.88),'izo':('am_onyx','bm_lewis',.4,.92),'kenji':('am_onyx','am_fenrir',.3,1.),
 'assblow':('am_echo','am_onyx',.4,.97),'carvlead':('am_michael','am_santa',.4,.96)}
MEN,WOMEN=(('am_liam','am_michael',.4,1.),('am_eric','am_echo',.5,1.),('am_adam','am_fenrir',.4,.98)),(('af_sarah','af_nova',.5,1.),('af_kore','af_heart',.5,1.),('af_aoede','af_jessica',.4,1.))
RATE=24000;engine=None

def start():
    global engine,cast
    sys.argv=sys.argv[:1];from ..crosscountry import cast
    engine=cast.actor()
def spoken(text):
    """What is said aloud: no stage directions, no spaced dots."""
    text=re.sub(r'\[[^\]]*\]','',text).replace('$','');text=re.sub(r'(\s*\.){2,}','...',text);return re.sub(r'\s+',' ',text).strip(' "')
def finish(y,cues,path):
    np=cast.np;y=np.concatenate([np.zeros(1200),y,np.zeros(3600)])
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(RATE),'-ac','1','-i','pipe:0','-map_metadata','-1','-c:a','libvorbis','-q:a','4',str(path)+'.ogg'],input=y.astype('<f4').tobytes(),check=True)
    try:mouth=cast.lip(y*1.5,[(a+.05,b+.05,i,w) for a,b,i,w in cues]) if cues else b''
    except Exception:mouth=b''
    Path(str(path)+'.lip').write_bytes(mouth);return round(len(y)/RATE,2)
def one(job):
    path,campaign,script,sex,text,recording=job;np=cast.np;said=spoken(text)
    if not re.search('[a-zA-Z0-9]',said):return finish(np.zeros(RATE//4),[],path)
    phones=engine.tokenizer.phonemize(said,'en-us');index=lambda p:next((i for i,l in cast.MOUTH.items() if p in l),0)
    if recording:
        # The old files call themselves stereo, yet hold one voice at 22050 a second. Played as marked they run twice too fast.
        raw=owned.read(campaign,recording);got=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','acm','-i','pipe:0','-f','s16le','pipe:1'],input=raw,capture_output=True)
        got=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','s16le','-ar','22050','-ac','1','-i','pipe:0','-ar',str(RATE),'-f','f32le','pipe:1'],input=got.stdout,capture_output=True);y=np.frombuffer(got.stdout,'<f4').astype(float)
        if len(y)<RATE//5:raise RuntimeError((recording,got.stderr[-200:]))
        timing=None
    else:
        a,b,blend,speed=CAST.get(script) or (WOMEN if sex else MEN)[int(hashlib.sha1(script.encode()).hexdigest(),16)%3]
        y,rate,timing=engine.create_timed(phones,engine.voices[a]*(1-blend)+engine.voices[b]*blend,speed=speed,is_phonemes=True,lang='en-us');y=np.asarray(y).reshape(-1).astype(float);assert rate==RATE
    cues=[(s,e,index(p),1. if index(p)==2 else .84) for p,s,e in cast.cues_for(engine,phones,y,timing) if index(p) and p.strip()]
    loud=np.sqrt(np.mean(y[np.abs(y)>.01]**2)) if np.any(np.abs(y)>.01) else .1;return finish(np.tanh(.17*y/max(.015,loud))*.62,cues,path)

def make(campaign,people=(),workers=5):
    data=output(campaign);want=json.loads((data.parent/'voices.json').read_text(encoding='utf8'));real={(a,b):c for a,b,c in want['spoken']};store=EXPORT/campaign/'voices';store.mkdir(exist_ok=True,parents=True);jobs={};links=[]
    for stem,script,text,key in want['lines']:
        kinds=sorted({(v,s) for v,s,_ in want['voices'].get(script,[[0x2d,0,'']])});use=real.get(tuple(key)) if key else None
        for voice,sex in kinds:
            mix=CAST.get(script);tag=hashlib.sha1(repr((script,sex if len(kinds)>1 else 0,text,(use,'mono') if use else None,mix)).encode()).hexdigest()[:20];links.append((store/tag,FOLDER.get(voice,'MaleAdult01Default'),stem))
            if not (store/(tag+'.lip')).is_file() and (not people or script in people):jobs[tag]=(str(store/tag),campaign,script if len(kinds)==1 else script+str(sex),sex,text,use)
    print(len({l[0] for l in links}),'different lines,',len(jobs),'to make,',sum(1 for j in jobs.values() if j[5]),'recorded for the old game',flush=True);done=0;length=0
    if jobs:
        with ProcessPoolExecutor(workers,initializer=start) as pool:
            for n in pool.map(one,jobs.values(),chunksize=2):
                done+=1;length+=n
                if done%60==0:print(done,round(length),'s of speech',flush=True)
    # One archive instead of thousands of small files: the game starts faster, and the same words are kept once.
    files={f"sound\\voice\\{want['esp']}\\{folder}\\{stem}{end}":Path(str(source)+end) for source,folder,stem in links for end in ('.ogg','.lip') if Path(str(source)+end).is_file()}
    pack=data/(Path(want['esp']).stem+' - Voices.bsa');names,kept=write(pack,files);print(names//2,'spoken responses in',pack.name,f'{pack.stat().st_size/1e6:.0f} MB',flush=True)
    if len(files)<2*len({(f,s) for _,f,s in links}):print('some are still without a voice',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('campaign');a.add_argument('--people',nargs='*',default=());a.add_argument('--workers',type=int,default=5);a=a.parse_args();make(a.campaign,a.people,a.workers)
