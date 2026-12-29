"""Draws the three pictures of the story page."""
from math import cos,radians,sin,pi
import random
random.seed(7)
# --- the stop at dusk ---
s=['<svg viewBox="0 0 1400 620" role="img" aria-label="The truck stop at dusk: a tall red sign, a small white station with pumps, a diner with warm windows, a windmill, and a dark big top across the road" preserveAspectRatio="xMidYMax slice">',
'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#43224f"/><stop offset=".55" stop-color="#a8405a"/><stop offset="1" stop-color="#ff9a5a"/></linearGradient><linearGradient id="gr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6b2f45"/><stop offset="1" stop-color="#1d0f22"/></linearGradient><linearGradient id="win" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe9a8"/><stop offset="1" stop-color="#ffb84f"/></linearGradient></defs>',
'<rect width="1400" height="620" fill="url(#sky)"/><circle cx="900" cy="418" r="62" fill="#ffd08a"/>']
for _ in range(46): s.append(f'<circle cx="{random.randint(0,1400)}" cy="{random.randint(4,170)}" r="{random.choice((1,1.4,2))}" fill="#fbe3c4" opacity=".7"/>')
s+=['<path d="M0 420 Q140 350 300 398 T640 392 T980 402 T1400 372 V620H0Z" fill="#7d3552"/>','<path d="M0 452 Q260 420 520 446 T1400 436 V620H0Z" fill="url(#gr)"/>',
# road
'<path d="M905 440 L925 440 L1190 620 L760 620Z" fill="#2b1a2f"/><path d="M914 446 L917 446 L932 492 L924 492Z M921 512 L933 512 L948 560 L932 560Z M930 582 L951 582 L962 620 L936 620Z" fill="#f4dcae"/>',
# windmill
'<path d="M96 470 L122 300 L148 470 M102 430 H142 M108 390 H136 M113 350 H131" stroke="#1d0f22" stroke-width="5" fill="none"/>']
for k in range(10):
    a=k*pi/5; s.append(f'<path d="M122 292 L{122+44*cos(a):.0f} {292+44*sin(a):.0f} L{122+44*cos(a+.35):.0f} {292+44*sin(a+.35):.0f}Z" fill="#1d0f22"/>')
