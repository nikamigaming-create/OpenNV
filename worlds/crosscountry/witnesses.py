"""Stories at the far end of the spur. A partial answer pays immediately.
Both pieces open a different resolution, even if the player found them
before meeting the people affected. All eight work in either travel direction.
"""
from dataclasses import dataclass
from .atlas import REGIONS
from .identity import job,topic,info,dial,g
from .records import rec,group,sub,P,glob

@dataclass(frozen=True)
class Voice:
    lead:str
    role:str
    direction:str
    face:int
    suit:int
    hat:int
    @property
    def female(self):return self.face in (0x104f05,0xb8965,0xb8979)
    @property
    def voice(self):return ('Female' if self.female else 'Male')+'Adult01Default'

@dataclass(frozen=True)
class Witness(Voice):
    title:str
    clues:tuple
    gift:tuple
    day:str
    night:str
    question:str
    ask:str
    hint:str
    sell:str
    sold:str
    tell:str
    told:str
    short:str
    long:str
    def lines(self):
        return (('',self.day),('',self.night),(self.question,self.ask),
                ('Where should I look?',self.hint),(self.sell,self.sold),(self.tell,self.told),
                ('What did you decide?',self.short),('How did it turn out?',self.long))

WITNESSES=(
 Witness('Hank Bridges','caliper','a lineman with a cracked voice, worried for his brother, guarded and gentle',
    0x104f09,0x34122,0x9b189,'A Ring on the Wire',(1,2),(0x31944,4),
    "Walk light. I can hear my brother breathing through that cable.",
    "Hear that click? Three nights in a row, just after dark.",
    "Who’s on the other end?",
    "Lou bought a seat on the truck with a pint of blood. Find the donor list and the note in our splice box. I need to know if he got on.",
    "Check Lou’s bunk roll at the freight yard. There’s a key in there for the donor files at the blood bank.",
    "Pay me and I’ll close the file.",
    "Right. Saves a walk, I guess. Here’s what I put aside for his fare.",
    "He paid for your seat. Lou’s still at the yard.",
    "That dumb, beautiful bastard. Here, take the spare parts. I’ve got a call to make.",
    "Sold his tools. Hard to look at them.",
    "He picked up on the second ring. Neither one of us said a word for ten minutes."),
 Witness('Edna Platt','fern','older woman, a retired wrecker driver, wry and informal, half afraid to say what she heard',
    0xb8965,0x34123,0,'Many Happy Returns',(1,0),(0x151a3,3),
    "If you’re calling for a tow, leave the singing out of it.",
    "They’re at it again. You can hear the high notes over the motor.",
    "What happened at the motel?",
    "I got paid to pull a door off. Room Three. I want to know who hired me, and whose birthday it is in there.",
    "Eight’s where they play for money. They’ve got the only spare key to Three.",
    "Give me the deposit. I’ll mark the call complete.",
    "Fine. You can tell them it was a hell of a party.",
    "It’s the boy in the borrowed coat. Leave the door alone.",
    "Oh, honey. That’s my boy. Hang on. I saved three bottles of water for the ride back.",
    "I disconnected the phone. Still rings.",
    "I got there in time for cake. My hands were shaking so hard he had to cut it."),
 Witness('Ruth Mata','gale','sharp and practical, fighting fatigue, an angry railway cook speaking in a low voice',
    0x104f05,0x3411b,0,'The Sixth Drum',(0,1),(0x15169,3),
    "Thirsty? Don’t be. Trust me on this one.",
    "Lights out at nine twenty-two. They’ve done it again.",
    "What’s in the water?",
    "My sink ran pink. Get the slip from the kitchen and the tally from the cistern before the company pumps it all out.",
    "Key’s in the filing cabinet here in the signal box. Try the bread tin after that.",
    "Buy what I have. Keep the company happy.",
    "You’re cheap. That’s good. There’s a lot of people left to pay off.",
    "Freight dye. Six drums came in. One was cut open.",
    "Son of a bitch. I fed that soup to every crew on the line. Take the medicine. I’ll shut down the pump.",
    "We boil it twice now. Still pink.",
    "One of the porters dug a well. Soup’s awful. You can actually taste my cooking."),
 Witness('Sol Brick','rookery','quiet farmhand putting on a brave face, youthful male, shy, high plains accent',
    0x104f07,0x1ba00,0x73d57,'Thirty Next Spring',(0,2),(0x15198,5),
    "She says you can pay next year with this year’s supper.",
    "I’m on frost watch. If you’ve got a hot motor, park it by the beans.",
    "Who’s keeping score?",
    "My mother. She paid the elevator in seed. I need the receipt and her planting instructions, or they’ll take the farm at first light.",
    "Seed board in town. Or the foreman’s toolbox for a spare. Both keys fit the chest at the farm.",
    "Leave the farm. Buy a seat on the next bus.",
    "I was hoping you’d say that. Here. That’s your cut of the sale.",
    "You own the farm. Scratch the shells and soak them overnight.",
    "Then she meant it. Here, take our road food. Looks like I’ll be eating at home.",
    "Never seen the ocean. Maybe I will.",
    "One came up under her window this morning. Should’ve heard her shout."),
 Witness('Della Cole','pepper','quietly dignified, a tired postal sorter, speaking with great care about someone she loves',
    0xb8979,0x18de5,0,'A Thumb in the Corner',(0,2),(0x140a68,2),
    "Go on. If you’re here to read my mail, you might as well introduce yourself.",
    "The inspector works nights. You can tell by the grease on the envelopes.",
    "Who’s opening the mail?",
    "I think I know. Can you find his written confession? And a picture in the unclaimed mail. A garden wall, with roses.",
    "My bag at Westcott has both keys. Try parcel inspection in Tulsa and the mail room here.",
    "Give me his hush money. I’ll drop it.",
    "You’re the third person I’ve paid this week. I wonder who’s coming next.",
    "He opened them. Here’s the picture your husband sent.",
    "Oh, there’s his big thumb. Every picture he ever took. I’ve got something for your trouble.",
    "I don’t write anymore.",
    "He’s on his way home. I’ve taken down a piece of that wall so I can see the road."),
 Witness('Isaac Poe','chalk','adult man, cautious night watchman, hoarse, soft voice kept close to the listener',
    0xb8977,0x3411a,0,'A Lamp in the West Window',(2,0),(0x151a3,4),
    "The river’s supposed to give things back. That’s what they keep telling me.",
    "Can you see that lamp from the road? Step over here and check.",
    "Who are you signaling?",
    "My brother. I woke up on the bank and he was gone. Check the flat for his note. Then check the admission slips across the river.",
    "The chandler has our spare. My brother kept his clerk key in the lamp box.",
    "Pay the searchers off. Nobody lasts that long.",
    "I know. Take it. I’m leaving that lamp on a little longer.",
    "You both walked out. You’re the one who forgot.",
    "We walked out together? God. I remember his hand. Here, you’ll need fresh water.",
    "I still see a man on the far bank sometimes.",
    "He comes over after work. Every day I write his name on my hand."),
 Witness('Ada Nye','slate','a union treasurer trying not to wake a sleeping baby, a little breathless, with dry wit',
    0x104f05,0x34123,0,'Six to One',(0,1),(0x31944,5),
    "If the company sent you, the collection box is empty.",
    "Keep it down. Somebody finally got the baby to sleep.",
    "What happened to the strike fund?",
    "Somebody took the money. Get me the minutes from the chapel and the account from Seventeen. I’m not naming a thief on a hunch.",
    "The box in the memorial has a key for each place. We take turns looking after it.",
    "Buy my silence. You can pick a thief yourself.",
    "Cheap enough. I’ll put your fee down as lamp oil.",
    "Unanimous vote. Four caps for oil. The rest is safe.",
    "I knew that girl could count. Help yourself to the scrap. We’ve got the money to fix the lift now.",
    "They picked a man who couldn’t answer back.",
    "Seven men went down. Seven came up. That’s the only figure I care about."),
 Witness('Joe Lark','flint','wry mechanic with a low voice, smiling to cover a fright, easy rhythm',
    0x104f02,0x8c83c,0x9b188,'This Side Up',(2,1),(0x15169,4),
    "You’re walking. I like that in a customer.",
    "Watch where you step. Somebody’s still out there hitting line drives.",
    "What’s with the baseball?",
    "A girl came through that wreck with a ball in her fist. I need her transfer order and the words her father wrote. Then I can let the right man through.",
    "Start in the wrecker bay. That key opens the box at triage. The last stop’s where the drivers play cards.",
    "Sell the story. Let the first man through.",
    "Fine. You keep the change. I’ll tell him where she went.",
    "She’s at the rest stop. Her father wrote THIS SIDE UP.",
    "That’s the one. I was hoping he’d remember. Take the spare medical kit. I think we’re done needing it.",
    "He took the ball. Didn’t even ask for her name.",
    "Turns out he can’t catch either. They’ve broken both my windows."),
)

