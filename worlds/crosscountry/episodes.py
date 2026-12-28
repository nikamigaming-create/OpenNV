"""Side jobs triggered only in their own cells, with a persistent quest per household."""
from .identity import home,episode,controls,waypoint
from .records import sub,rec,glob
from .dialogue import assign
from .atlas import REGIONS
from .residents import RESIDENTS

# A native activator for each model. No quest, inventory, script or faction
# from the source object is ever attached to our copies.
PANELS=(
 ((0x42647,'Ground Breaker'),(0x36d29,'Dynamo Switch'),(0x42647,'Street Line')),
 ((0x3180e,"Clerk's Typewriter"),(0x1679f6,'Leather Suitcase'),(0xfe2f6,'Canvas Duffel')),
 ((0x2942e,'Ham Transmitter'),(0x2942e,'Shortwave Receiver'),(0x1f534,'Tape Reel')),
 ((0x6e04f,'Grain Locker'),(0x7fc0e,'Stew Pot'),(0x194b3,'Supper Ledger')),
 ((0x14bd3,'Forwarding Ledger'),(0x3180e,'Kingman Stamp'),(0x3180e,'River Stamp')),
 ((0x734fb,'Intake Gauge'),(0x42647,'Feed Valve'),(0x42647,'Drain Valve')),
 ((0x258bd,'Oxygen Tank'),(0x1bd7c,'Respirator'),(0x7772e,'Field Cot')),
 ((0x14bd3,'File Cabinet'),(0x34176,'Microfilm Reader'),(0x3180e,'Manifest Typewriter')),
)
def definitions(files):
    need={i for row in PANELS for i,_ in row}|{0x914e1,0x2e3ad}
    forms={}
    for src in files:
        for typ in (b'STAT',b'MSTT',b'ACTI',b'CONT',b'FURN',b'DOOR'):
            for i,f in src.named(typ):
                if i in need:forms[i]=dict(f)
    def model(i,ed,title=None):
        d=forms[i]
        b=sub('EDID',ed)+sub('OBND',d[b'OBND'])
        if title:b+=sub('FULL',title)
        return b+sub('MODL',d[b'MODL'])
    scenery=rec('STAT',home(REGIONS[2])+9,model(0x914e1,'FCWR3Shut'))
    scenery+=rec('STAT',home(REGIONS[3])+9,model(0x2e3ad,'FCWR4Pot'))
    scripts=acts=variables=b''
    for r,row in zip(REGIONS,PANELS,strict=True):
        prefix=r.key+'House'
        variables+=glob(prefix+'State',episode(r))
        variables+=glob(prefix+'Target',waypoint(r))
        for n,name in enumerate(('Push','Stage','Step','Clue')):
            variables+=glob(prefix+name,home(r)+0x14+n)
        for n,(base,title) in enumerate(row):
            k=home(r)+0x50+n
            tag=prefix+'Use'+str(n)
            code=assign(prefix+'Push',home(r)+0x14,n+1,event=tag)
            scripts+=rec('SCPT',k,sub('EDID',tag)+code)
            acts+=rec('ACTI',controls(r,n),model(base,prefix+'Prop'+str(n),title)+sub('SCRI',k))
    return variables,scripts,acts,scenery

