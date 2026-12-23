"""Produce original spoken performances, matched captions and FaceGen lip files locally.

No voice samples, remote speech service or game dialogue are used. The voice
model is only a build dependency. Run this module in a fresh Python process.
"""
import argparse
import hashlib
import sys
import subprocess
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]
DEPS=BASE/'build/waste-tools'
sys.path[:0]=[str(DEPS/'py'),str(BASE/'easy-pete')]
import numpy as np
import onnxruntime as rt
from kokoro_onnx import Kokoro
from voice import lip
from .stories import JOBS,REGIONS
from .identity import sound

RATE=24000
MOUTH={
  2:'pbm',3:'fv',4:'θð',5:'ɹrɚɝ',6:'wʊuoʷ',7:'ldnt',8:'szʒʃtʃʤ',
  9:'ŋkgxh',10:'æɑɐaʌ',11:'ɛeə',12:'iɪjɨ',13:'ɔɒ',14:'ɑɡ'
}

def actor():
    model=DEPS/'kokoro-v1.0.onnx'
    voices=DEPS/'voices-v1.0.bin'
    for path,key in ((model,'7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5'),
                     (voices,'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d')):
        with path.open('rb') as f:
            check=hashlib.file_digest(f,'sha256').hexdigest()
        if check!=key:raise ValueError((path,check))
    o=rt.SessionOptions()
    o.inter_op_num_threads=1
    o.intra_op_num_threads=3
    o.add_session_config_entry('session.intra_op.allow_spinning','0')
    session=rt.InferenceSession(str(model),o,providers=['CPUExecutionProvider'])
    return Kokoro.from_session(session,str(voices))

def cues_for(engine,phonemes,samples,timing):
    if timing:
        return [(x.phoneme,x.start,x.end) for x in timing]
    # Older exports lack token durations. Distribute phonetic weights over
    # integrated vocal activity and let lip() gate the jaw during pauses.
    sizes=[(1.6 if c in 'oəɛʊɐɒaeiouɪɑæʌɹ' else .3 if c in ' ˈːˌ,' else .8) for c in phonemes]
    grid=np.linspace(0,len(samples)/RATE,len(samples)//240+1)
    energy=np.array([np.mean(abs(b)) for b in np.array_split(samples,len(grid)-1)])
    time=np.cumsum([0,*np.clip(np.sqrt(energy)*5,.065,1)])
    steps=np.interp(np.cumsum([0,*sizes])/sum(sizes),time/time[-1],grid)
    return list(zip(phonemes,steps,steps[1:]))

# Local low-latency cast for playtesting dialogue before the directed takes
# are conformed. Keep one voice per role across all branches.
STREET={
    'caliper':('am_onyx','am_eric',.39,.96),
    'clover':('af_nova','af_sarah',.45,1.02),
    'fern':('af_kore','af_jessica',.29,.94),
    'brass':('am_echo','am_adam',.42,.97),
    'gale':('af_river','af_alloy',.31,.96),
    'thimble':('af_sky','af_bella',.45,1.02),
    'rookery':('am_santa','am_onyx',.43,.94),
    'kettle':('am_puck','am_fenrir',.31,1.02),
    'pepper':('af_sarah','af_aoede',.45,.94),
    'bramble':('af_heart','af_nova',.22,1.03),
    'chalk':('am_michael','am_echo',.26,.96),
    'tiller':('am_fenrir','am_adam',.31,.96),
    'slate':('af_aoede','af_kore',.4,.95),
    'ledger':('am_eric','am_liam',.34,1.02),
    'flint':('am_liam','am_michael',.38,.98),
    'rill':('af_jessica','af_river',.32,1.),
}

def perform(engine,r,j,i,sentence,save=True,*,mix=None):
    a,b,blend,speed=j.mix if mix is None else mix
    voice=engine.voices[a]*(1-blend)+engine.voices[b]*blend
    spoken=sentence.replace('D.C.?','Dee Cee?').replace('D.C.','Dee Cee.').replace('Culvert Nine','Culvert nine')
    phonemes=engine.tokenizer.phonemize(spoken,'en-us')
    speed*= (.98,.94,1.035,1.02,1.,.98,.96,1.0,.96)[i%10]
    raw,rate,timing=engine.create_timed(phonemes,voice,speed=speed,is_phonemes=True,
                                      sentence_pause=.18,clause_pause=.087)
    if rate!=RATE or not RATE*.75<len(raw)<RATE*17 or not np.isfinite(raw).all():raise ValueError(sentence)
    cues=[]
    for phon,start,stop in cues_for(engine,phonemes,raw,timing):
        index=next((idx for idx,letters in MOUTH.items() if phon in letters),0)
        if index and phon.strip():cues.append((.065+start,.065+stop,index,1. if index==2 else .84))
    waves=np.pad(raw.astype(float),(1560,5520))
    freqs=np.fft.rfftfreq(len(waves),1/RATE)
    eq=np.interp(freqs,[0,45,85 if not j.female else 128,220,390,950,2550,5240,8000,11400,12000],
                 [0,0,.97,1.09,.87,.96,1.08,.97,.75,.1,0])
    dry=np.fft.irfft(np.fft.rfft(waves)*eq,len(waves))
    body=np.sqrt(np.mean(dry**2))
    y=np.tanh(.143*dry/max(.015,body))
    y*=.602
    if save:
        dst=sound(r,j,i)
        dst.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(rate),'-ac','1',
                        '-i','pipe:0','-map_metadata','-1','-c:a','libvorbis','-q:a','5',str(dst.with_suffix('.ogg'))],
                       input=y.astype('<f4').tobytes(),check=True)
        dst.with_suffix('.lip').write_bytes(lip(y*1.55,cues))
    print(f'{r.number}.{i} {j.lead} {len(y)/RATE:.2f}s {len(cues)} cues',flush=True)
    return y

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--street',action='store_true',help='Audition the street witnesses and traders')
    ap.add_argument('ids',nargs='*',help='e.g. 1.0 2.1, or leave empty for the full script')
    args=ap.parse_args()
    model=actor()
    print('Timing source', 'native token durations' if model.has_timings else 'acoustic estimate')
    if args.street:
        from .witnesses import cast_rows
        for r,w,start in cast_rows():
            for i,(_,s) in enumerate(w.lines(),start):
                if not args.ids or f'{r.number}.{i}' in args.ids:perform(model,r,w,i,s,mix=STREET[w.role])
    else:
        for r,j in zip(REGIONS,JOBS):
            for i,(_,s) in enumerate(j.lines(r)):
                if not args.ids or f'{r.number}.{i}' in args.ids:perform(model,r,j,i,s)