@dataclass(frozen=True)
class Trader(Voice):
    day:str
    night:str
    sale:str
    def lines(self):
        return (('',self.day),('',self.night),('Let’s trade.',self.sale))

TRADERS=(
 Trader('Millie Pace','clover','bright and businesslike, a little distracted',0xb8965,0x3411b,0,
    "If it rattles, shake it harder. I charge by the piece.","I save the good batteries for the night crew.","Go on. Give it a shake."),
 Trader('Neal Reed','brass','a good salesman, lighthearted, quick and intimate',0x104f02,0x3411a,0x73d57,
    "Lost luggage. Everybody gets a second chance.","Motel guests get first pick after midnight.","See anything you recognize?"),
 Trader('Paz Ortega','thimble','steady older station porter speaking confidentially',0x104f05,0x34122,0,
    "Next one’s a freight. You could be here a while.","Keep your bag where you can see it.","Here. Have a look under the good stuff."),
 Trader('Ollie Knox','kettle','old farmhand with a rasp and a slow sense of humor',0xb8977,0x1ba00,0x9b189,
    "Got an honest scale. The weights are a little crooked.","No seed after sundown. Everything else is fair game.","I’ll knock the dust off for free."),
 Trader('Bea Sykes','bramble','young, lively, just told a secret',0xb8979,0x34123,0,
    "Everything on this table came back undelivered.","You’re up late. So’s the man at parcel inspection.","If you see your name on it, speak up."),
 Trader('Ned Glass','tiller','older ferryman, quiet and resonant',0x104f09,0x34122,0,
    "Found all this on the high water mark.","I’ll buy every dry match you’ve got.","Mind the hooks."),
 Trader('Bert Snow','ledger','gruff mine store attendant with a northern accent',0x104f07,0x3411a,0x9b188,
    "Cash only. I’ve seen enough company paper.","Take a spare light if you’re going up to Last Shift.","I’ll take scrap for any of it."),
 Trader('Maud Lane','rill','soft spoken, friendly woman, older and very direct',0xb8965,0x3411b,0,
    "You get the first bandage for free if I caused the accident.","Watch the road east. They drive without lights.","Show me what you pulled out of that wreck."),
)

