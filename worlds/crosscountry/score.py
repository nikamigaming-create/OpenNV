"""Procedural original score and foley. Read only the expansion's own recordings."""
from pathlib import Path
import math
import wave
import subprocess
import numpy as np
from .stories import JOBS,REGIONS
from .identity import sound
from .records import WORK

HZ=48000
TAU=math.tau
def axis(d):return np.arange(round(d*HZ))/HZ
def ramp(x):
    x=np.clip(x,0.,1.)
    return x*x*(3-2*x)
def env(t,a=.01,b=.08):
    return ramp(t/a)*ramp((t[-1]-t)/b)
def excite(samples,low=60,high=3000,order=3):
    n=len(samples)
    hz=np.fft.rfftfreq(n,1/HZ)
    weight=1/np.sqrt(1+(hz/high)**(2*order))
    weight*=1/np.sqrt(1+(low/(hz+.1))**(2*order))
    return np.fft.irfft(np.fft.rfft(samples)*weight,n)
def rms(x):return np.sqrt(np.mean(x*x)+1.e-12)
def level(x,db):return x*(10.**(db/20)/rms(x))
def tone(note):return 440*2**((note-69)/12)

class Mix:
    def __init__(self,length):
        self.dur=length
        self.rng=np.random.default_rng(61121)
        self.bed=np.zeros((round(HZ*length),2),'f4')
        self.voice=np.zeros_like(self.bed)
        self.duck=np.ones(len(self.bed),'f4')
        self.tail=np.zeros_like(self.bed)
    def add(self,at,samples,db,pan=0,reverb=.0,bus=None):
        if bus is None:bus=self.bed
        p=int(round(at*HZ))
        lo,hi=max(0,p),min(len(self.bed),p+len(samples))
        if hi<=lo:return
        s=level(samples,db)[lo-p:hi-p]
        dst=s[:,None]*np.sqrt([1-pan,1+pan])
        bus[lo:hi]+=dst
        if reverb:
            self.tail[lo:hi]+=dst*reverb
    def noise(self,t,lo,hi):
        return excite(self.rng.normal(size=len(t)),lo,hi)
    def space(self):
        for side in [0,1]:
            for i in range(3):
                src=self.tail[:,side]
                p=round(HZ*(.062+.012*side+.065*i))
                self.bed[p:,1-side]+=src[:-p]*.31**(i+1)
            t=axis(1.67)
            ir=self.noise(t,110,4400)*np.exp(-t*3.7)*ramp((t-.015)/.03)
            ir/=np.linalg.norm(ir)
            # Fixed blocks prevent long mixes from allocating unbounded FFTs.
            h=2**17
            size=2*h
            freq=np.fft.rfft(ir,size)
            for i in range(0,len(self.tail),h):
                src=self.tail[i:i+h,side]
                if not np.any(src):continue
                rev=np.fft.irfft(np.fft.rfft(src,size)*freq,size)
                n=min(len(rev),len(self.bed)-i)
                self.bed[i:i+n,side]+=rev[:n]*.58
    def line(self,at,key,db=-17,radio=.18,skip=0,dur=None):
        zone,i=key
        from .residents import RESIDENTS
        cast=RESIDENTS if i>=10 else JOBS
        p=sound(REGIONS[zone-1],cast[zone-1],i).with_suffix('.ogg')
        raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(p),'-ac','1','-ar',str(HZ),'-f','f32le','-'])
        a=np.frombuffer(raw,'<f4')[round(skip*HZ):]
        if dur:a=a[:round(dur*HZ)]
        a=excite(a,86,10600)
        band=excite(np.tanh(a*5),325,3600)
        a=(1-radio)*level(a,-14)+radio*level(band,-14)
        a=np.tanh(a*1.43)*env(axis(len(a)/HZ),.005,.085)
        self.add(at,a,db,0,.16,self.voice)
        begin=max(round((at-.36)*HZ),0)
        end=min(round((at+len(a)/HZ+.37)*HZ),len(self.duck))
        self.duck[begin:end]=np.minimum(self.duck[begin:end],1-.55*env(axis((end-begin)/HZ),.43,.64))
        return len(a)/HZ
    def wind(self,at,dur,db):
        t=axis(dur)
        for pan in [-.78,.78]:
            wash=self.noise(t,110,690)
            air=self.noise(t,800,8800)
            shape=.72+.17*np.sin(t*1.5+pan)+.08*np.sin(t*3.6+pan*2)
            self.add(at,(wash+.063*air)*shape*env(t,.35,.5),db,pan)
    def ride(self,at,dur,db=-25,pace=None):
        t=axis(dur)
        keys=pace or [(0,15),(.75,21),(2.14,42),(2.41,28),(4.85,54),(5.18,33),
                      (7.25,48),(10,55),(12.7,61),(13.02,42),(14,39)]
        rev=np.interp(t,*zip(*keys))*(1+.016*np.sin(t*7.24)+.005*np.sin(t*18))
        ph=np.cumsum(rev)*TAU/HZ
        cylinder=np.sin(ph*2)+.87*np.sin(ph*4)+.62*np.sin(ph*6+.42)+.48*np.sin(ph*8+1.3)
        cylinder+=.36*np.sin(ph*3.5+1)+.29*np.sin(ph*10+.6)+.27*np.sin(ph*12+2)
        rumble=self.noise(t,53,385)
        a=np.tanh(cylinder*.46+level(rumble,-10))+.13*np.sin(ph*14+.82)
        self.add(at,a*env(t,.14,.52),db,0,.1)
        for pan in (-.75,.75):
            road=self.noise(t,500,4600)
            self.add(at,road*env(t,2.3,.52),db-9,pan)
            for hit in np.arange(1.6,dur-.42,.89):
                u=axis(.22)
                sig=self.noise(u,200,925)*np.exp(-24*u)+.18*self.noise(u,3100,7350)*np.exp(-30*u)
                self.add(at+hit+self.rng.uniform(-.19,.19),sig*env(u,.005,.08),db-16,pan)
    def hit(self,at,db=-21,root=47,length=1.32):
        t=axis(length)
        ph=TAU*(root*t+2.35*(1-np.exp(-t*44))+.76*(1-np.exp(-t*8)))
        drum=np.sin(ph)+.31*np.sin(ph*1.74)+.19*np.sin(ph*2.6)
        a=drum*np.exp(-t*5.6)+self.noise(t,370,2700)*np.exp(-t*34)*1.75
        self.add(at,np.tanh(a)*env(t,.004,.17),db,0,.5)
    def metal(self,at,db=-31,pan=.2,freq=263):
        t=axis(1.37)
        a=sum(np.sin(t*TAU*freq*h)*np.exp(-t*(3.7+h*1.5))/(h**.46)
              for h in (1.,1.59,2.34,3.15,4.66,6.17,7.51,10.13))
        a+=self.noise(t,885,6580)*np.exp(-t*38)*3.4
        self.add(at,a*env(t,.003,.18),db,pan,.72)
    def surge(self,at,length,db=-30,pan=0):
        t=axis(length)
        a=self.noise(t,100,810)+.13*self.noise(t,3000,7620)
        self.add(at,a*env(t,length*.93,.10),db,pan,.38)
    def wire(self,at,note,length,db=-30,pan=-.35,slide=0,heat=1.0):
        # Detached baritone guitar, pick attack, bridge rattle and amplifier.
        t=axis(length)
        f=tone(note)
        phase=TAU*f*np.cumsum((1+.007*np.sin(30*t)*ramp(t/.65))*
                   2**(slide*(1-ramp(t/.29))/12))/HZ
        phase+=.34*(1-np.exp(-t*71))
        pluck=np.zeros_like(t)
        for i in range(1,18):
            amp=np.sin(.232*math.pi*i)*np.sin(.427*math.pi*i)/i**.68
            ph=i*np.sqrt(1+.000061*i*i)*phase
            pluck+=amp*(np.sin(ph)+.49*np.sin(ph*1.0032+.03))*np.exp(-t*(1.45+i*.35))
        transient=self.noise(t,640,5900)*.43*np.exp(-t*88)
        s=np.tanh((pluck+transient)*heat*2.6)
        s=excite(s,67,4100)*env(t,.002,min(length*.38,.22))
        self.add(at,s,db,pan,.68)
        self.add(at+.322,s,db-12,-pan,.4)
    def drone(self,at,note,length,db=-30):
        t=axis(length)
        for p in [-1.,1.]:
            f=TAU*t*tone(note)*(1+.0017*p)
            s=np.sin(f)+.55*np.sin(f*2+.65)+.28*np.sin(f*3+.45*p)+.23*np.sin(f*4.995)
            s+=.12*np.sin(f*6.019+np.sin(t*2.47+p))
            a=np.tanh(s*(.76+.28*np.sin(t*1.84+p)))
            self.add(at,a*env(t,.55,1.2),db,p*.65,.24)
    def save(self,out):
        self.space()
        mix=self.bed*self.duck[:,None]+self.voice
        mix=np.tanh(mix*1.56)*.884
        mix*=env(axis(self.dur),.014,.39)[:,None]
        print('Mix',self.dur,'peak',np.max(abs(mix)),'rms',20*np.log10(rms(mix)),flush=True)
        with wave.open(str(out),'wb') as w:
            w.setparams((2,2,HZ,0,'NONE','Uncompressed'))
            w.writeframes(np.rint(mix*32767).astype('<i2').tobytes())

