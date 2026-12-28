"""Local performance booth for The Long Haul.

Use the already verified Neon Deduction studio environment and OpenNV's
original synthetic cast. Render new dialogue only. No game voices, service
requests, real-world recordings or model files enter the expansion.
"""
from pathlib import Path
import argparse
import os
import sys
import time
import json
import hashlib
import random
import re

from .records import ROOT,WORK
from .stories import REGIONS,JOBS

DEFAULT=Path.home()/'voice-studio'
STUDIO=Path(os.getenv('OPENNV_VOICE_STUDIO',str(DEFAULT)))
CAST=Path(os.getenv('OPENNV_VOICE_CAST','D:/code/OpenNV/art/voices'))
OUT=WORK/'booth'
STAGE=ROOT/'build/waste-tools/booth'
VOX='7936080b41163874f38610f46f438e2c0757f9fd'
DESIGN='5ecdb67327fd37bb2e042aab12ff7391903235d3'

def prepare():
    STAGE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TORCH_FORCE_WEIGHTS_ONLY_LOAD='1',
        TOKENIZERS_PARALLELISM='false',TQDM_DISABLE='1',TRANSFORMERS_OFFLINE='1',
        PYTHONDONTWRITEBYTECODE='1',TORCH_HOME=str(STAGE/'torch'),HF_HOME=str(STAGE/'hf'),
        TRITON_CACHE_DIR=str(STAGE/'triton'),NUMBA_CACHE_DIR=str(STAGE/'numba'))
    cast=json.loads((CAST/'cast.json').read_text(encoding='utf8'))
    model=json.loads((STUDIO/'Vox/verified.json').read_text(encoding='utf8'))
    if model['repo']!='openbmb/VoxCPM2' or model['revision']!=VOX:raise ValueError('Check the local Vox checkpoint')
    if cast['studio']!='Qwen3-TTS-12Hz-1.7B-VoiceDesign' or cast['revision']!=DESIGN:
        raise ValueError('Expected the original OpenNV design bank')
    return {row['id']:row for row in cast['references']}

def speak(line):
    return line.replace('D.C.?','Dee Cee?').replace('D.C.', 'Dee Cee.').replace('St. Louis','Saint Louis')

AUDITIONS={
   'kit':(1,0,('gale','journey','bramble','slate'),'quiet, dry, weary, speaking to a stranger face to face, a small pause before the warning'),
   'gus':(2,0,('tiller','ledger','flint','caliper'),'rough and tired, a private joke, slight chuckle, dry emphasis on the last two words'),
}
def audition():
    for key,(n,i,roles,direction) in AUDITIONS.items():
        for j,voice in enumerate(roles):
            line=JOBS[n-1].lines(REGIONS[n-1])[i][1]
            yield key+'-'+voice,voice,speak(line),direction,1013+n*7+j,False
    for key,(n,i,roles,direction) in AUDITIONS.items():
        for j,voice in enumerate(roles[:2]):
            line=JOBS[n-1].lines(REGIONS[n-1])[i][1]
            yield key+'-'+voice+'-match',voice,speak(line),'',307+n*7+j,True

ACTORS=(
  ('journey','quiet, dry, weary, speaking to a stranger face to face'),
  ('ledger','rough and tired, intimate, unhurried, dry humor'),
  ('bramble','young, a little out of breath, focused on listening'),
  ('tiller','old, gravelly, warm, reflective, soft southern drawl'),
  ('thimble','low and conspiratorial, speaking to a customer across a counter'),
  ('flint','working man, low and hoarse, alert, giving directions'),
  ('slate','tired, worried, holding her voice steady, close and personal'),
  ('silt','young, quietly incredulous, steady pace, soft worn out voice'),
)
INTENT=('a private warning, eyes on the driver','a tense warning, keep your voice low',
        'telling a stranger about a problem, leave room for a reply','explaining the way in plain English',
        'a flicker of surprise, thinking aloud','relieved, letting go of the tension',
        'contained anger, very quiet','remembering something good with a slight smile',
        'hurt, disappointed, trying to keep quiet')
READS={
  (1,0):('quiet, dry, weary, speaking to a stranger face to face, a small pause before the warning',1021,False),
  (2,0):('rough and tired, a private joke, slight chuckle, dry emphasis on the last two words',1028,False),
  (7,5):('quietly counting, suddenly relieved, a shaky breath and a tearful smile',6268,False),
}
# Refer back to a directed take by the same designed actor for accent and
# delivery. Always create these pickups *after* their anchors in a clean build.
MATCH={1:(0,(7,)),2:(0,(4,5,7,8)),3:(2,(3,4)),4:(2,(6,)),
       5:(0,(6,7)),6:(5,(0,2,6)),7:(0,(2,3,7)),8:(1,(2,6))}
