"""Conform the selected booth takes to TTW. No guide audio in the result.

A monotonic phone alignment favours vowel energy, voiced consonants, noise
bands for fricatives, closures and transcribed pauses. Visemes and jaw share
the actual audio clock. This is an acoustic estimate, not motion capture.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import sys
import subprocess
import wave
from pathlib import Path
from .booth import OUT,lines,DESIGN,VOX
from .stories import JOBS,REGIONS
from .residents import RESIDENTS
from .identity import sound
from .cast import MOUTH,RATE,lip,np
from .records import WORK
from kokoro_onnx.tokenizer import Tokenizer

def clean(path):
    with wave.open(str(path)) as f:
        assert f.getframerate()==48000 and f.getnchannels()==1 and f.getsampwidth()==2
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2')/32768.
    # Low cut and rolloff before downsampling. Retain the voiced cut-ins
    # and breaths. Only trim the silence at the very ends.
    x-=np.mean(x)
    hz=np.fft.rfftfreq(len(x),1/48000)
    response=np.interp(hz,[0,38,82,130,320,800,2600,4200,7300,10000,11000],
                         [0,0,.86,1.04,.92,.99,1.03,.96,.79,.39,0])
    y=np.fft.irfft(np.fft.rfft(x)*response,len(x))[::2]
    envelope=np.sqrt(np.convolve(y*y,np.ones(96)/96,'same'))
    hot=np.flatnonzero(envelope>max(.0014,.008*np.max(envelope)))
    if len(hot)<1200:raise ValueError('Brief or empty take '+path.name)
    start,end=max(0,hot[0]-1740),hot[-1]+3420
    y=y[start:end].copy()
    # Reference the active speech so silences, stutters and pauses never
    # amplify a line. Retain a peak margin for the game engine and Vorbis.
    gain=.121/np.sqrt(np.mean(y[envelope[start:end]>.006]**2))
    y=.72*np.tanh(y*min(12,gain)/.72)
    ramp=.5-.5*np.cos(np.linspace(0,math.pi,132))
    y[:132]*=ramp
    y[-132:]*=ramp[::-1]
    # The lamplighter's first read contains two long silent edits.
    # Preserve all breaths and the complete spoken phrases, including
    # their original pitch and pace. Align the mouth to the final cut.
    if path.stem=='line-7-22':
        for i in reversed(np.flatnonzero(np.diff(hot)>RATE*.94)):
            a=hot[i]-start+int(RATE*.21)
            b=hot[i+1]-start-int(RATE*.23)
            y[a-132:a]*=ramp[::-1]
            y[b:b+132]*=ramp
            y=np.r_[y[:a],y[b:]]
    y=np.pad(y,(1240,4050))
    if not np.isfinite(y).all() or not RATE*.8<len(y)<RATE*18:raise ValueError(path)
    return y

def features(y):
    size=480
    chunks=np.lib.stride_tricks.sliding_window_view(np.pad(y,size//2),size)[::240]
    power=np.abs(np.fft.rfft(chunks*np.hanning(size)))**2
    total=np.sum(power,axis=1)
    energy=np.sqrt(np.mean(chunks**2,axis=1))
    loud=np.clip(np.log1p(energy*80)/2.46,0,1)
    voiced=np.sqrt(np.sum(power[:,2:21],axis=1)/np.maximum(total,.028))
    sibilant=np.sqrt(np.sum(power[:,70:200],axis=1)/np.maximum(total,.028))
    voiced*=np.minimum(1,150*energy)
    sibilant*=np.minimum(1,210*energy)
    return loud,voiced,sibilant

def visemes(phonemes,y):
    e,v,s=features(y)
    n=len(e)
    kind={
        'vowel':(10,1.9*(1-e)+.76*(1-v)),
        'liquid':(7,(1-v)+.36*(1-e)),
        'fric':(7,1.38*(1-s)+.53*v),
        'stop':(5,.73*v+.47*e),
        'break':(22,3*e+1.4*v+.4*s),
        'glue':(2,.7*e+.56*v),
    }
    seq=[]
    stress=False
    for c in phonemes:
        if c in 'ˈˌ':
            stress=True
            continue
        idx=next((j for j,letters in MOUTH.items() if c in letters),0)
        if not idx and c not in ' .,!?:;':continue
        category=('break' if c in '.,!?:;' else 'glue' if c==' ' else
                  'fric' if c in 'sʃzfvθðʒ' else 'stop' if c in 'pbtkgdɡ' else
                  'liquid' if c in 'lɹwɚmrnjŋ' else 'vowel')
        if category=='glue' and (not seq or seq[-1][1]=='break'):continue
        duration,cost=kind[category]
        if category=='vowel':
            if stress:duration*=1.34
            stress=False
        seq.append((idx,category,duration,cost))
    while seq and seq[-1][0]==0:seq.pop()
    first,last=np.flatnonzero(e>.26)[[0,-1]]
    start=max(0,first-4)
    stop=min(n,last+6)
    length=stop-start
    scale=length/sum(z[2] for z in seq)
    # Viterbi search with a per-phone duration prior. The trace can touch
    # every frame only once. Backtracking stops exactly at the first phone.
    score=np.full(length+1,np.inf)
    score[0]=0
    steps=[]
    for idx,category,dt,cost in seq:
        pred=dt*scale
        gap=category in ('glue','break')
        high=min(length,int(pred*2.75)+4+(77 if gap else 0))
        durations=np.arange(0 if gap else 1,high+1)
        prior=(durations-pred)**2/max(2,pred*(10.5 if gap else 2.95))
        if gap:prior=np.minimum(prior,5+durations*.052)
        cumulative=np.cumsum([0,*cost[start:stop]])
        values=np.arange(length+1)[None,:]-durations[:,None]
        choices=score[values]+prior[:,None]+cumulative[None,:]-cumulative[values]
        choices[values<0]=np.inf
        best=choices.argmin(axis=0)
        score=choices[best,np.arange(length+1)]
        steps.append(durations[best])
    if not math.isfinite(score[-1]):raise ValueError(phonemes)
    cues=[]
    end=length
    for (idx,_,_,_),lookup in zip(seq[::-1],steps[::-1]):
        begin=end-lookup[end]
        if idx:cues.append(((begin+start)/100,(end+start)/100,idx,1.0 if idx==2 else .81))
        end=begin
    assert end==0 and len(cues)>7
    return cues[::-1]

def conform(only=(),check=False):
    engine=Tokenizer()
    entries=[]
    for name,role,text,direction,seed,match in lines(only):
        source=OUT/(name+'.wav')
        row=json.loads(source.with_suffix('.json').read_text())
        if (row['text'],row['name'],row['seed'],row['revision'],row['design'],row['direction'],row['match'])!=(
                     text,role,seed,VOX,DESIGN,direction,match):raise RuntimeError('Stale recording '+name)
        if row['sha256']!=hashlib.sha256(source.read_bytes()).hexdigest():raise ValueError('Unverified recording '+name)
        y=clean(source)
        phones=engine.phonemize(text,'en-us')
        cues=visemes(phones,y)
        _,n,i=name.split('-')
        from .witnesses import WITNESSES,TRADERS
        r,j=REGIONS[int(n)-1],(JOBS,RESIDENTS,WITNESSES,TRADERS)[int(i)//10][int(n)-1]
        dst=sound(r,j,int(i))
        data=lip(y*1.25,cues)
        assert len(data)>430
        if not check:
            dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(RATE),'-ac','1',
                            '-i','pipe:0','-map_metadata','-1','-c:a','libvorbis','-q:a','6',str(dst.with_suffix('.ogg'))],
                           input=y.astype('<f4').tobytes(),check=True)
            dst.with_suffix('.lip').write_bytes(data)
        entries.append((name,round(len(y)/RATE,2),len(cues),len(data)))
        if int(i) in (8,17) or only:print(j.lead,entries[-1],flush=True)
    print('Lines, seconds, lip keys',len(entries),round(sum(x[1] for x in entries),1),sum(x[2] for x in entries))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('ids',nargs='*')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    conform(args.ids,args.check)
