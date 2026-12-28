"""Filthy Casuals module trailer. One call from the Freight Yard."""
from __future__ import annotations
import hashlib,json,wave
import numpy as np
from .campaign import Cut,band,master,HZ,axis,env,level,excite,ramp,synced
from .interchange import swell
from .teaser import pulse,drumkit
from .score import TAU,tone
from .radio import OUT as STUDIO,takes

EYE='RIGHT EYE'
CAM='EXTERNAL CAMERA'

def edit():
    # The slate and the margin labels are the only artwork. Every other
    # frame is a full final right eye. All cuts use elapsed time at 24 fps.
    return [
        Cut('fc-steadyrackopen-live',100,48,'Prospector Saloon'),
        Cut('fc-steadyrackstroke-live',145,48,'Pool   /   Take your shot'),
        Cut('fc-hands',21,48,'Articulated fingers'),
        Cut('fc-pages',70,72,"Kupo's Controls"),
        Cut('fc-wrist',135,48,'On your wrist'),
        Cut('fc-wrist',213,48,'Pip-Boy   /   FILTHY'),
        Cut('fc-draw',145,72,'Weapon wheel',EYE,-25),
        Cut('fc-bag',113,60,'Aid wheel'),
        Cut('fc-drink',15,120,'Drink   /   Keep the bottle'),
        Cut('fc-search',12,60,'Wrist light',EYE,-29),
        Cut('fc-steadyapproach-live',10,60,'Build a home',EYE,-30),
        Cut('fc-steadyfurnish-live',102,36,'Furnish it',EYE,-29),
        Cut('fc-steadylivedin-live',32,48,'Move in',EYE,-31),
        Cut('fc-ridedeathclaw',75,72,'Creature riding'),
        Cut('fc-jeantakeoff-live',115,60,'Jean   /   Takeoff',CAM,-25),
        Cut('fc-jeantakeoff-live',288,36,'Fly with company',EYE,-27),
        Cut('fc-flyby-live',16,60,'Vertibird   /   Both levers',EYE,-26),
        Cut('fc-flyby-live',114,60,'Over the Mojave',CAM,-28),
        Cut('fc-flyby-live',339,48,'Bring the crew',EYE,-30),
        Cut('fc-flyby-live',478,48,'Head east',CAM,-29),
        Cut('fc-area-2',51,60,'The Long Haul   /   Expansion',CAM),
        Cut('fc-stay-2',10,96,'Kingman   /   Room 6',EYE,-17),
        Cut('fc-map-r8',23,60,'Eight district maps'),
        Cut('fc-wheel',19,72,'Take the wheel',EYE,-26),
        Cut('fc-turns',86,72,'New roads each trip',EYE,-26),
        Cut('fc-wheel',300,48,'Goodsprings to D.C.',CAM,-28),
        Cut('fc-arch-span',78,48,'The broken interstate',EYE,-27),
        Cut('fc-high',211,48,'Fairfax   /   High road',CAM,-28),
        Cut('fc-belt-return',227,48,'Lower Beltway',CAM,-27),
        Cut('fc-belt-lower',418,48,'Watch the pillars',EYE,-26),
        Cut('fc-turns',456,72,'Vegas to Washington',CAM,-27),
        Cut('slate',0,96,'CHOOSE YOUR MODULES')
    ]

def preview():
    pos=0
    for c in edit():
        print(pos/24,(pos+c.count)/24,c.clip,c.title)
        if c.clip!='slate':band(c.title,c.view)
        pos+=c.count
    if pos!=80*24:raise ValueError(pos)

def pickup(m,at,key,radio=.21,volume=-16):
    tag,voice,text,_,_,_=next(takes([key]))
    p=STUDIO/(tag+'.wav')
    notes=json.loads(p.with_suffix('.json').read_text())
    if (notes['name']!=voice or notes['text']!=text or
        notes['sha256']!=hashlib.sha256(p.read_bytes()).hexdigest()):raise ValueError(tag)
    with wave.open(str(p)) as w:
        if (w.getframerate(),w.getsampwidth(),w.getnchannels())!=(HZ,2,1):raise ValueError('Booth format')
        raw=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768.
    hot=np.flatnonzero(abs(raw)>.007)
    raw=raw[max(0,hot[0]-4560):hot[-1]+6240]
    body=excite(raw,105,11000)
    cab=excite(np.tanh(body*3),304,3800)
    vocal=level(body,-14)*(1-radio)+level(cab,-14)*radio
    sig=np.tanh(vocal*1.26)*env(axis(len(raw)/HZ),.008,.06)
    duration=len(raw)/HZ
    m.add(at,sig,volume,.01,.11,m.voice)
    left,right=round((at-.23)*HZ),round((at+duration+.36)*HZ)
    if left<0 or right>len(m.duck):raise ValueError(('Voice outside program',at,key,duration))
    m.duck[left:right]=np.minimum(m.duck[left:right],1-.53*env(axis((right-left)/HZ),.29,.5))
    print('Radio',key,round(at,3),round(at+duration,3),flush=True)
    return duration

