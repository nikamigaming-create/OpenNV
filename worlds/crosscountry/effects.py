"""Personal effects in the side rooms. Native keys and locks mean a player
can trace the story in either direction, or spend a bobby pin and skip ahead.
The first and last letter need not be in the same order as the road.
"""
from dataclasses import dataclass
from .records import rec,sub,P
from .waysides import SHOPS,key,address
from .atlas import REGIONS
from .places import PROPS

@dataclass(frozen=True)
class Find:
    prop:str
    label:str
    heading:str
    letter:str
    contents:tuple=()

# Source of a key, its destination and lock difficulty. Each pair refers to
# the local shop indices, independent of which direction the trip started.
LINKS=(
    ((0,1,25),(1,2,50)), ((1,0,25),), ((2,0,25),(0,1,50)),
    ((0,2,50),(1,2,50)), ((1,0,50),(1,2,25)), ((1,2,50),(2,0,25)),
    ((2,1,25),(2,0,50)), ((0,2,25),(2,1,25)),
)
FINDS=(
    (Find('duffel','Lou’s bunk roll','Take the top one',
          "Hank snores, the dog steals blankets and if you’re a day man I’m sorry about the boots.\n\nYou can have the top one. Put the donor index key back in this bag when you’re through.",
          ((0x1519e,1),)),
     Find('file','Donor index','One pint over',
          "Louis Bridges gave twice on Wednesday. He insisted the second pint was his brother’s and he was just bringing it in.\n\nHis brother’s key goes back to the switch house at Black Cable. Tell him Lou paid for the ride home.",
          ((0x15169,1),)),
     Find('parts','Splice box 22','A letter under the winding',
          "Lou, I saw the truck leave. I saw you wave. You weren’t in it.\n\nI’ve got the line working from here to the bunkhouse. Pick up once. You don’t have to say anything.",
          ((0x140a68,1),(0x22102,2)))),
    (Find('case','Red overnight case','Make a wish',
          "There were nine of us in the picture. I thought the last boy was a stranger until I remembered how long you wore my coat.\n\nI’m bringing the cake. You go find a match.",
          ((0x1f21f,1),(0xe2f6c,1))),
     Find('box','House cut','Manager’s chalkboard',
          "Cash only. Leave your weapon in the tub. The man in Room 3 says to keep the noise down after eight, on account of the birthday.\n\nHe left his key here last year. See what he wants done with it.",
          ((0xf,14),(0x34067,1))),
     Find('locker','Tow operator’s cage','Nine Mile dispatch',
          "Call from the motor court again. No vehicle this time. Wants me to pull the door off Three.\n\nI could hear them singing in there plain as day. I said I’d come when the song was over. It isn’t over.",
          ((0x31944,2),(0x5b6d0,1)))),
    (Find('box','Dispatch bread tin','Do not boil',
          "Ruth, I watched it run pink in the sink. Not rust. Same pink as the dye they use to mark freight at the siding.\n\nI’m going down to the cistern. Keep the other key.",
          ((0x3359c,1),)),
     Find('parts','Backwash tools','Undertrack tally',
          "Six drums signed for at the platform. Five on the manifest. Found the last one here with the hoops sawn through.\n\nI put that night’s train times in the signal box. Don’t let the company read them first.",
          ((0x15167,2),(0x22109,1))),
     Find('file','Signalman’s watch','Train times',
          "9.16 freight, dead slow. 9.20 a man walks out on the track. 9.22 all lights out.\n\n9.53 Ruth’s kitchen light. Spare key’s on the ring. Somebody go wake her.",
          ((0x15168,1),))),
    (Find('file','Seed board receipts','Payment in kind',
          "Mrs. Brick brought in an envelope with thirty beans in it and paid off a year of debt. When they laughed she made them count to thirty.\n\nOne spare key for her seed chest. Take a bean if you’ll plant it.",
          ((0x151a0,2),)),
     Find('parts','Night foreman’s toolbox','The other key',
          "When the elevator jammed she walked right in here and put a hatpin in the governor. Just like that.\n\nShe made me a key too. If she doesn’t make it back to the farm I’m to water the beans. With what, she didn’t say.",
          ((0x220fe,1),)),
     Find('box','Mrs. Brick’s seed chest','Thirty next spring',
          "Scratch the skin with a file. Soak them overnight. You boys are always in such a hurry.\n\nPlant one by my window. I’ll know you’ve been.",
          ((0x151a0,3),(0x151a4,2)))),
    (Find('locker','Confiscated parcels','An inspector’s confession',
          "I kept opening the letters. Sometimes all the man had to say was the price of gas at Amarillo. I know what he ate last Friday and I’ve never met him.\n\nHis wife lives upstairs at Westcott. I’ll take these back tomorrow.",
          ((0x15169,1),(0x15167,1))),
     Find('duffel','Mrs. Cole’s carpetbag','To the night clerk',
          "The inspector thinks he’s the only one with a key. Give these to somebody going east. One’s for his locker. The little one fits the unclaimed bin at Dead Letter.\n\nIf you find the photo, I’d like to see how my garden looks.",
          ((0x34067,2),)),
     Find('file','Unclaimed bin','On the back of a photograph',
          "Rained all through June. That’s the wall where we put our initials. That’s my thumb in the corner. I took this one for you.\n\nThe white spots aren’t the film. Those are your roses.",
          ((0x34062,1),(0xf,17)))),
    (Find('file','Admission slips','Without a name',
          "Male, pulled out below the lock. Couldn’t remember his name until the man from the flat came to light the stove. Then he remembered both their names.\n\nDischarged on foot. Together.",
          ((0x15169,2),(0x34051,1))),
     Find('parts','Chandler’s brass box','A defective pair',
          "The lamplighter brought both lamps back full of river water. Says he wants his money. Says he’ll take four more instead.\n\nBring them up to his flat at Intake Row. He left the key with me.",
          ((0x5516b,2),)),
     Find('case','Lamp wicks','Watch bill',
          "They won’t let me into the infirmary at night. I’ve got my brother’s old clerk key. I’ll walk over after last light and look for his name again.\n\nKeep a lamp lit in the west window. He knows it.",
          ((0x220fc,1),(0x15168,2)))),
    (Find('box','Strike fund','By a show of hands',
          "First vote went six to one. We ran it again after the lights came back. Seven to nothing.\n\nIf the company comes for the fund, show them the minutes. I put the money in seventeen.",
          ((0x34067,4),)),
     Find('locker','No. 17 coal locker','A note in the change',
          "I spent four caps on lamp oil. Every other cap is here. Count them if it makes you happy, just don’t wake the baby.\n\nTake half to the widows’ box before the next shift comes in.",
          ((0xf,46),(0x15167,1))),
     Find('case','Widows’ box','Two keys on a string',
          "One for the chapel fund. One for Company House 17. That was where we put the men up when the cage broke.\n\nStrike the word widows from the sign. Two of them keep coming here to see their wives.",
          ((0x2210c,1),))),
    (Find('parts','Wrecker’s call box','Passenger 81',
          "Cut the roof off. She came out clutching a baseball. Didn’t lose a finger.\n\nPut her things at County Line triage. If anybody comes asking, have them tell you what’s written on the ball before you give it back.",
          ((0x2210d,1),)),
     Find('duffel','Visiting team','Bottom of the ninth',
          "It says THIS SIDE UP. My father wrote it when I was little so I’d know how to catch it.\n\nIf you see Vic at the yard, tell him his seat’s still good and I’m batting third.\n\nAlice",
          ((0x2b410,1),(0x15169,1),(0x140a68,1))),
     Find('box','Patient 81’s effects','Transfer order',
          "No broken bones. Sent her over to the driver rest stop with her glove and the biggest man on duty. She’s been teaching him to pitch.\n\nFound the other key in her shoe.",
          ((0x2b40b,1),))),
)