s+=[# diner
'<path d="M182 392 H430 L446 408 H168Z" fill="#c23a35"/><rect x="180" y="408" width="256" height="86" fill="#e9d6bd"/><rect x="180" y="476" width="256" height="18" fill="#c23a35"/>']
for x in (194,246,298,350): s.append(f'<rect x="{x}" y="420" width="42" height="42" rx="3" fill="url(#win)"/><path d="M{x+8} 462 q12 -30 24 0Z" fill="#7a3150"/>')
s+=['<rect x="402" y="418" width="26" height="76" fill="url(#win)"/><rect x="246" y="352" width="126" height="34" rx="6" fill="#1d0f22"/><text x="309" y="376" font-size="22" font-weight="600" text-anchor="middle" fill="#ffd08a">Skillet\'s</text>',
# station
'<path d="M492 372 L600 340 L712 372 V392 H492Z" fill="#8f2f33"/><rect x="500" y="390" width="204" height="108" fill="#f3e6d2"/><rect x="516" y="412" width="78" height="86" fill="url(#win)"/><path d="M516 430 H594 M516 448 H594" stroke="#c98b3e" stroke-width="3"/><rect x="616" y="414" width="30" height="84" fill="#7a3150"/><rect x="658" y="416" width="36" height="34" fill="url(#win)"/>',
'<rect x="704" y="384" width="136" height="14" fill="#c23a35"/><path d="M826 398 V500 M744 398 V500" stroke="#e9d6bd" stroke-width="7"/>',
'<rect x="764" y="446" width="22" height="54" rx="4" fill="#ff5a45"/><circle cx="775" cy="440" r="10" fill="#ffe9a8"/><rect x="798" y="446" width="22" height="54" rx="4" fill="#ff5a45"/><circle cx="809" cy="440" r="10" fill="#ffe9a8"/>',
# lamps strings
'<path d="M430 396 Q470 432 500 392" stroke="#1d0f22" stroke-width="2" fill="none"/>']
for x,y in ((442,405),(456,412),(470,412),(484,405)): s.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#ffe08a"/>')
s+=[# dog
'<path d="M640 512 q4 -14 22 -12 h20 q8 -14 16 -8 l4 8 -8 4 -2 16 h-4 l-2 -10 h-24 l-2 10 h-5 l0 -10 q-10 2 -15 2Z" fill="#1d0f22"/>',
# truck
'<rect x="0" y="470" width="120" height="70" fill="#5b2a3f"/><path d="M124 486 H162 L176 514 V552 H124Z" fill="#8f2f33"/><path d="M134 494 H158 L166 512 H134Z" fill="#ffd08a"/><circle cx="34" cy="552" r="16" fill="#140a18"/><circle cx="72" cy="552" r="16" fill="#140a18"/><circle cx="150" cy="554" r="16" fill="#140a18"/>',
# sign
'<rect x="858" y="120" width="12" height="392" fill="#3a1d33"/><rect x="744" y="70" width="240" height="116" rx="12" fill="#1d0f22"/><rect x="752" y="78" width="224" height="100" rx="8" fill="none" stroke="#ff5a45" stroke-width="4"/><text x="864" y="118" text-anchor="middle" style="font-family:\'Alfa Slab One\',Rockwell,serif" font-size="27" fill="#ff7a62">THE LONG</text><text x="864" y="162" text-anchor="middle" style="font-family:\'Alfa Slab One\',Rockwell,serif" font-size="44" fill="#ff7a62">HA<tspan fill="#8a3336">U</tspan>L</text>',
# funhouse
'<path d="M1080 500 L1096 392 Q1160 372 1210 286 Q1262 372 1330 392 L1346 500Z" fill="#2a1532"/><path d="M1210 286 Q1200 380 1176 500 H1130 Q1180 390 1210 286Z M1210 286 Q1224 380 1252 500 H1300 Q1244 390 1210 286Z" fill="#3b2045"/><path d="M1210 286 V252 l34 11 -34 11" stroke="#2a1532" stroke-width="4" fill="#3b2045"/><path d="M1178 500 V448 Q1213 414 1250 448 V500Z" fill="#120816"/><path d="M1186 446 Q1213 470 1242 446" stroke="#6d4a74" stroke-width="5" fill="none"/><circle cx="1196" cy="424" r="8" fill="#6d4a74"/><circle cx="1232" cy="424" r="8" fill="#6d4a74"/>',
'<text x="1213" y="536" text-anchor="middle" font-size="20" fill="#f4dcae">Astr0\'s Funhouse, still dark</text>','</svg>']
open('hero.svg','w',encoding='utf-8').write(''.join(s))
# --- the country ---
P=[(-124.7,48.4),(-123,48.3),(-122.8,49),(-95.2,49),(-94.6,48.7),(-89.6,48),(-88.4,48.3),(-84.8,46.8),(-84.5,45.8),(-83.4,45.1),(-82.4,43),(-83.1,42.1),(-81,41.8),(-78.9,42.8),(-79.1,43.3),(-76.5,43.5),(-75,44.9),(-71.5,45),(-70.3,45.9),(-69.2,47.4),(-67.8,47.1),(-67,44.8),(-70.2,43.6),(-70.7,42.7),(-70,41.7),(-71.5,41.4),(-73.9,40.6),(-74.1,39.6),(-75.3,38.5),(-76,37),(-75.6,35.3),(-77.9,33.9),(-79.3,33.1),(-81.1,32),(-81.4,30.7),(-80.5,28.3),(-80.1,26.8),(-80.3,25.3),(-81.2,25.2),(-81.9,26.4),(-82.8,27.8),(-82.7,29),(-84,30.1),(-85.4,29.7),(-87.2,30.4),(-89.4,30.3),(-89.2,29.1),(-91.3,29.4),(-93.9,29.7),(-95.2,29),(-97.2,27.7),(-97.2,25.9),(-99.2,26.5),(-101.4,29.8),(-103.1,29),(-104.6,29.7),(-106.5,31.8),(-108.2,31.8),(-108.2,31.3),(-111,31.3),(-114.8,32.5),(-117.1,32.5),(-118.4,33.8),(-120.6,34.6),(-121.9,36.6),(-122.5,37.8),(-123.8,39.3),(-124.3,40.4),(-124.1,42),(-124.5,43),(-124,46.2)]
L=[(-87.5,41.7),(-86.5,42),(-86.3,43.5),(-86,45),(-85.2,45.9),(-87,45.7),(-88,44),(-87.7,42.5)]
xy=lambda q:((q[0]+126)*17.2+20,(49.8-q[1])*21.5+14)
line=lambda qs:' '.join(f'{x:.0f},{y:.0f}' for x,y in map(xy,qs))
stop=(-90.5,38.6); c=['<svg viewBox="0 0 1060 570" role="img" aria-label="Map of the country with the stop near St. Louis and roads to six lands">',f'<polygon points="{line(P)}" fill="#e2b877" stroke="#2a1730" stroke-width="3" stroke-linejoin="round"/><polygon points="{line(L)}" fill="#f4dcae"/>']
def road(*q,**k):
    pts=[xy(p) for p in q]; d=f'M{pts[0][0]:.0f} {pts[0][1]:.0f}'
    for a,b in zip(pts[1::2],pts[2::2]): d+=f' Q{a[0]:.0f} {a[1]:.0f} {b[0]:.0f} {b[1]:.0f}'
    c.append(f'<path d="{d}" fill="none" stroke="#b32a18" stroke-width="7" stroke-linecap="round"/><path d="{d}" fill="none" stroke="#f8ecd9" stroke-width="1.6" stroke-dasharray="9 9"/>')
