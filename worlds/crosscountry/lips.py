"""Mouth movement for a spoken line, as the game's FaceGen .lip files hold it."""
import re
import struct
import numpy as np

rate=24000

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