# HouseStep describes the work on the floor. HouseClue locks a changing
# answer when first observed. HouseState is written by dialogue. HouseStage
# records which journal and payment transitions have already been committed.
STEPS=(
'''
if eval fcPush == 1
    set @Step to 1
    PlaySound OBJSwitchElectricalBoxOn
    MessageEx "Ground closed. Start the dynamo."
elseif eval fcPush == 2 && @Step == 1
    set @Step to 2
    PlaySound OBJSwitchElectricalBoxOn
    MessageEx "Dynamo turning. Throw the line."
elseif eval fcPush == 3 && @Step == 2
    let @State := 2
    PlaySound OBJSwitchElectricalBoxOn
else
    set @Step to 0
    PlaySound OBJSwitchElectricalBoxOff
    MessageEx "Breaker tripped. Start over at the ground."
endif
''',
'''
if fcPush == 1
    if eval !@Clue
        let @Clue := 2 + FCWNight
    endif
    PlaySound OBJSwitchButtonA
    if @Clue == 2
        MessageEx "Day clerk, Room 6. Ticket inside the leather suitcase."
    else
        MessageEx "Night clerk, Room 6. Claim sewn into a canvas duffel."
    endif
elseif eval !@Clue
    MessageEx "Locked. Look for the combination at the typewriter."
elseif fcPush == @Clue
    let @State := 2
    PlaySound UIMenuOK
else
    PlaySound UIMenuCancel
    MessageEx "A pair of slippers, two sizes too small. Try the other bag."
endif
''',
'''
if fcPush == 1
    if @Step == 0
        set @Step to 1
        PlaySound OBJSwitchButtonA
        CallAfterSeconds 4 (CompileScript "FCTheLongHaul/Silence.txt") 1
        MessageEx "One short. Four seconds for the second."
    elseif @Step == 1
        set @Step to 2
        PlaySound OBJSwitchButtonA
        MessageEx "Two shorts. Listen at the receiver."
    else
        MessageEx "The wire is live. Check the other set."
    endif
elseif fcPush == 2
    if @Step == 2
        let @State := 2
        PlaySound AMBElevatorBell
    else
        PlaySound OBJSwitchRadioOnOff
        MessageEx "Nothing but static. Key the transmitter twice."
    endif
else
    PlaySound OBJSwitchRadioOnOff
    MessageEx "02.24   /   Relay Mesa calls the night office. Two short taps."
endif
''',
'''
if fcPush == 1
    set @Step to 1
    PlaySound UIMenuOK
    MessageEx "One sack left. Add purified water at the cookpot."
elseif fcPush == 2
    if eval !@Step
        MessageEx "Bring the grain from the cold locker in back."
    elseif eval (player.GetItemCount WaterPurified) < 1
        MessageEx "Needs one purified water. Check the key locker."
    else
        player.RemoveItem WaterPurified 1 1
        let @State := 2
        PlaySound AMBCisternSteamReleaseOS
    endif
else
    MessageEx "Sixteen paid. One on the house. Spare water in the key locker."
endif
''',
'''
if fcPush == 1
    if eval !@Clue
        let @Clue := 2 + ((FCWSeed + FCWNight) % 2)
    endif
    PlaySound OBJSwitchButtonA
    if @Clue == 2
        MessageEx "Forward to Kingman Motor Court. Use the west stamp."
    else
        MessageEx "Forward to the river ferry. Use the east stamp."
    endif
elseif eval !@Clue
    MessageEx "Address crossed out. Check the file in back."
elseif fcPush == @Clue
    let @State := 2
    PlaySound OBJSwitchButtonA
else
    PlaySound UIMenuCancel
    MessageEx "Return to sender. Check the forwarding slip."
endif
''',
'''
if fcPush == 1
    if @Step == 4
        let @State := 2
        PlaySound OBJBuzzerBell
    else
        PlaySound OBJSwitchButtonA
        MessageEx "Intake at %g feet. Target four. Feed adds three, drain removes two." @Step
    endif
else
    if fcPush == 2
        let @Step := @Step + 3
    elseif eval @Step >= 2
        let @Step := @Step - 2
    else
        set @Step to 0
    endif
    if @Step > 9
        set @Step to 0
        PlaySound AMBCisternSteamReleaseOS
        MessageEx "Relief gate blew. Water back at zero."
    else
        PlaySound OBJSwitchElectricalBoxOn
        MessageEx "Intake at %g feet. Check the gauge at four." @Step
    endif
endif
''',
'''
if fcPush == 1
    set @Step to 1
    PlaySound AMBCisternSteamReleaseOS
    MessageEx "Oxygen flowing. Prime the respirator."
elseif fcPush == 2 && @Step > 0
    set @Step to 2
    PlaySound OBJSwitchElectricalBoxOn
    MessageEx "Pressure steady. Prepare the cot in back."
elseif fcPush == 3 && @Step == 2
    if eval (player.GetAV Medicine) >= 35
        let @State := 2
        PlaySound UIMenuOK
        MessageEx "Medicine   /   Pressure set by hand."
    elseif eval (player.GetItemCount Stimpak) > 0
        player.RemoveItem Stimpak 1 1
        let @State := 2
        PlaySound UIMenuOK
        MessageEx "One Stimpak loaded."
    else
        MessageEx "Medicine 35 or one Stimpak. Check the key locker by the cot."
    endif
else
    MessageEx "Open the oxygen bottle first. Then prime the respirator."
endif
''',
'''
if fcPush == 1
    set @Step to 1
    PlaySound OBJSwitchButtonA
    MessageEx "File 81. A strip of film inside a bus timetable. Find the viewer."
elseif fcPush == 2 && @Step > 0
    set @Step to 2
    PlaySound OBJSwitchRadioOnOff
    MessageEx "A woman in a blue doorway. Alice Grey, in ink on the back. Type her card."
elseif fcPush == 3 && @Step == 2
    let @State := 2
    PlaySound OBJSwitchButtonA
else
    MessageEx "Find file 81 in the archive. Run the film through the viewer."
endif
'''
)