def cast_rows():
    for r,w,t in zip(REGIONS,WITNESSES,TRADERS,strict=True):
        yield r,w,20
        yield r,t,30

def form(r,part=0):return r.world+0xc100+part
def witness(r):return form(r,1)
def speaker(r):return form(r,0x11)
def quest_id(r):return form(r,0x20)
def status(r):return form(r,0x21)
def stage(r):return form(r,0x22)

PEERS=(
    ('Night porter','Splice hand','Rail inspector','Line rigger'),
    ('Linen runner','Garage hand','Bus passenger','Tow driver'),
    ('Dining car cook','Switch tender','Station porter','Signal repairer'),
    ('Seed grader','Harvester','Scale hand','Farmhand'),
    ('Mail sorter','Letter carrier','Rural post rider','Mailroom clerk'),
    ('Stevedore','Ferry passenger','Lamp tender','Diver'),
    ('Cage operator','Union steward','Lamp keeper','Rescue clergyman'),
    ('Wrecker driver','Shortstop','Medic','Ambulance driver'),
)
def actors(people):
    from .dialogue import person
    result=bytearray()
    kits=(0x3411b,0x34122,0x1ba00,0x18de5,0x34123,0x1cbdb,0xbf6fd,0x3411a)
    hair=((63,47,31),(79,31,18),(88,84,82),(164,125,68),(97,72,48),(33,31,29),(202,191,165))
    faces=(0xb8965,0x104f07,0x104f05,0x104f02,0x104f09,0xb8979,0xb8977)
    stock=((0x33bc6,3),(0x151a3,3),(0x15169,3),(0x15198,5),(0x34067,4),(0x5516b,3),(0x31944,4),(0x15169,4))
    for r,t,w in zip(REGIONS,TRADERS,WITNESSES,strict=True):
        n=r.number-1
        # Real inventory and caps, local to each seller. The service mask
        # matches the general store. No link to a shipped merchant chest.
        for k,p in enumerate((t,w)):
            items=[(p.suit,1),(p.hat,1),(0xf,175+12*n if k==0 else 5)]
            if not k:items.extend([(0x31944,2),(0x151a3,2),(0x15169,1),(0x4241,24),(0x6b53c,30),stock[n]])
            else:items.extend([(0x4333,1),(0x6b53c,25)])
            result+=person(people[p.face],form(r,k),p.lead,r.key+('Witness' if k else 'Merchant'),
                           0x2d+p.female,items,True,hair[(k*3+n)%7],pack=0x26ad5,service=0 if k else 0x47f)
        for k,duty in enumerate(PEERS[n],2):
            f=faces[(n+2*k)%7]
            inv=[(kits[(n+k*3)%8],1),(0xf,6+n+k),(0x151a4,1)]
            if k%2:inv.append(((0x73d57,0x9b189,0x28ffa)[(k+n)%3],1))
            result+=person(people[f],form(r,k),duty,r.key+'StreetWorker'+str(k),
                    0x2d+(f in (0xb8965,0xb8979,0x104f05)),inv,False,hair[(k+n)%7],
                    pack=0x18e6a if k%2==0 else 0x26ad5)
    return bytes(result)