def preview(out):
    score=Mix(24)
    score.wind(0,21,-39)
    score.drone(0,26,6.6,-29)
    score.metal(.12,-35,-.72,221)
    score.wire(.28,38,2.9,-29,.3,-1)
    score.line(.88,(1,0),-16,.33)
    score.wire(3.24,45,1.8,-31,-.28,1)
    score.wire(4.12,43,1.84,-33,-.2)
    score.surge(4.88,1.23,-30)
    score.ride(5.75,14.35,-26)
    for i,n in enumerate((26,29,24,25)):
        at=6+3.5*i
        score.drone(at,n,4.25,-30)
        for p in (0,.75,1.5,2,3.5):
            score.hit(at+p*.875,-25 if p==0 else -32,50 if p!=2 else 69,.74)
        score.metal(at+1.75,-32,.62,173 if i%2 else 218)
        score.wire(at,12+n,2.59,-25,-.23,-1 if i%2 else 0,1.85)
        score.wire(at+.874,19+n,1.24,-31,.38)
        score.wire(at+1.312,22+n,2.1,-28,.43,-2,1.73)
    score.line(12.22,(2,0),-16.5,.34)
    score.surge(18.39,1.56,-26,-.3)
    score.hit(20,-19,36,1.95)
    score.drone(19.65,26,4.2,-26)
    score.wire(20,38,2.82,-26,.31,-1)
    score.metal(20.05,-24,-.34,223)
    score.save(out)