def links(r):
    table=LINKS[r.number-1]
    available=set(range(3))-{to for _,to,_ in table}
    for _ in range(3):
        available.update({to for src,to,_ in table if src in available})
    if len(available)!=3:raise ValueError(('Circular key locations',r.key))
    doors={}
    for _,to,difficulty in table:
        if doors.setdefault(to,difficulty)!=difficulty:raise ValueError(('Conflicting locks',r.key))
    return doors

def lock(r,index):
    required=links(r)
    if index not in required:return b''
    return sub('XLOC',P('<B3xI12x',required[index],address(r,index)+8))

def definitions(files):
    shapes={}
    wanted={PROPS[item.prop][0] for row in FINDS for item in row}
    blank=None
    for src in files:
        for fid,fields in src.named(b'CONT'):
            if fid in wanted:shapes[fid]=dict(fields)
        for fid,fields in src.named(b'KEYM'):
            if fid==0x173720:blank=dict(fields)
    if not blank or set(shapes)!=wanted:raise ValueError('Missing native key or container models')
    keys=bytearray()
    notes=bytearray()
    cases=bytearray()
    for r,row,shops in zip(REGIONS,FINDS,SHOPS,strict=True):
        for ix,item in enumerate(row):
            stem=key(r,ix)
            i=address(r,ix)
            if ix in links(r):
                title=shops[ix].name+' key'
                ring=sub('EDID',stem+'Key')+sub('OBND',blank[b'OBND'])+sub('FULL',title)
                for tag in ('MODL','ICON','MICO'):ring+=sub(tag,blank[tag.encode()])
                keys+=rec('KEYM',i+8,ring+sub('DATA',bytes(8)))
            note=sub('EDID',stem+'Note')+sub('OBND',bytes(12))+sub('FULL',item.heading)
            notes+=rec('NOTE',i+7,note+sub('DATA',b'\1')+sub('TNAM',item.letter.replace('\n','\r\n')))
            d=shapes[PROPS[item.prop][0]]
            case=sub('EDID',stem+'Case')+sub('OBND',d[b'OBND'])+sub('FULL',item.label)+sub('MODL',d[b'MODL'])
            gives=[(address(r,to)+8,1) for src,to,_ in LINKS[r.number-1] if src==ix]
            for obj,n in ((i+7,1),*gives,*item.contents):
                case+=sub('CNTO',P('<Ii',obj,n))
            cases+=rec('CONT',i+5,case+sub('DATA',bytes(5)))
    return notes,cases,keys
