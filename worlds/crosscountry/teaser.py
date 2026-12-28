"""Twenty-four second Filthy Casuals announcement cut. Run after current eye review."""
from .campaign import *

def drumkit(m,at,kind,db):
    rng=m.rng
    t=axis(.32 if kind=='snare' else .11)
    if kind=='snare':
        snap=m.noise(t,1600,9100)*np.exp(-t*16)
        body=np.sin(TAU*(174*t+.45*(1-np.exp(-52*t))))*np.exp(-t*22)
        rattle=m.noise(t,680,3200)*np.exp(-t*23)
        m.add(at,np.tanh(.9*body+.83*snap+.48*rattle)*env(t,.0015,.046),db,.1,.47)
    else:
        tick=m.noise(t,5900,13200)*np.exp(-t*45)
        tick+=.25*np.sin(TAU*4105*t)*np.exp(-t*57)+.16*np.sin(TAU*8109*t)*np.exp(-t*38)
        m.add(at,tick*env(t,.001,.017),db,rng.uniform(-.5,.5),.08)

def pulse(m,at,note,d,db,position):
    t=axis(d)
    phase=np.cumsum(tone(note)*(1+.024*np.exp(-36*t)+.003*np.sin(t*31)))*TAU/HZ
    sig=np.sin(phase)+.8*np.sin(2*phase+.66)+.49*np.sin(3*phase+.17)+.21*np.sin(4*phase-.6)
    m.add(at,np.tanh(sig*.98)*np.exp(-1.3*t)*env(t,.003,.074),db,position,.045)

def song(m,cuts):
    # Each eighth-note is six frames. A dry backbeat gives way to Kit at the
    # dispatch. The last stop downshifts to half time when the title drops.
    m.wind(0,m.dur,-43)
    # Native saloon radio stays out of the mix.
    t=axis(1.22)
    m.add(0,m.noise(t,103,453)*env(t,.009,.9),-27,0,.57)
    m.surge(.42,.55,-27,-.44)
    for i in range(5):
        p=2*i
        note=[38,38,41,43,38][i]
        m.hit(p,-23,54)
        pulse(m,p+.012,note-12,1.28,-22,-.07)
        m.wire(p+.026,note,1.42,-25,-.4,-1 if not i else .5,1.46)
        m.wire(p+.048,note+7,1.3,-30,.4,.1,1.32)
        if i<4:
            m.hit(p+.755,-26,61,.76)
            m.hit(p+1.26,-25,55,.68)
            pulse(m,p+1.28,note-5,.52,-26,.14)
            m.wire(p+1.26,note+12,.42,-30,.42,.7,1.46)
            m.wire(p+1.52,note+10,.44,-28,-.35,0,1.3)
            for j in (2,6):drumkit(m,p+.25*j+.01,'snare',-30 if j==2 else -27)
            for j in (1,3,4,5,7):drumkit(m,p+.25*j+.008,'hat',-37 if j&1 else -41)
    m.surge(7.32,.64,-28)
    m.metal(8.015,-32,-.28,162)
    m.drone(8.03,26,5.87,-31)
    m.line(9.02,(1,0),-17,.075)
    m.wire(11.19,53,1.59,-33,.27,-2)
    m.surge(12.15,.87,-28,.2)
    for i,note in enumerate((38,43,41,38)):
        p=13+i*2
        m.hit(p,-21,47)
        pulse(m,p,note-12,1.69,-22,.01)
        m.wire(p+.007,note,1.6,-25,-.48,1.1,1.9)
        m.wire(p+.031,note+7,1.51,-27,.47,-.75,1.65)
        for j in (1,2,4,5):
            m.wire(p+.25*j,note+([0,0,10,0,12,15][j]),.33,-32,.31,0,1.46)
            if j in (2,4):m.hit(p+.25*j,-28,67,.61)
        for j in (2,6):drumkit(m,p+.25*j+.013,'snare',-26)
        for j in (1,3,4,5,7):drumkit(m,p+.25*j+.004,'hat',-36)
    m.drone(19,26,4.1,-29)
    m.surge(20.2,.8,-25)
    for j in (0,1,2):
        m.hit(21+j*.24,-24-2*j,62-j*5,.82)
    m.metal(21.03,-30,.32,294)
    m.wire(21.01,38,2.1,-26,-.2,-2,1.5)
    m.wire(21.034,50,2.2,-27,.25,.3,1.5)
    m.wire(21.06,57,2.3,-31,.6,-.2,1)
    m.wind(22.05,1.91,-39)

def edit():
    return [
        Cut('fc-hands',19,48,'Articulated hands'),
        Cut('fc-wrist',107,48,'Your settings on your wrist'),
        Cut('fc-pages',61,48,"Kupo's Controls"),
        Cut('fc-ridedeathclaw',44,72,'Creature riding'),
        Cut('fc-bends',128,43,'The Long Haul   /   Add-on','RIGHT EYE',-32),
        Cut('fc-bends',320,53,'The Long Haul   /   Add-on','EXTERNAL CAMERA',-32),
        Cut('fc-bends',191,60,'Drive from Vegas to D.C.','RIGHT EYE',-26),
        Cut('fc-bends',487,72,'Eight regions','EXTERNAL CAMERA',-26),
        Cut('fc-bends',583,60,'New roads each trip','RIGHT EYE',-25),

        Cut('slate',0,72,'CHOOSE YOUR MODULES')
    ]
if __name__=='__main__':master('Filthy-Casuals-Teaser',edit(),song)
