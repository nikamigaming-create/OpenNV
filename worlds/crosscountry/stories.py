"""Road stories. All spoken dialogue is new. The text is also the subtitle master."""
from dataclasses import dataclass
from .atlas import REGIONS

@dataclass(frozen=True)
class Job:
    name:str
    lead:str
    face:int
    suit:int
    hat:int
    mix:tuple
    pay:int
    xp:int
    subject:str
    thing:str
    skill:str
    check:int
    hello:str
    dark:str
    question:str
    offer:str
    clue:str
    quick:str
    passed:str
    help:str
    good:str
    sell:str
    bad:str
    news:str
    sting:str

    @property
    def female(self):return self.mix[0][1]=='f'
    @property
    def voice(self):return ('Female' if self.female else 'Male')+'Adult01Default'
    def lines(self,r):
        # Sequence is an on-disk contract with the INFO IDs and voice names.
        return [
            ('',self.hello),
            ('',self.dark),
            (self.question,self.offer),
            (f'Where in {r.end} do I look?',self.clue),
            (f'[{self.skill} {self.check}] {self.quick}',self.passed),
            (self.help,self.good),
            (self.sell,self.bad),
            ('How are things holding up?',self.news),
            ('Still sore about our deal?',self.sting)
        ]

JOBS=(
Job('The Last Light','Kit Vela',0xb8979,0xbf6fd,0x0,('af_kore','af_heart',.32,.946),
    60,100,'Fuse locker','ceramic breaker','Repair',30,
    "You're counting the miles to D.C.? Count the cars coming back.",
    "Kill your lights. Those boys on the ridge count headlights in pairs.",
    "Put me to work. What happened to the yard?",
    "The pump shorted. Took every light with it. Get the breaker from Black Cable. I'll pay you when I can see your face.",
    "Follow the string of lights. See the sandbags? Steel locker, right up against them.",
    "Bridge the burned contact with a piece of copper.",
    "Here, try my pliers. Hear that hum? We can throw the switch.",
    "Bring the whole night shift back online.",
    "Look at that. There's old Louis waving at us. Blind as a bat, and still on watch.",
    "One lamp at the gate. I keep the spare wire.",
    "One lamp. You'd better hope you're the first one in when it gets dark.",
    "Three trucks pulled in last night. One of them had peaches. Real peaches.",
    "I walk the fence with a candle. What do you think?"),
Job('No Vacancy','Gus Tiller',0x104f02,0x3411a,0x73d57,('am_michael','am_onyx',.38,.919),
    85,125,'Tow dispatch box','tow book','Speech',35,
    "You lose your car in Kingman, it'll be here in the morning. In pieces.",
    "Never ask a tow man why he's awake at three in the morning.",
    "What would it take to open the court?",
    "My drivers went out to Culvert Nine. Only thing that came back was a wheel. Bring me the tow book. I owe those families.",
    "Past the busted bus. There's a dispatch cabinet out by the wire. Might even be a rig worth taking.",
    "The night clerk can name every driver. Just ask him.",
    "Yeah. He knew the whole list by heart. Last name on it was his own brother.",
    "Clear their tabs. Open the yard.",
    "Done. Now hand me that chalk. I'm writing those names where the rain can't reach.",
    "Sell the debts. I get a cut.",
    "You and the bridge boys ought to get along just fine.",
    "They're sleeping four to a room again. A beautiful racket.",
    "I won't tow for you. Don't care how close you break down."),
Job('A Voice in the Cut','Nell Soto',0x104f05,0x153a0e,0,('af_sarah','af_alloy',.28,1.019),
    110,150,'Signal cabinet','relay contact','Science',40,
    "Slow down by the tracks. Somebody's listening for an engine.",
    "Someone's calling my number on a dead line. You hear that too?",
    "I'll take a look at your signal.",
    "The relay's stuck on red. Freight's rotting on the siding. There's a clean contact at Relay Mesa. Get it back in one piece.",
    "Past the last freight car, in the signal cabinet. Keep your head below the windows.",
    "Switch the relay to the spare circuit.",
    "Green on my board. Now we get to decide who hears us.",
    "Broadcast the all clear to the whole cut.",
    "That's my train. Five days late and she still whistles twice.",
    "Scramble the channel. Pay me out of the freight.",
    "I hope that crate of yours keeps you warm. Some of us sleep out here.",
    "I can hear the people at the next station arguing about soup. I missed that.",
    "Switch back to the public channel sometime. Hear what they call you."),
Job('Short Measure','Hollis Avery',0xb8977,0x1ba00,0xe2dd0,('am_echo','am_michael',.22,.9),
    100,150,'Weighmaster locker','weigh slip','Barter',35,
    "People come in hungry. Trucks leave here light. I got a problem with that.",
    "Wind's stopped. You can hear the rats working through the grain.",
    "I'll find the missing weight.",
    "The clinic signed for forty sacks. Got twelve. There's a carbon slip at Deadweight. Get me that and I'll find the thief.",
    "The weighmaster keeps his copies where he keeps his lunch. Steel locker, past the grain bins.",
    "Compare the grain tax with the axle count.",
    "Well I'll be. Same trailer came through twice. Different plates.",
    "Send the grain to the clinic.",
    "They can put the big pot back on. Take a bowl with you.",
    "Split the surplus with me.",
    "Surplus. Mighty clean word for it. Take your share and go.",
    "Been a long time since anybody here turned down seconds.",
    "Every time I see an empty bowl, there you are."),
Job('Return to Sender','Pearl Hart',0xb8965,0x2b385,0x78648,('af_bella','af_kore',.39,1.046),
    140,200,'Sorting cage box','consignment seal','Barter',45,
    "East of here they pay in bullets. West of here they just shoot you.",
    "Night mail. No signatures, no questions. That's how we got into this mess.",
    "I'm in. What's the trouble with the mail?",
    "Both brokers sold the same cargo. I need the brass seal from Dead Letter. Bring it here before anybody starts shooting.",
    "End of the road, by the fence. Look for a steel cabinet. And, uh... mind the postman.",
    "Both manifests use the same thumbprint.",
    "Oh, that's good. That's very good. Pick a buyer before they catch on.",
    "Honor the western freight contract.",
    "West gets the parts. East gets an apology. I'll let you deliver it.",
    "Give it to the eastern buyer for cash.",
    "They count fast when nobody's watching. Here's your cut.",
    "Got a postcard from the coast. No idea which one.",
    "West won't deal with me now. They used to bring the good coffee."),
Job('Two Red Lights','Otis Bell',0x104f09,0x34123,0x9b188,('am_fenrir','am_michael',.34,.94),
    175,250,'Pump crew cabinet','signal fuse','Repair',45,
    "First red light means stop. Second one means they're already on the bridge.",
    "Don't follow the lights on the river. Some of them walk.",
    "I can get the signals working.",
    "The intake crew kept a fuse at Intake Row. Go get it. I'll hold the crossing till you get back.",
    "Down past the tanks, in a steel cabinet. You'll see the fire barrel first.",
    "Run a wire back from the pump starter.",
    "Got a spark. If we jump it now, we've got one good shot.",
    "Give the waiting convoy a green light.",
    "That's the first truck across since the flood. That driver owes me a bottle.",
    "Hold the line and sell priority passage.",
    "I'll take the money. You tell the people on the bank.",
    "We moved a whole school across at dawn. They sang the entire way.",
    "Some of those people are still out there."),
Job('The Empty Cage','June Flint',0xb8979,0x340ff,0x28ffa,('af_heart','af_nicole',.34,.916),
    125,200,'Lamp room box','gauge float','Science',45,
    "We sent seven lamps down this morning. I want seven back.",
    "Keep your voice down. I'm listening for the cage.",
    "I'll check the flood alarm.",
    "The shaft's taking water. Get me a gauge float from Last Shift. I need to know when to pull them out.",
    "Stay out of the shaft. Lamp room box is outside, right where the spur runs out.",
    "Set the alarm by the pressure in the return pipe.",
    "That's high. That's way too high. Give me the switch.",
    "Sound the alarm. Evacuate the works.",
    "One, two, three... there he is. That's seven. That's all of them.",
    "Strip the copper first. We have time.",
    "You want copper? Take it. I'm going down there myself.",
    "Seven lamps hanging on the wall. Every night I count them anyway.",
    "I got them out. One of them won't walk again."),
Job('The Names We Keep','Vic Cross',0x104f07,0x1264fe,0,('am_eric','am_onyx',.44,.951),
    85,125,'Dispatch locker','gate register','Speech',50,
    "Long way between Vegas and D.C. Longer when you're walking.",
    "No headlights after midnight. I need to see who's behind you.",
    "I'll find your missing register.",
    "Somebody walked off with the gate list. Last stop was County Line. Find that book. We're sending a caravan west.",
    "See the burned trucks? Go right to the end of that street. Dispatch locker on the apron.",
    "Cross-check the drivers with the night watch.",
    "All accounted for. Except you. You want your name in here?",
    "Print the list. Let the families know.",
    "There. A name beside every number. That's how we know who made it.",
    "Leave us off the list. Slip me the bounty.",
    "All that road, and you'd rather be a ghost. Suit yourself.",
    "People keep asking about you. I tell them I saw you rolling.",
    "Nobody saw you. That's what you paid for.")
)

assert len(REGIONS)==len(JOBS)
for region,job in zip(REGIONS,JOBS):
    for prompt,reply in job.lines(region):
        assert len(prompt)<81 and len(reply)<150 and b'\0' not in reply.encode('cp1252')
