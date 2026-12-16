"""Original 25.4s stereo score and engine/radio foley. No external recordings."""
from pathlib import Path
import argparse, json, math, wave
import numpy as np

R=48000
LENGTH=762/30
BEATS=[0.,3.6,6.4,10.4,14.6,17.633333,21.966667,LENGTH]
N=round(R*LENGTH)
T=np.arange(N,dtype=np.float32)/R
RNG=np.random.default_rng(728355)
LEFT=np.zeros(N,dtype=np.float32)
RIGHT=np.zeros(N,dtype=np.float32)


def smooth(t,a,b):
    x=np.clip((t-a)/(b-a),0,1)
    return x*x*(3-2*x)


def note(s,midi,decay,amt,pan=0.,kind="pluck", seconds=2.7):
    at=round(R*s)
    n=min(N-at,round(R*seconds))
    t=np.arange(n,dtype=np.float64)/R
    freq=440*2**((midi-69)/12.)
    w=2*np.pi*freq
    if kind=="pluck":
        partials=(.65,.27,.17,.115,.071,.051,.039,.018)
        envelope=np.exp(-t/decay)*smooth(t,0,.004)
        tremolo=np.sin(t*2*np.pi*4.8)*.002
        v=sum(k*np.sin(w*(j+1)*(t+tremolo*.054)+.28*j)*np.exp(-j*t*.51)
              for j,k in enumerate(partials))*envelope
        v += .07*RNG.standard_normal(n)*np.exp(-t/.023)*envelope
    else:
        envelope=smooth(t,0,.16)*np.exp(-t/decay)
        freqmod=np.sin(t*2*np.pi*3.4)*.056
        v=(.73*np.sin(w*t+freqmod)+.15*np.sin(2*w*t+.18+freqmod)
           +.082*np.sin(3*w*t+.18)+.045*np.sin(5*w*t))*envelope
    for delay,gain,space in [(0,1,pan),(.17,.13,-pan),(.29,.102,.65+pan*.25),(.48,.048,-.74+pan*.2)]:
        start=at+round(R*delay)
        sl=min(n,N-start)
        if sl>0:
            l=math.sqrt(.5*(1-space));r=math.sqrt(.5*(1+space))
            LEFT[start:start+sl]+=v[:sl]*amt*gain*l
            RIGHT[start:start+sl]+=v[:sl]*amt*gain*r


def noise(rate):
    qs=round(LENGTH*rate)+2
    return np.interp(T,np.arange(qs)/rate,RNG.standard_normal(qs)).astype(np.float32)


def filtered_noise():
    g=noise(411)*.74+noise(1128)*.19+noise(94)*.31
    return g/(max(.0001,np.std(g)))


def contents():
    progress=np.interp(T,BEATS,[.53,.76,.61,.95,.56,.47,.51,.29])
    rate=29.5+28*progress+3*noise(2.0)
    phase=np.cumsum(rate.astype(np.float64))*2*np.pi/R
    grit=(.45*np.sin(phase)+.34*np.sin(phase*2-.15)+.24*np.sin(phase*3.02+.34)
          +.19*np.sin(phase*4.01))
    tire=filtered_noise()
    free=filtered_noise()
    edge=dict()
    for at in (3.6,6.4,10.4,14.6,17.63333,21.966):
        edge[at]=np.exp(-((T-at)/.092)**2)
    under=smooth(T,0,.65)*(1-.90*smooth(T,22.6,25.1))
    road=tire*under*(.017+.022*progress)
    engine=grit*under*(.040+.057*progress)*(1-.79*np.exp(-((T-11.9)/1.50)**2))
    leftwind=noise(153)*.50+noise(32)*.49
    rightwind=noise(158)*.50+noise(35)*.49
    wind=.01+.016*smooth(T,6.5,10.4)-.016*smooth(T,14.4,18)
    radio=(noise(775)*.025+noise(4500)*.009)*(np.exp(-((T-15.3)/.18)**2)+.6*np.exp(-((T-16.2)/.12)**2))
    for k,v in edge.items():
        road+=.018*free*v
    LEFT[:]+=engine*(.87+.13*np.sin(T*1.27))+road*.75+leftwind*wind+radio*.5
    RIGHT[:]+=engine*(.87-.13*np.sin(T*1.27))+road*.94+rightwind*wind+radio*.97
    for at,f in [(0,38),(3.5,38),(6.65,34),(8.8,36),(10.84,33),(14.72,31),(17.67,34),(21.85,38),(23.21,26)]:
        note(at,f,1.27,.13,kind="bass",seconds=3.4)
    for at,f,amp,pan in [
        (.33,62,.175,-.28),(1.16,57,.146,.17),(2.14,65,.12,-.36),(2.98,60,.107,.13),
        (3.64,62,.193,-.21),(4.60,69,.133,.31),(5.24,65,.126,-.12),(6.08,64,.11,.35),
        (6.64,55,.167,-.36),(7.88,60,.12,.37),(9.15,62,.175,-.27),(10.42,67,.153,.21),
        (11.25,69,.098,-.26),(11.88,65,.116,.37),(12.48,60,.126,-.13),(13.64,62,.15,.15),
        (15.15,55,.14,-.35),(15.87,58,.105,.31),(16.75,57,.125,.18),
        (17.68,62,.149,-.26),(18.94,65,.110,.21),(19.79,69,.123,.26),
        (21.79,62,.18,-.28),(22.48,57,.128,.21),(23.13,50,.17,-.15),(23.9,62,.078,.29)]:
        note(at,f,.58,amp,pan)
    left,right=LEFT.copy(),RIGHT.copy()
    only=1-smooth(T,24.50,LENGTH)
    stereo=np.column_stack((left*only,right*only))
    pk=np.max(np.abs(stereo))
    out=np.asarray(np.clip(stereo*.72/max(.0001,pk),-1,1)*32767,dtype="<i2")
    print("CROSSING_SCORE_SECONDS",LENGTH,"peak",round(20*math.log10(float(np.max(np.abs(out)))/32767),2),
          "dBFS",flush=True)
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);a=p.parse_args()
    audio=contents()
    with wave.open(str(a.output),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(R);f.writeframes(audio.tobytes())


if __name__=="__main__":
    main()