road(stop,(-101,34.4),(-115,35.8),(-117.5,35.6),(-118.4,36.8)); road(stop,(-95,48),(-106,47),(-116,46.5),(-122.9,42.3)); road(stop,(-90.2,40.4),(-88.6,41.6)); road(stop,(-84,40.2),(-77.2,38.9)); road(stop,(-91,31.5),(-84.8,31),(-82,30),(-80.6,26.1))
def spot(q,name,what,dx,dy,anchor='start'):
    x,y=xy(q); c.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="9" fill="#2a1730" stroke="#f8ecd9" stroke-width="3"/><text x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}" font-size="21" font-weight="600" fill="#2a1730">{name}</text><text x="{x+dx:.0f}" y="{y+dy+21:.0f}" text-anchor="{anchor}" font-size="17" fill="#2a1730">{what}</text>')
spot((-115.1,36),'The Mojave','a small parcel',16,26); spot((-118.4,36.8),'Vault 13','the wrong box',-2,-46); spot((-122.9,42.3),'Arroyo','this side up',18,26)
spot((-88.6,41.6),'The Midwest','keep cold',18,14); spot((-77.2,38.9),'The Capital','one of two arrived',10,38); spot((-80.6,26.1),'Florida','a room for two',18,-6)
x,y=xy(stop); c.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="15" fill="#ff5a45" stroke="#2a1730" stroke-width="4"/><text x="{x+24:.0f}" y="{y+42:.0f}" font-size="24" font-weight="600" fill="#b32a18">The Long Haul</text></svg>')
open('country.svg','w',encoding='utf-8').write(''.join(c))
# --- the stop from above: north is up; game units, a metre is 70 ---
DASH=' stroke-dasharray="8 6"'; k=.105; X=lambda v:(v+1900)*k+20; Y=lambda v:(3500-v)*k+20
o=['<svg viewBox="0 0 800 830" style="max-width:960px;margin-inline:auto" role="img" aria-label="Plan of the truck stop from above, north on top: what stands today is solid, what comes is dashed"><rect width="800" height="830" fill="#d9a86a"/>',
f'<path d="M{X(1950)-38:.0f} 0 V830 H{X(1950)+38:.0f} V0Z M0 {Y(-3300)-32:.0f} H800 V{Y(-3300)+32:.0f} H0Z" fill="#4a3346"/><path d="M{X(1950):.0f} 0 V{Y(-3300)-50:.0f} M{X(1950):.0f} 830 V{Y(-3300)+50:.0f} M0 {Y(-3300):.0f} H{X(1950)-50:.0f} M800 {Y(-3300):.0f} H{X(1950)+50:.0f}" stroke="#f4dcae" stroke-width="3" stroke-dasharray="16 14"/>',
f'<rect x="{X(420):.0f}" y="{Y(2900):.0f}" width="{(1950-420)*k-38:.0f}" height="{5600*k:.0f}" fill="#c79457"/>']
def box(x0,y0,x1,y1,name,here,fill='#f8ecd9',size=16,dy=0):
    a,b,w,h=X(x0),Y(y1),(x1-x0)*k,(y1-y0)*k
    o.append(f'<rect x="{a:.0f}" y="{b:.0f}" width="{w:.0f}" height="{h:.0f}" rx="4" fill="{fill if here else "#d9a86a"}" stroke="#2a1730" stroke-width="3"{"" if here else DASH}/>')
    rows=name.split('|')
    for n,r in enumerate(rows): o.append(f'<text x="{a+w/2:.0f}" y="{b+h/2+6+dy+(n-(len(rows)-1)/2)*18:.0f}" text-anchor="middle" font-size="{size}" font-weight="600" fill="#2a1730">{r}</text>')
