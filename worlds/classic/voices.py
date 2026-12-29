"""Give the people of the old towns their voices: python -m worlds.classic.voices fallout-1 [--people killian ...]

Whoever was recorded for the old game speaks with that recording, read from the player's own copy. Everybody else, who
only ever had text, gets one of our own made voices. Both are made on this computer and stay on it. Without the voice
model those lines are silent for as long as they take to read.
"""
import argparse,hashlib,json,re,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from importlib.util import find_spec
from pathlib import Path
import numpy as np
from . import core,owned
from .archive import write
from .build import output
from .source import EXPORT
from .target import sources
from ..home import TOOLS

# Quick stand-ins for the voices of the shared cast, until a line has been recorded in the studio: two blended, how much of the second, the pace.
QUICK={'journey':('af_nicole','af_kore',.75,.97),'button':('af_heart','af_sky',.4,1.),'wrench':('am_puck','am_liam',.55,1.06),'silt':('am_liam','am_puck',.3,1.03),'relay':('bm_daniel','am_echo',.5,.92),
 'circuit':('af_alloy','af_river',.5,1.),'ash':('am_santa','am_onyx',.4,.9),'willow':('af_nova','af_alloy',.5,1.04)}
RATE=24000;engine=cast=None;MODEL=TOOLS
READ=.36     # seconds somebody needs for one word

def start():
    global engine,cast
    sys.argv=sys.argv[:1]
    if not able():return
    from ..crosscountry import cast
    engine=cast.actor()
def able():
    """Whether the voice model and what runs it are here."""
    return all((MODEL/n).is_file() for n in ('kokoro-v1.0.onnx','voices-v1.0.bin')) and all(find_spec(n) for n in ('kokoro_onnx','onnxruntime'))
def spoken(text):
    """What is said aloud: no stage directions, no spaced dots."""
    text=re.sub(r'\[[^\]]*\]','',text).replace('$','');text=re.sub(r'(\s*\.){2,}','...',text);return re.sub(r'\s+',' ',text).strip(' "')
def finish(y,cues,path):
    y=np.concatenate([np.zeros(1200),y,np.zeros(3600)])
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(RATE),'-ac','1','-i','pipe:0','-map_metadata','-1','-c:a','libvorbis','-q:a','4',str(path)+'.ogg'],input=y.astype('<f4').tobytes(),check=True)
    try:mouth=cast.lip(y*1.5,[(a+.05,b+.05,i,w) for a,b,i,w in cues]) if cues else b''
    except Exception:mouth=b''
    Path(str(path)+'.lip').write_bytes(mouth);return round(len(y)/RATE,2)
def one(job):
    path,campaign,role,take,text,recording=job;said=spoken(text)
    if not re.search('[a-zA-Z0-9]',said):return finish(np.zeros(RATE//4),[],path)
    if not engine and not recording and not take:return finish(np.zeros(int(RATE*READ*(1+len(said.split())))),[],path)
    phones=engine.tokenizer.phonemize(said,'en-us') if engine else '';index=lambda p:next((i for i,l in cast.MOUTH.items() if p in l),0)
    if recording:
        # The old files call themselves stereo, yet hold one voice at 22050 a second. Played as marked they run twice too fast.
        raw=owned.read(campaign,recording);got=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','acm','-i','pipe:0','-f','s16le','pipe:1'],input=raw,capture_output=True)
        got=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','s16le','-ar','22050','-ac','1','-i','pipe:0','-ar',str(RATE),'-f','f32le','pipe:1'],input=got.stdout,capture_output=True);y=np.frombuffer(got.stdout,'<f4').astype(float)
        if len(y)<RATE//5:raise RuntimeError((recording,got.stderr[-200:]))
        timing=None
    elif take:
        got=subprocess.run(['ffmpeg','-nostdin','-v','error','-i',take,'-ac','1','-ar',str(RATE),'-f','f32le','pipe:1'],capture_output=True);y=np.frombuffer(got.stdout,'<f4').astype(float);timing=None
        if len(y)<RATE//5:raise RuntimeError((take,got.stderr[-200:]))
    else:
        a,b,blend,speed=QUICK.get(role) or cast.STREET[role]
        y,rate,timing=engine.create_timed(phones,engine.voices[a]*(1-blend)+engine.voices[b]*blend,speed=speed,is_phonemes=True,lang='en-us');y=np.asarray(y).reshape(-1).astype(float);assert rate==RATE
    cues=[(s,e,index(p),1. if index(p)==2 else .84) for p,s,e in cast.cues_for(engine,phones,y,timing) if index(p) and p.strip()] if engine else []
    loud=np.sqrt(np.mean(y[np.abs(y)>.01]**2)) if np.any(np.abs(y)>.01) else .1;return finish(np.tanh(.17*y/max(.015,loud))*.62,cues,path)

def take(store,role,text):
    """Where the studio keeps its recording of these words in this voice."""
    return store/'studio'/(hashlib.sha1(repr((role,spoken(text))).encode()).hexdigest()[:20]+'.wav')
def script_for_studio(campaign):
    """Every line that no actor recorded, once for each voice that says it."""
    data=output(campaign);want=json.loads((data.parent/'voices.json').read_text(encoding='utf8'));real={(a,b) for a,b,c in want['spoken']};store=EXPORT/campaign/'voices';rows={}
    for stem,script,text,key in want['lines']:
        if key and tuple(key) in real or not re.search('[a-zA-Z0-9]',spoken(text)):continue
        for sex in {s for _,s,_ in want['voices'].get(script,[[0x2d,0,'']])}:
            role=core.voice(campaign,script,sex);w=take(store,role,text);rows[str(w)]=dict(path=str(w),voice=role,text=spoken(text),script=script,seed=int(w.stem[:7],16))
    return store,list(rows.values())
def folders():
    """The folder the game looks in for each kind of voice, a ghoul's or a child's as well."""
    return {i:dict(row)[b'EDID'].strip(b'\0').decode('cp1252') for i,row in next(sources()).named(b'VTYP')}
def make(campaign,people=(),workers=5):
    data=output(campaign);want=json.loads((data.parent/'voices.json').read_text(encoding='utf8'));real={(a,b):c for a,b,c in want['spoken']};store=EXPORT/campaign/'voices';store.mkdir(exist_ok=True,parents=True);jobs={};links=[];folder=folders()
    for stem,script,text,key in want['lines']:
        kinds=sorted({(v,s) for v,s,_ in want['voices'].get(script,[[0x2d,0,'']])});use=real.get(tuple(key)) if key else None
        for voice,sex in kinds:
            role=core.voice(campaign,script,sex);wav=take(store,role,text);wav=wav if wav.is_file() and not use else None
            silent=not use and not wav and not able()
            # All that nobody can speak yet and that takes as long to read is one silence.
            sound=('silence',len(spoken(text).split())) if silent else (None if use else role,text,(use,'mono') if use else None,bool(wav),*(() if able() else ('no model',)))
            tag=hashlib.sha1(repr(sound).encode()).hexdigest()[:20];links.append((store/tag,folder[voice],stem))
            if not (store/(tag+'.lip')).is_file() and (not people or script in people):jobs[tag]=(str(store/tag),campaign,role,str(wav) if wav else None,text,use)
    print(len({l[0] for l in links}),'different lines,',len(jobs),'to make,',sum(1 for j in jobs.values() if j[5]),'recorded for the old game,',sum(1 for j in jobs.values() if j[3]),'in the studio',flush=True);done=0;length=0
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