def populate(scene):
    """Place people on the final connected street triangles, off the lane,
    clear of the post's approach, return markers and other waiting people."""
    from .navigation import ground_tiles,STEP
    import math
    r=scene.r
    sign=1 if r.town_y>=0 else -1
    avoid=[(r.lane+r.side*u,r.town_y+sign*v) for u,v in
           ((470,-1270),(-462,-1920),(478,1900),(-478,597),(-659,1034),(-663,914))]
    avoid.extend(s['outside'][:2] for s in scene.shops)
    avoid.append(scene.entry[2][:2])
    avoid.extend(c['view'][:2] for c in scene.stalls)
    valid=ground_tiles(scene)
    scene.bystanders=[]
    for i,(dead,kind,u,v) in enumerate(((0,'counter',-99,136),(1,'counter',-99,136),
                                        (0,'mess',-88,148),(0,'work',36,127),
                                        (1,'rest',-72,128),(1,'work',32,124))):
        x,y,z,yaw=scene.stalls[dead]['groups'][kind]
        s=1 if yaw==90 else -1
        goal=x+s*v,y-s*u
        center=r.end_x if dead else r.lane
        options=[]
        for (a,b),h in valid.items():
            if h!=r.town_z:continue
            # At least 24 units inside the triangle pair forming one tile.
            xx=max(a*STEP+24,min((a+1)*STEP-24,goal[0]))
            yy=max(b*STEP+24,min((b+1)*STEP-24,goal[1]))
            if abs(xx-center)<337 or (xx-center)*(x-center)<=0:continue
            dist=math.dist((xx,yy),goal)
            if dist>475 or abs(yy-r.town_y)<468:continue
            if min(math.dist((xx,yy),p) for p in avoid)<133:continue
            if abs(scene.terrain.ground(xx,yy)-h)>3:continue
            options.append((dist,xx,yy))
        if not options:raise ValueError(('No street by work site',r.number,i,kind,goal))
        d,a,b=min(options)
        avoid.append((a,b))
        name=('Vendor','Caller','WorkerA','WorkerB','WorkerC','WorkerD')[i]
        angle=(yaw+180 if i<2 else math.degrees(math.atan2(x-a,y-b)))%360
        scene.pick(0xc110+i,form(r,i),name,a,b,z+10,angle,kind='ACHR')
        scene.bystanders.append(dict(id=form(r,0x10+i),role=name,point=[a,b,z+10,angle],
                                     offset=round(d,1),dead=dead))

def variables():
    return b''.join(glob(r.key+'CaseState',status(r))+glob(r.key+'CaseStage',stage(r))
                    for r in REGIONS)

def journals():
    from .effects import FINDS
    from .waysides import SHOPS,address
    data=bytearray()
    for r,w in zip(REGIONS,WITNESSES,strict=True):
        q=sub('EDID',r.key+'CaseJob')+sub('FULL',w.title)+sub('DATA',P('<BB2xf',1,61,0))
        for step in (10,20,30,40,100):q+=sub('INDX',P('<H',step))
        for slot,i in enumerate(w.clues,10):
            f=FINDS[r.number-1][i]
            building=SHOPS[r.number-1][i]
            q+=sub('QOBJ',slot)+sub('NNAM',f'Find “{f.heading}” at {building.name}.')
            q+=sub('QSTA',P('<IB3x',address(r,i)+6,0))
        q+=sub('QOBJ',20)+sub('NNAM',f'Report to {w.lead} at {r.end}. Both clues open another choice.')
        q+=sub('QSTA',P('<IB3x',speaker(r),0))
        data+=rec('QUST',quest_id(r),q)
    return bytes(data)

