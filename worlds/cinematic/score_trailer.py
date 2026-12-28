"""Original synthetic score + vehicle/wind design for the 16 second workprint."""
import math,wave
from pathlib import Path
import numpy as np
out=Path(__file__).resolve().parents[2]/'local/worlds/work/cinematic/score.wav'
sr=48000;duration=16.0
t=np.arange(int(sr*duration))/sr
r=np.random.default_rng(198412)
def gate(begin,end,rise=.25,fall=.4):
    return np.clip((t-begin)/rise,0,1)*np.clip((end-t)/fall,0,1)
def freq(x):return 440*2**((x-69)/12)
def tone(f,shift=0):return np.sin(2*math.pi*f*t+shift)
mix=np.zeros_like(t); stereo=np.zeros_like(t)
for j,(a,b,pitches) in enumerate([(0,5.0,(38,45,50,57)),(4.7,10.55,(34,41,46,53)),(10.2,16.0,(36,43,48,55))]):
    envelope=gate(a,b,.88,.73)
    for i,n in enumerate(pitches):
        pad=.026*envelope*(tone(freq(n),i*.45)+.16*tone(freq(n)*2.007,.55))
        mix+=pad;stereo+=pad*(i-1.5)*.32
for beat in [1.0,2.47,3.82,4.94,5.7,6.51,7.78,8.59,9.20,10.29,11.06,12.23,13.42,14.6]:
    d=np.maximum(0,t-beat); attack=np.exp(-d*9)*(t>=beat)*np.minimum(1,d*130)
    kick=np.sin(2*math.pi*(41*d+19*(1-np.exp(-d*7))/7))
    mix+=.10*attack*kick
speed=31+11*np.sin(t*.67+.7)+11*gate(4.6,10.6,.61,.77)
phase=2*math.pi*np.cumsum(speed)/sr
motor=sum(np.sin(phase*i+i*.29)*g for i,g in enumerate((.035,.052,.028,.021,.011,.004),start=1))
motor_env=(.4+.6*gate(.15,13.8,.65,.85))*(.8+.2*np.cos(t*.98))
white=r.normal(0,1,len(t))
wind=np.convolve(white,np.ones(18)/18,mode='same')*.075
mix+=motor*motor_env+wind*(.70+.3*np.sin(t*.56))
fade=gate(0,16,.21,.85)
right=np.tanh((mix+stereo)*1.52)*fade
left=np.tanh((mix-stereo)*1.52)*fade
st=np.column_stack((left,right))
with wave.open(str(out),'wb') as w:
    w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes((st*32760).astype('<i2').tobytes())
print(out)