def reed(m,at,key,d,db=-31,pan=.31,bend=0):
    """Breath, overblown harmonics and a pair of slightly detuned reeds."""
    t=axis(d)
    wobble=ramp((t-.16)/.34)*ramp((d-t)/.28)
    vibrato=wobble*np.sin(t*TAU*5.82)
    inhale=m.noise(t,95,522)
    hiss=m.noise(t,1900,7450)
    sig=.0
    for cents in (-3,6):
        f=tone(key)*2**((.067*vibrato+.01*cents+bend*(1-ramp(t/.19)))/12)
        phase=np.cumsum(f)*TAU/HZ+.3*cents
        sig+=np.sin(phase)+.26*np.sin(2*phase-.6)+.14*np.sin(3*phase)+.05*np.sin(5*phase)
    breath=(1+.1*vibrato+.024*inhale)*env(t,.098,.17)
    m.add(at,(np.tanh(sig*.72)+.036*hiss)*breath,db,pan,.59)

def chop(m,at,key,db,pan=-.45):
    # Picked, damped dyad. Small offsets keep the strum off the grid.
    m.wire(at,key,.207,db,pan,.13,1.3)
    m.wire(at+.016,key+7,.236,db-3,pan,.01,1.12)

def twostep(m,at,keys):
    for i,k in enumerate(keys):
        p=at+2*i
        # Two beats of bass and offbeats on a detuned baritone guitar.
        for beat,j in ((0,k),(1,k-5 if i%2 else k+7)):
            s=p+beat
            m.hit(s,-26,53,.87)
            pulse(m,s+.018,j-12,.84,-24,-.035)
            m.wire(s+.023,j,.65,-31,.36,-.6,.85)
            chop(m,s+.504,k+7,-29)
            drumkit(m,s+.518,'snare',-31)
            drumkit(m,s+.267,'hat',-39)
            drumkit(m,s+.793,'hat',-38)
        if i%2:
            m.wire(p+1.71,k+10,.35,-28,.5,-.5,1.68)
            m.hit(p+1.78,-32,62,.42)
    m.metal(at,-36,.5,377)

def fast(m,at,keys):
    for i,k in enumerate(keys):
        p=at+i*2
        for j in range(8):
            s=p+j*.25
            if j in (0,3,5):
                pulse(m,s,k-12+(7 if j==5 else 0),.68,-23 if not j else -27,-.05)
                m.hit(s,-24 if not j else -27,49,.8)
            if j in (2,6):drumkit(m,s+.008,'snare',-27)
            if j%2:drumkit(m,s+.016,'hat',-35)
            if j in (0,3,5,7):
                lead=k+([0,0,0,7,0,12,0,10] if i%2==0 else [0,0,0,10,0,7,0,5])[j]
                m.wire(s+.013,lead,.72 if j==0 else .38,-26 if j==0 else -29,-.4,
                       .24 if j else -1,1.73)
        m.wire(p+.025,k+7,1.12,-27,.44,-.54,1.58)
        if i%2==1:
            m.metal(p+1.48,-34,.27,290)
            m.hit(p+1.82,-30,70,.31)

def switch(m,at):
    t=axis(.158)
    burst=m.noise(t,490,6500)*env(t,.009,.11)
    m.add(at,burst,-36,-.08)
    m.add(at,np.sin(t*TAU*1061)*env(t,.002,.061)*np.exp(-t*40),-37,0)

def foley(m,cuts):
    # Keep only the short, synchronous cue, ball and bottle transients
    # from the saloon. Its house radio is running during photography.
    pos=0
    accents={
        'fc-steadyrackopen-live':((109,9,-21),(125,10,-23)),
        'fc-steadyrackstroke-live':((165,9,-22),),
        'fc-drink':((78,11,-20),)
    }
    for cut in cuts:
        for frame,width,db in accents.get(cut.clip,()):
            if not cut.start<=frame<frame+width<=cut.start+cut.count:raise ValueError(cut)
            synced(m,cut._replace(start=frame,count=width),pos+frame-cut.start,db)
        pos+=cut.count

