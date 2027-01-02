"""Local regional climates. Only the new worldspaces point to these records.

Use the local TTW winners for their normal sun, night image spaces, rain,
cloud layers and acoustic events. Weather changes remain under the native
game clock. No ForceWeather calls or global preferences in the plugin.
"""
from .records import rec,sub,u,U,P
from .atlas import REGIONS

# One light for each stretch, so that two neighbours are never taken for each other.
# clear spell, second front, visibility, hazy visibility, chance of front
FRONTS=(
 (0x1237d7,0x100a4e,24600,11800,27), # sand and haze
 (0x176575,0x2010c78,20600,12400,21), # Colorado runoff
 (0x200f329,0x400cf3c,26600,11500,28), # the deep blue over the canyons, with white at its foot
 (0x64609,0x17906,30300,18400,37), # long prairie horizon
 (0x200e718,0x200ede8,19500,9200,36), # green light of Zion, and rain in the timber
 (0xa004234,0x2010c78,16800,9980,43), # the blue mist of Point Lookout's marsh
 (0x27df3,0x400cf3c,19400,9600,47), # deep valley
 (0x3d43b,0x154e5,17100,12100,39), # the cold grey green of the Capital
)
# Two more that only a new crossing brings: something you can hardly see through, and something heavy that you can. With their visibility.
# The dust storm of Helios and the fog of the Villa look right for these, but both are black at noon: made for one dark place each.
VISITS=((0x400cf3c,5200,0x4007daf,11000),(0x400cf3c,6100,0x4007daf,9000),(0x4007daf,5600,0x200ede8,10400),(0x400cf3c,6600,0x200ede8,12500),
        (0x4007daf,5200,0x2010c78,9800),(0x2010c78,5600,0x4007daf,9200),(0x4007daf,5400,0x200ede8,9400),(0x100e3dc,5600,0x4007daf,9800))
# How much brighter the day falls on the ground of a stretch than under the sky it borrows. Behind a windscreen a grey noon reads as dusk.
GROUND={2:1.25,3:1.1,4:1.55,5:1.5,6:1.8,7:1.5,8:1.35}
AMBIENT,SUNLIGHT,LOWER,HORIZON=3,4,7,8;DAYLIGHT=(0,1,2,4)      # rows of the colour table, and its times: sunrise, day, sunset, noon
# The Mojave is warm and yellow, the Capital cold and green. The road goes from one to the other, a little further with each stretch:
# every colour keeps how bright it is, and takes on more than half of the tint that it would have at that place between the two.
MOJAVE,CAPITAL,TINTED,MUCH=0x1237d7,0x64609,(0,1,3,4,7,8),.6
NORTH=0x27df3                                                           # the Capital as one remembers it. TTW's view of its clear sky is yellow
LENS={1:MOJAVE,2:MOJAVE,8:NORTH}                                        # whose image spaces a stretch is seen through, if not its own
def between(colours,ends,number):
    """The colour table of a weather, tinted for its place on the way from the Mojave to the Capital."""
    table=bytearray(colours);way=(number-1)/7
    bright=lambda c:max(1,.3*c[0]+.59*c[1]+.11*c[2])
    for row in TINTED:
        for time in DAYLIGHT:
            at=row*24+time*4;own=table[at:at+3]
            west,east=(end[at:at+3] for end in ends)
            tint=[(1-way)*w/bright(west)+way*e/bright(east) for w,e in zip(west,east)]
            for channel in range(3):table[at+channel]=min(255,round((1-MUCH)*own[channel]+MUCH*tint[channel]*bright(own)))
    return bytes(table)
def daylight(colours,number):
    """The colour table of a weather with this stretch's own strength of light. Night stays night."""
    table=bytearray(colours)
    for row,gain in ((AMBIENT,GROUND.get(number,1)),(SUNLIGHT,GROUND.get(number,1)),(LOWER,.84 if number==8 else 1),(HORIZON,.84 if number==8 else 1)):
        for time in DAYLIGHT:
            at=row*24+time*4;most=min(gain,255/max(1,*table[at:at+3]))       # a colour that is cut off at white would lose its tint
            for channel in range(3):table[at+channel]=round(table[at+channel]*most)
    return bytes(table)
def climate(r):return r.world+0x620
def weather(r,i):return r.world+0x621+i

def definitions(files):
    skies={}
    wanted={v for pair in FRONTS for v in pair[:2]}|{v for pair in VISITS for v in pair[::2]}|{MOJAVE,CAPITAL,NORTH}
    for src in files:
        for i,row in src.named(b'WTHR'):
            if i in wanted:skies[i]=src,row
    if set(skies)!=wanted:raise ValueError('Incomplete TTW weather set')
    ends=[dict(skies[i][1])[b'NAM0'] for i in (MOJAVE,CAPITAL)]
    weathers=bytearray()
    climates=bytearray()
    for r,(clear,front,day,hazy,p),(thick,near,heavy,mid) in zip(REGIONS,FRONTS,VISITS,strict=True):
        for j,base in enumerate((clear,front,thick,heavy)):
            far=(day,hazy,near,mid)[j]
            fog=P('<6f',565,far,465,far*.76,.94 if j else 1.12,1.04)
            src,row=skies[base]
            lens=skies[LENS[r.number]] if j==0 and r.number in LENS else None
            bits=bytearray()
            for attr,value in row:
                if attr==b'EDID':value=r.key+('Sky','Front','Storm','Heavy')[j]
                elif attr==b'FNAM':value=fog
                elif attr[1:]==b'IAD':value=lens[0].form(dict(lens[1])[attr]) if lens and attr in dict(lens[1]) else src.form(value)
                elif attr==b'NAM0':value=daylight(between(value,ends,r.number),r.number)
                elif attr==b'SNAM':value=u(src.form(value[:4]))+value[4:]
                elif attr not in (b'DNAM',b'CNAM',b'ANAM',b'BNAM',b'LNAM',b'ONAM',b'PNAM',b'NAM0',b'DATA',b'INAM'):
                    raise ValueError((src.name,base,attr))
                bits+=sub(attr.decode('ascii'),value)
            weathers+=rec('WTHR',weather(r,j),bits)
        choices=P('<6I',weather(r,0),100-p,0,weather(r,1),p,0)
        time=bytes([31,41,105,116,71+r.number,131])
        content=sub('EDID',r.key+'Climate')+sub('WLST',choices)
        content+=sub('FNAM','Sky\\Sun.dds')+sub('GNAM',('Sky\\NV_sunglare.dds' if r.number<=3 else 'Sky\\SunGlare.dds'))
        content+=sub('MODL','Sky\\Stars.nif')+sub('TNAM',time)
        climates+=rec('CLMT',climate(r),content)
    return weathers,climates
