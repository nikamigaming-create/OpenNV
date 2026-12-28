"""Stable public FormIDs shared by the compiler, voice tools and runtime."""
from .records import SELF,DATA,ESP
GREETING=0xc8
GLOBALS=(
  'Night','Action','Active','Trip','Seed','Day','Wear','Fuel','Parts','Region','Origin',
  'Miles','Heat','Payout','Direction','AtGate','Load','Run','Spares','Won','Slow','Guard',
  'Receipts','LastExit','Loan','Recovery','Skip','Chain','Closed','LastStop','Rep','Charge',
  'Danger','Dead','Town','Track','Tow','Map','JobCount','Scouts','Kit','Lock','Brief','Weather',
  'Passes','First','Packed','Survey','Coach','Hour','Traffic','Pickup','Sweep','Cold','Contract',
  'Lamps',
)
OPTIONS=SELF+0x840           # three forms for the page in the Mod Configuration Menu
def g(key):return SELF+0x800+GLOBALS.index(key)
def quest(r):return f'FCWRoute{r.number:02}'
def npc(r):return r.key+'Chief'
def subject(r):return r.key+'State'
def home(r):return r.world+0x9000
def neighbor(r):return home(r)+0x10
def resident(r):return home(r)+0x11
def episode(r):return home(r)+0x12
def page(r):return home(r)+0x13
def waypoint(r):return home(r)+0x18
def controls(r,k):return home(r)+0x20+k
def button(r,k):return home(r)+0x30+k
def follow(r):return home(r)+0x40
def job(r):return r.world+2
def actor(r):return r.world+3
def state(r):return r.world+4
def lead(r):return r.world+5
def device(r):return r.world+6
def greeting(i):return i in (0,1,10,11,20,21,30,31)
def topic(r,i):
    if greeting(i):return 'GREETING'
    return f'FCWRadio{r.number:02}Line{i}' if i<10 else f'FCWSide{r.number:02}Line{i}'
def dial(r,i):return GREETING if greeting(i) else r.world+0x400+i*2
def info(r,i):return r.world+0x401+i*2
def stem(r,i):
    assert len(quest(r))==10 and (greeting(i) or len(topic(r,i))==15)
    return f'{quest(r)}_{topic(r,i)}_{info(r,i)&0xffffff:08x}_1'.lower()
def sound(r,j,i):return DATA/'sound/voice'/ESP/j.voice/stem(r,i)