# Aid has a visible consequence on the next visit. Put the second actor in
# the room only after leaving it, so no one materialises in a conversation.
VISITORS=(
 ('Night electrician',0x104f02,0x3411a),('Martin Vale',0x104f07,0x8c83c),
 ('Ruth Watts',0xb8979,0x1cbdb),('Old Avery',0xb8977,0x18de5),
 ('Westbound courier',0x104f07,0x8c83c),('Ferry pilot',0x104f02,0x20423),
 ('Last man out',0x104f09,0xbf6fd),('Bus conductor',0xb8979,0x20423),
)
def guests(people):
    from .dialogue import person
    return b''.join(person(people[face],home(r)+0x41,label,r.key+'Visitor',0x2d+int(face==0xb8979),
                    [(gear,1),(0xf,5)],pack=0x26ad5) for r,(label,face,gear) in zip(REGIONS,VISITORS,strict=True))

# Each resolution has an immediate material effect, separate from the
# garage jobs. No second payday on the next trip.
AID=('SpareParts 2','WaterPurified 3','Ammo308 12','BrahminSteak 2',
     'RadAway 2','NVRepairKit 1','Stimpak 3','Mentats 2')
PRICE=('FissionBattery 1','Caps001 76','Caps001 90','BrahminSteak 1',
       'Caps001 106','SpareParts 4','Caps001 140','Caps001 128')
def waypoint_rule(n):
    if n in (2,5):return '''if @Clue
    let @Target := @Clue - 1
endif'''
    if n==3:return '''if @Step == 2
    set @Target to 1
endif'''
    if n==6:return '''if @Step == 4
    set @Target to 0
elseif @Step >= 5
    set @Target to 2
else
    set @Target to 1
endif'''
    return 'let @Target := @Step'

def generate():
    from .runtime import choose,emit
    from textwrap import indent
    visits=[]
    for r in REGIONS:
        visits.append((f'player.GetInCell {r.key}Room',
                       f'set FCWRegion to {r.number}\nCall (CompileScript "FCTheLongHaul/Room{r.number}.txt")'))
        shops=' || '.join(f'(player.GetInCell {r.key}Shop{i}Room)' for i in range(3))
        visits.append((shops,f'set FCWRegion to {r.number}\nCall (CompileScript "FCTheLongHaul/Evidence{r.number}.txt")'))
    emit('House','','',choose(visits))
    emit('Silence','','','''
if eval FCWR3HouseState == 1 && FCWR3HouseStep == 1
    set FCWR3HouseStep to 0
    if player.GetInCell FCWR3Room
        MessageEx "The wire went quiet. Key the transmitter twice."
    endif
endif''')
    for r,w,work,aid,take in zip(REGIONS,RESIDENTS,STEPS,AID,PRICE,strict=True):
        k=r.key
        prices=take.split()
        payout=f'let FCWPayout := FCWPayout + {prices[1]}' if prices[0]=='Caps001' else ''
        check=choose([(f'fcPush == {j+1} && (player.GetDistance {k}Machine{j}) > 350','return') for j in range(3)])
        script=f'''
let fcPush := @Push
set @Push to 0
if eval @State >= 1 && @Stage < 10
    SetStage @Job 10
    SetObjectiveDisplayed @Job 10 1
    set @Stage to 10
endif
if fcPush
{indent(check,'    ')}
    if @State == 0
        MessageEx "Talk to {w.lead} first."
    elseif @State == 1
{indent(work.strip(),'        ')}
    elseif @State == 2
        MessageEx "Check back with {w.lead}."
    else
        MessageEx "{w.name} is settled."
    endif
endif
if eval @State == 1 && fcPush
{indent(waypoint_rule(r.number),'    ')}
endif
if eval @State >= 2 && @Stage < 20
    SetObjectiveCompleted @Job 10 1
    SetStage @Job 20
    SetObjectiveDisplayed @Job 20 1
    set @Stage to 20
    {k}Signal.Enable
    MessageEx "{w.name}   /   Return to {w.lead}."
endif
if eval (@State == 3 || @State == 5) && @Stage < 100
    set @Stage to 100
    SetStage @Job 30
    if @State == 3
        set @State to 4
        let FCWRep := FCWRep + 1
        player.AddItem {aid}
    else
        set @State to 6
        let FCWRep := FCWRep - 1
        {k}Signal.Disable
        player.AddItem {take}
        {payout}
    endif
    SetObjectiveCompleted @Job 20 1
    SetStage @Job 100
    CompleteQuest @Job
    RewardXP {65+r.number*5}
endif
SetFunctionValue @Stage'''
        emit('Room'+str(r.number),'','int fcPush',script.replace('@',k+'House'))