def score(m,cuts):
    foley(m,cuts)
    m.wind(0,12.92,-45)
    m.wind(12.69,22,-42)
    m.wind(33.1,16.85,-40)
    m.wind(48.3,10.3,-45)
    m.wind(56.5,23.48,-40)
    m.wire(.035,50,1.9,-32,.38,-1.7)
    switch(m,.41)
    m.wire(1.89,45,2.15,-31,-.4,-1.35)
    # A quiet, dry lead-in. The first two impacts land on the recorded break.
    m.hit(2.945,-33,82,.35)
    for i,n in enumerate((38,45,50,52,53,52,50,45)):
        m.wire(4.04+.5*i+(i%2)*.015,n,1.28,-31 if i else -26,.43 if i%2 else -.42,-2 if not i else .45,.85)
    reed(m,4.44,62,1.12,-32,.21,-1)
    reed(m,5.57,64,.47,-34,.27)
    reed(m,6.02,65,1.27,-32,.23)
    m.drone(7.93,38,4.95,-35)
    for i,k in enumerate((38,41,43,45)):
        m.wire(8.02+i,k,1.7,-31,.18*(-1)**i,.62,1.27)
        if i<3:chop(m,8.54+i,k+12,-34)
    m.surge(11.96,1.09,-31)
    twostep(m,13,[38,43,41,38])
    m.hit(21,-24,57,.55)
    # The rejoinder sits in the gap left by the band.
    switch(m,22.99)
    m.wire(23.56,45,2.4,-27,-.5,1.8)
    m.wire(24.06,50,2.3,-28,.46,-1.4)
    m.wire(24.34,53,2.45,-32,.31,.3)
    swell(m,24.25,38,7.89,-32,.08)
    for j,n in enumerate((50,57,53,52,50,45,53,52,48,50,53,55)):
        m.wire(26+.5*j,n,1.1,-30 if j%2 else -33,.46 if j%2 else -.45,.22,.8)
    m.surge(31.39,.625,-29)
    m.hit(32,-22,56)
    pulse(m,32,26,1.57,-24,0)
    m.wire(32.04,38,1.82,-26,-.41,1.16,1.75)
    m.metal(32.11,-32,.4,244)
    m.hit(34.02,-28,61,.78)
    m.hit(34.51,-28,64,.56)
    m.surge(33.97,1.07,-30)
    fast(m,35,[38,41,43,45,41])
    for j,n in enumerate((57,60,62,65)):
        reed(m,39.02+j*.53,n,1.41,-32,.2,-1 if j<2 else 0)
    swell(m,42,38,7.5,-31,.08)
    m.hit(45,-24,42,1.84)
    m.wire(45,38,2.88,-27,-.44,-1.4)
    m.wire(47.45,45,2.4,-32,.22,.6)
    m.wire(49.02,53,1.78,-34,.28,-1)
    switch(m,50.1)
    # May's conversation uses the game's own synchronized spatial track.
    m.drone(53.44,33,4.04,-33)
    m.wire(54.59,45,2.67,-29,.43,-2.2)
    m.wire(55.04,52,2.41,-33,-.42,-.36)
    m.surge(56.08,.94,-29)
    swell(m,55.9,33,5.67,-31,.04)
    for j,n in enumerate((33,36,38,39,41,45)):
        p=57+j
        m.hit(p,-24 if j%2==0 else -27,49,1.08)
        pulse(m,p+.012,n,.88,-25,-.08)
        m.wire(p+.025,n+12,1.45,-28,-.41,-1.16,1.7)
        if j>1:
            m.hit(p+.52,-30,76,.5)
            drumkit(m,p+.523,'snare',-29)
    m.surge(62.1,.91,-27)
    fast(m,63,[45,43,41,40,38])
    swell(m,67,33,8.86,-28,-.17)
    m.hit(73,-23,52,1.3)
    m.wire(73.04,33,2.7,-26,-.46,-.42,1.93)
    m.wire(73.06,45,2.89,-25,.52,1.37,1.89)
    m.surge(74.39,1.62,-27)
    m.hit(76,-21,46,1.92)
    m.metal(76.06,-30,.4,189)
    for i,k in enumerate((38,45,50,53)):
        m.wire(76.08+.036*i,k,3.47,-26-i,-.5+.31*i,1-(i%2)*1.4,1.34)
    m.drone(75.98,26,4.,-32)
    calls(m)

def calls(m):
    DIALOGUE.clear()
    for at,k in CUES:
        duration=pickup(m,at,k)
        words=next(takes([k]))[2]
        DIALOGUE.append((at,at+duration+.07,words))
    from .residents import RESIDENTS
    DIALOGUE.append((50.73,54.12,RESIDENTS[1].hello))
    switch(m,79.22)

DIALOGUE=[]
CUES=((.63,'rail-b'),(6.16,'book-a'),(13.16,'gear-a'),(21.66,'drink-b'),
      (25.55,'bed-a'),(32.3,'saddle-a'),(39.33,'wings-a'),(45.46,'kingman-a'),
      (56.05,'road-b'),(67.92,'low-a'),(76.69,'end-a'))

if __name__=='__main__':
    preview()
    master('Filthy-Casuals',edit(),score,subtitles=lambda:DIALOGUE)
