"""Under and over Fairfax. A short in-game proof cut with the live engine mix."""
from .campaign import Cut,master
from .teaser import drumkit,pulse
from .score import axis,env,level,tone,TAU,HZ
import numpy as np

DRIVER='RIGHT EYE'
CHASER='EXTERNAL CAMERA'

def swell(m,at,root,ticks,db,tilt):
    # A bowed chord with uneven, slowly beating pairs. Rise into a cut
    # without laying a synthetic engine over the native roadster.
    t=axis(ticks)
    for hand in (1,-1):
        dry=0
        for v,shift in enumerate((0,12,19,26)):
            f=tone(root+shift)
            phase=TAU*(t*(f+hand*.19)+.07*np.sin(t*5.65+v))
            grain=m.noise(t,1000,4600)*.008
            dry+=(np.sin(phase)+.6*np.sin(phase*2+1.2)+.4*np.sin(phase*3.012)+grain)*(.69**v)
        m.add(at,np.tanh(dry*.86)*env(t,ticks*.64,ticks*.38),db,.48*hand+tilt,.7)

def score(m,cuts):
    m.wind(0,m.dur,-40)
    swell(m,.05,33,6.73,-27,.08)
    m.wire(.12,45,2.65,-32,-.54,-1.5)
    m.metal(.28,-34,.67,199)
    m.line(.32,(8,0),-16,.115)
    m.wire(3.63,52,2.3,-31,.4,-2.)
    m.surge(5.06,.94,-29)
    # Six cuts fall on three quarter notes at 90 bpm. The second attack
    # is the original motor under the median, with space for the echo.
    for j,key in enumerate((33,36,38,39,36,33)):
        sec=6+2*j
        m.hit(sec,-24 if j else -21,47)
        m.hit(sec+1.02,-28,61,.8)
        pulse(m,sec+.03,key,1.65,-25,-.14)
        m.wire(sec+.006,key+12,1.78,-26,-.46,.32 if j%2 else -1.4,1.97)
        m.wire(sec+.025,key+19,1.51,-28,.55,-.97 if j%2 else .82,1.71)
        for k in (1,2,3,5):
            drumkit(m,sec+k/3+.013,'hat',-35 if k==3 else -38)
        drumkit(m,sec+4/3+.007,'snare',-28)
        if j%2:
            m.wire(sec+1.36,key+10,.54,-28,.41,0,1.32)
            m.hit(sec+1.68,-30,63,.42)
    swell(m,13.2,33,5.04,-31,-.1)
    m.surge(16.94,1.1,-28,-.34)
    m.hit(18,-20,44,2.14)
    m.metal(18,-27,.35,159)
    m.drone(17.8,33,3.19,-31)
    for i,note in enumerate((33,45,52,55)):
        m.wire(18.014+i*.054,note,2.35,-27-.82*i,-.35+i*.27,-.5 if i<3 else 1,1.74)

def edit():
    return [
        Cut('fc-belt-return',40,42,'Fairfax   /   Lower Beltway',CHASER,-29),
        Cut('fc-arch-span',58,102,'Capital Fringe   /   The ruins',DRIVER,-26),
        Cut('fc-belt-return',220,72,'Under the bridge',CHASER,-24),
        Cut('fc-belt-lower',405,72,'Under the bridge',DRIVER,-26),
        Cut('fc-belt-lower',513,48,'Valley Road',DRIVER,-24),
        Cut('fc-high',216,96,'Take the high road',CHASER,-25),
        Cut('waste-title',0,72,'VEGAS    /    WASHINGTON D.C.')
    ]

if __name__=='__main__':master('The-Long-Haul-Fairfax',edit(),score)