# Resident dialogue shares the route quest but uses separate native INFO slots.
# An authored anchor per role keeps the delivery consistent across branches.
ROOM_READS={}
def lines(only=()):
    from .residents import RESIDENTS
    from .witnesses import cast_rows
    for r,j,first in cast_rows():
        n=r.number
        anchor=22 if first==20 else 30
        for i,(_,sentence) in enumerate(j.lines(),first):
            if only and 'street' not in only and f'{n}.{i}' not in only:continue
            direction,seed,match=ROOM_READS.get((n,i),
                (j.direction if i==anchor else '',24019+n*41+i*179,
                 False if i==anchor else f'line-{n}-{anchor}'))
            yield f'line-{n}-{i}',j.role,speak(sentence),direction,seed,match
    for r,j in zip(REGIONS,RESIDENTS,strict=True):
        for i,(_,sentence) in enumerate(j.lines(),10):
            if only and 'rooms' not in only and f'{r.number}.{i}' not in only:continue
            n=r.number
            key=(n,i)
            voice=j.role
            direction,seed,match=ROOM_READS.get(key,
                (j.direction if i==12 else '',17023+n*13+i*297,
                 False if i==12 else f'line-{n}-12'))
            yield f'line-{n}-{i}',voice,speak(sentence),direction,seed,match
    for r,j,(role,tone) in zip(REGIONS,JOBS,ACTORS,strict=True):
        for i,(_,sentence) in enumerate(j.lines(r)):
            if only and str(r.number) not in only and f'{r.number}.{i}' not in only:continue
            key=(r.number,i)
            direction,seed,match=READS.get(key,(tone+', '+INTENT[i],5900+29*r.number+i*7,False))
            anchor,corrections=MATCH[r.number]
            if i in corrections:
                direction,seed,match='',8301+r.number*51+i*7,f'line-{r.number}-{anchor}'
            yield f'line-{r.number}-{i}',role,speak(sentence),direction,seed,match

def render(rows,steps=12,device='cuda',resume=False):
    refs=prepare()
    import numpy as np, soundfile as sf, torch
    from voxcpm import VoxCPM
    torch.set_num_threads(4)
    if device=='cuda' and (not torch.cuda.is_available() or torch.cuda.mem_get_info()[0]<7.5*2**30):
        raise RuntimeError('Busy GPU')
    voice=VoxCPM(str(STUDIO/'Vox'),enable_denoiser=False,zipenhancer_model_path=None,optimize=False,device=device)
    rate=voice.tts_model.sample_rate
    print('Offline booth',rate,len(refs),'designed voices',flush=True)
    if rate!=48000:raise ValueError(rate)
    with torch.inference_mode():
        for tag,role,line,direction,seed,match in sorted(rows,key=lambda x:isinstance(x[-1],str)):
            if not re.fullmatch('[a-zA-Z0-9-]+',tag):raise ValueError(tag)
            row=refs[role]
            ref=CAST/(role+'.wav')
            if not re.fullmatch('[a-z]+',role) or not ref.is_file():raise ValueError(role)
            path=OUT/(tag+'.wav')
            meta=path.with_suffix('.json')
            signature=dict(revision=VOX,design=DESIGN,name=role,seed=seed,direction=direction,
                           text=line,match=match,steps=steps,reference=hashlib.sha256(ref.read_bytes()).hexdigest())
            text=f'({direction}){line}' if direction else line
            start=time.monotonic()
            random.seed(seed)
            np.random.seed(seed)
            torch.manual_seed(seed)
            kw={'reference_wav_path':str(ref)}
            if isinstance(match,str):
                base=OUT/(match+'.wav')
                prior=json.loads(base.with_suffix('.json').read_text())
                if prior['name']!=role or prior['sha256']!=hashlib.sha256(base.read_bytes()).hexdigest():
                    raise ValueError('Reference mismatch '+match)
                signature['prompt']=prior['sha256']
                kw.update(prompt_wav_path=str(base),prompt_text=prior['text'])
            elif match:kw.update(prompt_wav_path=str(ref),prompt_text=row['text'])
            if resume and meta.is_file() and path.is_file():
                old=json.loads(meta.read_text())
                if all(old.get(k)==v for k,v in signature.items()) and old.get('sha256')==hashlib.sha256(path.read_bytes()).hexdigest():
                    continue
            print('Recording',tag,role,device,flush=True)
            audio=voice.generate(text=text,cfg_value=2.,inference_timesteps=steps,max_len=max(260,len(line)*3),
                                 retry_badcase=False,**kw)
            a=np.asarray(audio).reshape(-1)
            if not np.isfinite(a).all() or np.max(np.abs(a))<.002:
                raise RuntimeError('Silent take '+tag)
            sf.write(path,a,rate,subtype='PCM_16')
            log={**signature,'engine':'VoxCPM2','device':device,'seconds':len(a)/rate,
                  'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
            meta.write_text(json.dumps(log,indent=2))
            print(tag,round(len(a)/rate,2),'s in',round(time.monotonic()-start,1),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audition',action='store_true')
    ap.add_argument('--steps',type=int,default=12)
    ap.add_argument('--device',choices=('cpu','cuda'),default='cuda')
    ap.add_argument('--resume',action='store_true')
    ap.add_argument('lines',nargs='*')
    a=ap.parse_args()
    render(audition() if a.audition else lines(a.lines),a.steps,a.device,a.resume)