box(-350,-300,420,420,'Garage|and hatch',1); box(780,-250,1330,300,'Pumps',1,'#ff8a70'); box(-60,1450,520,2850,'Diner',1)
box(-1750,1900,-450,2850,'Six rooms',0); box(-330,2960,520,3380,'Pool room',0); box(-1500,-1500,-500,-700,'Shed for|your rig',0); box(-1650,-150,-700,350,'Kennel',0)
box(-200,-2750,820,-1200,'Truck yard',1,'#e8c48f'); box(950,-2750,1560,-1750,'Rental|lot',0); box(2700,-900,4700,1500,"Astr0's Funhouse",0)
for x,y,t,w in ((-900,900,'Windmill',0),(1480,560,'Sign',0),(1560,1000,'Mailbox',0)):
    o.append(f'<circle cx="{X(x):.0f}" cy="{Y(y):.0f}" r="8" fill="{"#ff5a45" if t=="Sign" else "#2a1730"}" stroke="#2a1730" stroke-width="3"/><text x="{X(x)-14:.0f}" y="{Y(y)+6:.0f}" text-anchor="end" font-size="16" font-weight="600" fill="#2a1730">{t}</text>')
o.append(f'<rect x="{X(1420):.0f}" y="{Y(-900):.0f}" width="12" height="34" fill="none" stroke="#2a1730" stroke-width="3" stroke-dasharray="5 4"/><text x="{X(1370):.0f}" y="{Y(-1130):.0f}" text-anchor="end" font-size="16" font-weight="600" fill="#2a1730">Bus bench</text>')
cx,cy=X(1950),Y(-3300)
o+= [f'<text x="{cx+50:.0f}" y="30" font-size="18" font-weight="600" fill="#2a1730">North, the Cold Side</text><text x="{cx+50:.0f}" y="52" font-size="16" fill="#2a1730">Midwest, Arroyo</text>',
f'<text x="14" y="{cy+58:.0f}" font-size="18" font-weight="600" fill="#2a1730">West, the Main</text><text x="150" y="{cy+58:.0f}" font-size="16" fill="#2a1730">Mojave, Vault 13</text>',
f'<text x="788" y="{cy-66:.0f}" text-anchor="end" font-size="18" font-weight="600" fill="#2a1730">East, the Climb</text><text x="788" y="{cy-44:.0f}" text-anchor="end" font-size="16" fill="#2a1730">the Capital</text>',
f'<text x="{cx+50:.0f}" y="{cy+58:.0f}" font-size="18" font-weight="600" fill="#2a1730">South, the Low Road</text><text x="{cx+50:.0f}" y="{cy+80:.0f}" font-size="16" fill="#2a1730">Florida</text>',
'<text x="14" y="28" font-size="16" fill="#2a1730">Solid: stands</text><text x="14" y="48" font-size="16" fill="#2a1730">Dashed: to come</text></svg>']
open('stop.svg','w',encoding='utf-8').write(''.join(o))