def market():
    # Native ShowBarterMenu with a zero modifier, run on the seller after
    # the spoken reply finishes. Vanilla and TTW handle prices and stock.
    code=P('<HHHci',0x1173,7,1,b'n',0)
    return sub('SCHR',P('<4IHH',0,0,len(code),0,0,1))+sub('SCDA',code)+sub('SCTX',b'ShowBarterMenu 0')

def conversations():
    from .dialogue import assign,result,condition
    hi=bytearray()
    rest=bytearray()
    for r,s,first in cast_rows():
        person=witness(r) if first==20 else form(r)
        for i,(prompt,response) in enumerate(s.lines(),first):
            body=sub('DATA',bytes(4))+sub('QSTI',job(r))
            mood={21:4,24:1,25:3,26:2,27:3,31:4,32:3}.get(i,0)
            body+=sub('TRDT',P('<IIIB3xIB3x',mood,43,0,1,0,1))
            body+=sub('NAM1',response)+sub('NAM2','')+sub('NAM3','')+condition(72,person)
            if i<first+2:body+=condition(74,g('Night'),i-first)
            elif i==24:
                body+=condition(74,status(r),2,0x60)+condition(74,status(r),4,0x80)
            elif i<30:body+=condition(74,status(r),{22:0,23:1,25:3,26:4,27:5}[i])
            action={22:1,24:6,25:7}.get(i)
            body+=assign(r.key+'CaseState',status(r),action) if action else result(r)
            body+=sub('NEXT',b'')+(market() if i==32 else result(r))+sub('ANAM',person)
            line=rec('INFO',info(r,i),body,0x2000)
            if i<first+2:hi+=line
            else:
                d=sub('EDID',topic(r,i))+sub('QSTI',job(r))+sub('FULL',prompt)
                d+=sub('PNAM',P('<f',199-i))+sub('DATA',bytes([0,2]))
                rest+=rec('DIAL',dial(r,i),d)+group(dial(r,i),7,line)
    return bytes(hi),bytes(rest)

def generate():
    from .waysides import key
    from .runtime import choose,emit
    emit('Testimony','fcZone','int fcZone',choose([(f'fcZone == {r.number}',
          f'Call (CompileScript "FCTheLongHaul/Evidence{r.number}.txt")') for r in REGIONS]))
    for r,w in zip(REGIONS,WITNESSES,strict=True):
        n=r.number
        a,b=(key(r,i)+'Note' for i in w.clues)
        obj,count=w.gift
        item={0x31944:'SpareParts',0x151a3:'WaterPurified',0x15169:'Stimpak',
              0x15198:'BrahminSteak',0x140a68:'NVRepairKit'}[obj]
        price=36+4*n
        # Count notes in the player's own journal, never container emptiness.
        # The player may already have either or both before the conversation.
        body=f'''
if eval @State == 0 || @Stage >= 100
    return
endif
if @Stage == 0
    SetStage @Job 10
    SetObjectiveDisplayed @Job 10 1
    SetObjectiveDisplayed @Job 11 1
    set @Stage to 10
endif
if eval @State == 1 || @State == 2
    let fcA := player.GetHasNote {a}
    let fcB := player.GetHasNote {b}
    if eval fcA && !(GetObjectiveCompleted @Job 10)
        SetObjectiveCompleted @Job 10 1
    endif
    if eval fcB && !(GetObjectiveCompleted @Job 11)
        SetObjectiveCompleted @Job 11 1
    endif
    if eval (fcA || fcB) && @Stage == 10
        SetStage @Job 20
        SetObjectiveDisplayed @Job 20 1
        set @Stage to 20
        set @State to 2
    endif
    if eval fcA && fcB
        set @State to 3
    endif
endif
if eval (@State == 6 || @State == 7) && @Stage == 20
    set @Stage to 100
    if @State == 6
        SetStage @Job 30
        set @State to 4
        SetObjectiveDisplayed @Job 10 0
        SetObjectiveDisplayed @Job 11 0
        player.AddItem Caps001 {price}
        let FCWPayout := FCWPayout + {price}
        let FCWRep := FCWRep - 1
        RewardXP {22+n}
    else
        SetStage @Job 40
        set @State to 5
        player.AddItem {item} {count}
        let FCWRep := FCWRep + 1
        RewardXP {85+3*n}
    endif
    SetObjectiveCompleted @Job 20 1
    SetStage @Job 100
    CompleteQuest @Job
endif
SetFunctionValue @Stage'''
        emit('Evidence'+str(n),'','int fcA\nint fcB',body.replace('@',r.key+'Case'))
