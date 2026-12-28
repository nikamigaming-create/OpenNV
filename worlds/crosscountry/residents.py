"""Eight small native quests. Each belongs to a person, a room and a physical prop."""
from dataclasses import dataclass
from .atlas import REGIONS

@dataclass(frozen=True)
class Resident:
    lead:str
    face:int
    suit:int
    hat:int
    role:str
    direction:str
    name:str
    objective:str
    hello:str
    night:str
    ask:str
    offer:str
    repeat:str
    hint:str
    give:str
    thanks:str
    take:str
    regret:str
    next:str
    later:str
    wrong:str
    after:str
    @property
    def female(self):return self.face in (0xb8965,0xb8979,0x104f05)
    @property
    def voice(self):return ('Female' if self.female else 'Male')+'Adult01Default'
    def lines(self):
        return (('',self.hello),('',self.night),(self.ask,self.offer),(self.repeat,self.hint),
                (self.give,self.thanks),(self.take,self.regret),(self.next,self.later),(self.wrong,self.after))

RESIDENTS=(
Resident('Louis Dunn',0xb8977,0x3411a,0x9b188,'ash',
 'elderly electrician, soft weathered voice, feeling his way around a familiar room',
 'By Touch','Ground the board, start the dynamo, then connect the line in Dunn & Vela Electrical.',
 "Oil on your shoes. You've been up around the pumps.",
 "Don't bother striking a match. I know this shop by heart.",
 "What's wrong with the board?",
 "My fingers can't find the old marks. Ground it first. Get the dynamo turning. Then, and only then, throw the line.",
 "Walk me through those switches again.",
 "Start with the ground. Then the dynamo. Line comes last, unless you fancy a new part in your hair.",
 "Put the charge through to the street.",
 "Hear it? That little buzz. I can find my own way home now.",
 "I need the battery for the road.",
 "Right. Take it. Just tell Kit I'll need her arm tonight.",
 "How was the walk home?",
 "Got lost. Had to ask a pretty girl for directions. Might do it again.",
 "Did Kit walk you home?",
 "Sure. She took me the long way so I couldn't count the steps."),
Resident('May Vale',0x104f05,0x20423,0,'willow',
 'woman in her twenties, affectionate but scared, laughing to keep from crying',
 'Keep the Room','Find the missing passenger claim in Room 6. Check the desk, then follow the clerk’s trail.',
 "You hear a bus come in, you wake me. Promise?",
 "I left the bathroom light on. You can see it from the highway.",
 "Whose boots are those by the bed?",
 "My husband's. He took a wrecker out in my slippers. The clerk hid his bus ticket somewhere. Check the typewriter.",
 "How do I find the ticket?",
 "He keeps a copy of every claim on that desk. See where he put the luggage.",
 "He has a seat. I'll keep the room paid up.",
 "Oh, thank you. I had this whole speech ready. I can't remember a word of it.",
 "I'll sell the seat. He has the truck.",
 "You think he'd be walking back in a pair of slippers if he still had a truck?",
 "Did he ever make the bus?",
 "He missed it. Walked in here at six. First thing he said was, where are my boots?",
 "Still waiting?",
 "Every morning somebody walks past the window. For a second, I'm sure it's him."),
Resident('Eli Watts',0x104f07,0x1cbdb,0x28ffa,'relay',
 'late night radio operator talking off the air, private, precise, with an ear for every sound',
 'Two Shorts','Key the transmitter twice within four seconds. Wait for the answer at the receiver.',
 "If I hold my breath, I can just make out the other end.",
 "Some nights that wire sings before I even plug it in.",
 "Who are you trying to reach?",
 "My sister has the night watch at the next cut. Two short calls on the transmitter. Then put your ear to the receiver.",
 "How short is short?",
 "Press twice. Take more than four seconds and she starts worrying. Listen for the answer at the other set.",
 "Send her your location.",
 "That's her. She always taps the last one a little too long.",
 "Keep the frequency clear for freight.",
 "I told her I'd call every night until she got home. You want to tell her why I stopped?",
 "What did she say?",
 "Same thing she always says. Put a sweater on. You're making me cold.",
 "Anyone use that freight channel?",
 "One word in six hours. Empty."),
Resident('Rosa Avery',0xb8965,0x1cbdb,0,'clover',
 'woman in her forties at a busy kitchen, soft practical humor, speaking softly to a guest',
 'Seventeen Bowls','Find the grain sack in Avery Cold Store. Bring one purified water to the cookpot.',
 "Sit still a minute. You're stirring up more dust than the mill.",
 "You missed supper. Hang on. Let me see how much is left.",
 "You always count the bowls twice?",
 "My dad keeps hiding his. Get the grain out of the cold locker. One bottle of clean water in that pot ought to stretch it.",
 "Can I get water here?",
 "I put a bottle in the key locker. Bring the grain first. Saves you carrying it twice.",
 "Fill his bowl before he notices.",
 "He'll say he isn't hungry. Wait till you see how fast he eats.",
 "Pack the last serving for me.",
 "It'll keep till noon. Give me his bowl. I'll wash it.",
 "How's the old man?",
 "Found him licking it clean. Claimed he was saving water.",
 "Want the bowl back?",
 "No. I got plenty of empty bowls."),
Resident('Bess Reed',0xb8979,0x18de5,0x78648,'rill',
 'elderly postal worker, wry and unhurried with a hint of a smile',
 'Forwarding Address','Read the forwarding slip at the sorting desk. Stamp the parcel for its current destination.',
 "You'd be surprised what people put in the post. I had a live hen once.",
 "Night collection. Anything you hand me now goes out at dawn.",
 "Why is that parcel still here?",
 "The family keeps moving. Look up the last address in the file, then use the proper stamp. I promised I'd get it there.",
 "Which stamp goes where?",
 "Kingman is west. The river is east. Read today's slip. The old label on that box is a liar.",
 "Send it on. No postage due.",
 "Good. He'll get his boots before he grows out of them.",
 "List it as lost and pay me the claim.",
 "Sign here. In ink. I want to remember how you spell your name.",
 "Did the parcel make it?",
 "Got a little envelope back. Two muddy footprints on the best paper I've ever seen.",
 "Anybody ask for it?",
 "Every Tuesday. He stands on a crate to see over the counter."),
Resident('Reed Pike',0x104f09,0x8c83c,0x73d57,'brass',
 'riverman with a heavy voice, trying to be reassuring over a loud engine',
 'Four Feet Clear','Set the intake gauge to four. The feed adds three feet and the drain takes two. Check the gauge.',
 "Step over that stain. I just got those boards dry.",
 "Last man down here swore he saw stars in the water. We're under twenty feet of concrete.",
 "How much water can this room take?",
 "Less than we've got. Four feet on the gauge and the ferry can come in. Feed adds three. Drain takes two.",
 "Tell me the numbers again.",
 "Read the glass. Add three at the feed, lose two at the drain. Check it again when you hit four.",
 "Open the ferry slip.",
 "See that speck? That's my boy. He painted the whole boat yellow so I could see him coming.",
 "Keep the slip closed. Salvage the motor.",
 "Just leave me the little skiff. I've still got people to bring over.",
 "How's the ferry?",
 "Running both ways. My boy wants to know if you'll christen her.",
 "Did you get everyone across?",
 "Three at a time. I can't feel my hands."),
Resident('Len Flint',0x104f02,0xbf6fd,0x28ffa,'wrench',
 'young miner trying to hide his panic, a dry cough in the voice, very close and urgent',
 'The Spare Lung','Open the oxygen bottle and prime the respirator at Flint Mine Rescue. Treat the cot with Medicine 35 or one Stimpak.',
 "Quiet. Hear the knocking? That's the return pipe.",
 "The night crew's still down there. Somebody's got to stay awake.",
 "Where's the rescue crew?",
 "Down the hole. All except me. Crack the oxygen bottle. Prime the respirator. I'll show you which cot to set up.",
 "What goes on the cot?",
 "One dose from a stim. Or set the pressure by hand if you know medicine. There's a kit back there.",
 "Save the mask for the last man out.",
 "I was supposed to wear that mask. I traded shifts with him so I could take my girl dancing.",
 "Sell the mask and split the money.",
 "I'll go down with a wet rag over my face. That's how my old man did it.",
 "How was the dance?",
 "Didn't make it. My girl came up here instead. We danced right there by the cot.",
 "How far did you get?",
 "To the first turn. I thought I'd never see daylight again."),
Resident('Alice Grey',0x104f05,0x1ba00,0,'button',
 'young adult survivor recovering scraps of a memory, bright faltering voice, very personal',
 'Number Eighty-One','Find file 81 in County Motor Records. Check it against the viewing machine, then type one passenger card.',
 "They keep calling me eighty-one. I don't think I like it.",
 "I dreamed I was on a bus. We kept going around the same block.",
 "Tell me what you remember.",
 "A painted door. Somebody playing a piano. They took a picture when I came in. Find file eighty-one and put it on the viewer.",
 "What do I do with the picture?",
 "Turn it over. If there's a name, type me up one of those little cards. I want to hold it.",
 "Alice Grey. There you are.",
 "Alice. Say it again. Please.",
 "You'd be safer without a name. I'll keep this.",
 "Then write a number on the back of your hand. See how long it takes before you answer to it.",
 "Where will you go, Alice?",
 "There's a town out west with a piano and a door painted blue. I'm going to knock.",
 "Do you remember me?",
 "Of course I do. You're the one who knows my name.")
)
assert len(RESIDENTS)==len(REGIONS)==8
for w in RESIDENTS:
    for prompt,line in w.lines():
        assert len(prompt)<=80 and len(line)<=149 and b'\0' not in line.encode('cp1252'),(w.lead,line)
