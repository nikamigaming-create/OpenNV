"""Mouth movement for a spoken line, as the game's FaceGen .lip files hold it."""
import re
import struct
import numpy as np

rate=24000
# Which of the game's mouth shapes a spoken sound makes.
MOUTH={
  2:'pbm',3:'fv',4:'θð',5:'ɹrɚɝ',6:'wʊuoʷ',7:'ldnt',8:'szʒʃtʃʤ',
  9:'ŋkgxh',10:'æɑɐaʌ',11:'ɛeə',12:'iɪjɨ',13:'ɔɒ',14:'ɑɡ'
}

def cues_for(phonemes,samples,timing=()):
    """When each sound of a line is said: as the voice model tells, or guessed from how loud the line is."""
    if timing:
        return [(x.phoneme,x.start,x.end) for x in timing]
    # Older exports lack token durations. Distribute phonetic weights over
    # integrated vocal activity and let lip() gate the jaw during pauses.
    sizes=[(1.6 if c in 'oəɛʊɐɒaeiouɪɑæʌɹ' else .3 if c in ' ˈːˌ,' else .8) for c in phonemes]
    grid=np.linspace(0,len(samples)/rate,len(samples)//240+1)
    energy=np.array([np.mean(abs(b)) for b in np.array_split(samples,len(grid)-1)])
    time=np.cumsum([0,*np.clip(np.sqrt(energy)*5,.065,1)])
    steps=np.interp(np.cumsum([0,*sizes])/sum(sizes),time/time[-1],grid)
    return list(zip(phonemes,steps,steps[1:]))

def lip(samples,cues):
    # Calibrated from the actual native jaw and the matching WASAPI waveforms.
    # The system begins evaluating phonemes before audible speech, and a 30 Hz
    # source drifts by a half-second over the longer Strip reply on this host.
    hz,preroll=25.1,.205
    n=round((len(samples)/rate+preroll)*hz)+4
    time=np.arange(n)/hz-preroll
    keys=np.zeros((n,33),dtype='<f4')
    for start,end,index,weight in cues:
        distance=np.maximum(start+.028-time,time-end+.029)
        keys[:,index]=np.maximum(keys[:,index],weight*np.clip(1-distance/.066,0,1))
    # Reconcile viseme motion with the acoustic envelope, including pauses.
    energy=np.array([np.mean(abs(samples[max(0,i-440):i+440])) if 0<i<len(samples) else 0
                     for i in np.rint(time*rate).astype(int)])
    power=np.clip((energy-.004)/.105,0,1)
    keys[:,:16]*=np.clip(power[:,None]*1.8,0,1)
    # No jaw movement for non-vocal sounds at the end of the line.
    speech=time<max(b for _,b,_,_ in cues)+.075
    keys[:,0]=np.maximum(keys[:,0],power*.55*(1-keys[:,2])*speech)
    keys[:,:16]/=np.maximum(1,np.sum(keys[:,:16],axis=1)[:,None]/1.25)
    raw=struct.pack('<Ii',n,0)+keys.tobytes()
    encoded=re.sub(b'\0+',lambda m:struct.pack('<BH',0,len(m[0])),raw)
    return struct.pack('<III',1,len(raw)+16,1)+encoded
