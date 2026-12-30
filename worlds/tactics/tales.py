"""What there is to do in each mission, told in our own words. Who, where and why are the original's; the sentences are not.

``build`` turns this into a quest in the journal, conversations and a script. A further mission is a further ``Tale``.
Places are in units of the game, on the map of the mission. People are named by the numbers the original gives them.
"""
from collections import namedtuple

Zone = namedtuple('Zone', 'west south east north')

# How a goal is reached.
Reach = namedtuple('Reach', 'zone')                    # the player stands there
Kill = namedtuple('Kill', 'people')                    # all of them are dead
Flag = namedtuple('Flag', 'name')                      # somebody said it: see ``Line.sets``
Bring = namedtuple('Bring', 'person')                  # somebody who follows stands on the way out

Goal = namedtuple('Goal', 'number words how xp after marks extra', defaults=((), None, False))
"""``after``: goals that come first. ``marks``: the flag that is 1 from then on. ``extra``: nobody has to do it."""
Line = namedtuple('Line', 'asked answer when sets', defaults=((), None))
"""``asked``: what the player says, nothing for a greeting. ``when``: (flag, value) that all have to fit. ``sets``: (flag, value)."""
Speaker = namedtuple('Speaker', 'person voice lines')
Bark = namedtuple('Bark', 'recruit answer')
Shout = namedtuple('Shout', 'person near answer voice')
Gift = namedtuple('Gift', 'flag things')               # what the player gets when a flag is set, once
Way = namedtuple('Way', 'button to')                   # ``to``: a mission, or nothing to stay
Tale = namedtuple('Tale', 'briefing goals names speakers shouts gifts arrive done out end ways follows runs truck aside parts quiet', defaults=(0,))
"""``out``: where the road leaves. ``follows``: {person: flag}, 1 asks them to follow and 3 to wait. ``runs``: {person: flag}, off they go.
``truck``: east, north and heading of the player's own truck, and ``aside`` where the squad waits while the player works on it.
``quiet``: the camp sleeps and the squad holds its fire, until shots fall or this goal is reached."""

STIMPAK, POWDER, DYNAMITE = 0x15169, 'healing powder', 0xba0f3
ARM = 'arm'

OLD_TRIBAL = 'An old Native American man, a village elder. Slow, dry, dignified, a deep worn voice, amused without showing it. Close microphone, no music.'

TALES = {
    'mission01': Tale(
        briefing=(
            "Corporal Stroud, Brotherhood of Steel. The Midwest kind, a long walk from any other kind.%r%rThe village over the gorge is Brahmin Wood. Raiders took it last week and have been eating its cattle since.",
            "The one in charge calls himself Horus. Without him the rest are a crowd with guns. Some villagers sit in a hut with two guards outside.%r%rThe village gets its cows back, the Brotherhood gets a friendly village, and you get a road north. Stroud has already decided that you are coming."),
        goals=(
            Goal(10, 'Cross the gorge into Brahmin Wood', Reach(Zone(-1900, -5200, 4400, 4900)), 50),
            Goal(20, 'Find Horus and end it', Kill((480,)), 300, marks='Won'),
            Goal(30, '(Optional) Deal with the two guards of the prisoners', Kill((173, 947)), 100, marks='Freed', extra=True),
            Goal(40, 'Tell Charon, the elder, that Horus is dead', Flag('Thanked'), 100, (20,)),
            Goal(50, 'Take the road west, out of the trees', Reach(Zone(-6500, -3900, -5700, -2900)), 50, (40,))),
        names={480: 'Horus', 673: 'Charon'},
        speakers=(
            Speaker(673, OLD_TRIBAL, (
                Line('', 'They are over there. You are over here. I am old, but even I can see the trouble with that.', (('Won', 0),)),
                Line('', 'It has gone quiet. Quiet is how it used to sound here.', (('Won', 1), ('Thanked', 0))),
                Line('', 'The brahmin have asked after you. Both heads.', (('Thanked', 1),)),
                Line('Who is Horus?', 'A loud man. He took my chair. It is not a good chair. But nine elders have sat in it, and now he has.', (('Won', 0),)),
                Line('Where are your people?', 'Some here. Some behind a door on the far side, with two men in front of it. The brahmin are everywhere. Nobody has ever locked up a brahmin for long.', (('Won', 0),)),
                Line('Horus is dead.', 'Then I will have the chair washed. Take this. We found it in a wall and have been polite to it ever since. The road west is open. Go before the feast begins, or you will be here for a week.', (('Won', 1), ('Thanked', 0)), ('Thanked', 1)))),
            Speaker(167, 'A middle aged Native American man, a shaman. Warm, sly, half whispering, enjoys himself. Close microphone, no music.', (
                Line('', 'Walk softly. The spirits are asleep, and so is my brother in law.'),
                Line('Can you help us?', 'This powder closes wounds. It also makes you tell the truth about your mother, for about an hour.', (('Powder', 0),), ('Powder', 1)))),
            Speaker(474, 'An American army lieutenant of about forty. Clipped, tired, bored by danger, speaks through a helmet. Close microphone, no music.', (
                Line('', 'Keep your head below the wall. They sent me new people, and I have signed for all of you.', (('Won', 0),)),
                Line('', 'That was him? Good. I have a form for that. I have one for everything.', (('Won', 1),)),
                Line('What is the plan?', 'Over the bridge, through the gate, find Horus. We tried it in another order, and that is why there is room on the truck.', (('Won', 0),)))),
            Speaker(924, 'A young Native American man, a prisoner. Hushed, fast, close to laughing from fear. Close microphone, no music.', (
                Line('', 'Quiet. The two outside have a bet on which of us cries first.', (('Freed', 0),)),
                Line('', 'Is it over? Then somebody has to milk the brahmin. It has been four days. They will be furious.', (('Freed', 1),)))),
            Speaker(153, 'A young Native American man, a prisoner. Flat, exhausted, very dry. Close microphone, no music.', (
                Line('', 'I have won eleven caps from the guards. They say I can have them at the funeral.', (('Freed', 0),)),
                Line('', 'Nobody has my eleven caps, by any chance?', (('Freed', 1),))))),
        shouts=(Shout(480, 1400, 'Who let them over the bridge? That was the one job! The bridge!', 'A huge American raider boss. Roaring, offended, theatrical. Close microphone, no music.'),),
        gifts=(Gift('Thanked', ((DYNAMITE, 4), (STIMPAK, 2))), Gift('Powder', ((POWDER, 4),))),
        arrive=(Bark(0, "Stay behind me until I say otherwise. I won't say otherwise."), Bark(1, "I've counted eleven of them. The twelfth one is counting us."), Bark(2, "I'm the medic. I trained on cattle. If you go down, lie still, and don't moo.")),
        done=(Bark(1, 'He looked taller from over there.'), Bark(2, 'The cows are fine. I checked them first. Old habit.'), Bark(0, 'Go and tell the elder. Wipe your boots.')),
        out=(-6050, -3380), end="The road runs west, out of the trees. The Brotherhood's truck is loaded, and Stroud is already in the front seat.%r%rThe village waves. The brahmin do not.",
        ways=(Way('On to Freeport', 'mission02'), Way('Stay a while', None)),
        follows={}, runs={}, truck=(-4864, -3488, 90), aside=(-5450, -3620), parts=((-3300, 2100), (3900, 3950), (-900, -4500))),

    'mission02': Tale(
        briefing=(
            "Brahmin Wood gave you a feast. Somewhere between the second barrel and the third, somebody put Charon in a sack and carried him off.%r%rThe sack went to Freeport, a camp of raiders on the river road. They are drunk from their last raid. That will not last.",
            "One of them takes Brotherhood money: Cypher, at the south end of the camp. He knows which tent. Do not shoot him, he has been paid in advance.%r%rGet Charon out alive, to the open ground in the north-east. Your squad holds its fire until you say otherwise, or until the camp wakes up. It will, once he is gone."),
        goals=(
            Goal(10, "Speak with Cypher, the Brotherhood's man in the camp", Flag('Met'), 75),
            Goal(20, 'Find Charon', Flag('Found'), 150),
            Goal(30, 'Bring Charon to the open ground in the north-east', Bring(76), 300, (20,), 'Safe'),
            Goal(40, '(Optional) Let Ripley go', Flag('Loose'), 100, (10,), extra=True),
            Goal(50, "(Optional) Settle things with O'Reilly", Kill((420,)), 200, (20,), extra=True)),
        names={111: 'Ripley'},
        speakers=(
            Speaker(419, 'A lean American raider of about thirty who sells secrets. Low, quick, out of the corner of his mouth. Close microphone, no music.', (
                Line('', "Don't look at me. Look at the river. You're admiring the river.", (('Met', 0),)),
                Line('', "We never spoke. We're very good at it.", (('Met', 1),)),
                Line('Where is Charon?', "A tent, north and east of here, past the big road. I'd go now. They're drunk, and drunk has an end.", (('Met', 0),), ('Met', 1)),
                Line('What do they pay you?', "Less than you do. That's the story of my whole life."))),
            Speaker(76, OLD_TRIBAL, (
                Line('', 'They put me in a sack. I have sat in council for thirty years, and they put me in a sack.', (('Found', 0),)),
                Line('', 'Lead on. I would like to die in a chair.', (('Found', 1), ('Safe', 0))),
                Line('', 'From here I know the way. It smells of brahmin. Thank you. Again.', (('Safe', 1),)),
                Line('We are getting you out.', "Good. O'Reilly keeps what he steals in his own tent, if you have a score to settle. I have one, but I also have a knee.", (('Found', 0),), ('Found', 1)),
                Line('Follow me.', 'I will be behind you. Not close behind you. You seem to attract things.', (('Found', 1), ('Safe', 0), ('Follow', 0)), ('Follow', 1)),
                Line('Wait here.', 'I am good at waiting. Ask the sack.', (('Follow', 2), ('Safe', 0)), ('Follow', 3)))),
            Speaker(111, 'A young American woman, a prisoner. Whispering, urgent, brave. Close microphone, no music.', (
                Line('', "You're not one of them. You washed. Please, get me out of here.", (('Loose', 0),)),
                Line('Go. The way out is north-east.', "Great Bend. That's my town. If you ever get there, say my name, and nobody will let you pay.", (('Loose', 0),), ('Loose', 1)),
                Line('', "I'm going, I'm going.", (('Loose', 2),))))),
        shouts=(Shout(420, 1500, "Up! Everybody up! Whoever's still lying down is fired!", 'A huge Irish American raider boss, hung over. Bellowing, hoarse. Close microphone, no music.'),),
        gifts=(),
        arrive=(Bark(3, 'Calder. I ran the ferry here until they sank it. They were on it at the time.'), Bark(0, 'Quiet goes in first. Loud comes out last.'), Bark(2, "Somebody in there has a cough. I don't like that cough.")),
        done=(Bark(2, 'One elder, no holes. That is a good day in my trade.'), Bark(1, 'You could see the river from here. Before the shooting, I mean.'), Bark(3, 'If anybody finds a ferry, it was mine.')),
        out=(5000, 4900), end="Charon goes home on the first cart. The truck goes the other way, up to the quarries of Rock Falls, where whoever paid for that sack is waiting for it.",
        ways=(Way('On to Rock Falls', 'mission03'), Way('Back to Brahmin Wood', 'mission01'), Way('Stay a while', None)),
        follows={76: 'Follow'}, runs={111: 'Loose'}, truck=None, aside=None, parts=(), quiet=20),

    'mission03': Tale(
        briefing=(
            "Everything so far was somebody's idea. Four people had it: Jesse, Daisy, Luke and Bo. They share a quarry town above the falls, and they share nothing else.%r%rEnd all four, and the raiders of this river are only people with bad manners.",
            "There is a scribe in there too, a man called Diesoon, made to study a machine arm that nobody can name. The elders want the arm. He would like to be included.%r%rBring both to the south-west corner, by the road you came on."),
        goals=(
            Goal(10, 'Kill Luke', Kill((826,)), 150),
            Goal(11, 'Kill Daisy', Kill((836,)), 150),
            Goal(12, 'Kill Bo', Kill((348,)), 150),
            Goal(13, 'Kill Jesse', Kill((784,)), 200),
            Goal(20, 'Find Diesoon and the machine arm', Flag('Arm'), 150),
            Goal(30, 'Bring Diesoon to the road in the south-west', Bring(553), 300, (20,), 'Safe'),
            Goal(40, '(Optional) Send Nanuk home', Flag('Loose'), 100, extra=True)),
        names={784: 'Jesse', 836: 'Daisy', 348: 'Bo', 826: 'Luke', 553: 'Diesoon', 51: 'Nanuk'},
        speakers=(
            Speaker(553, 'A nervous, precise American scholar of about fifty. Fussy, polite, talks when afraid. Close microphone, no music.', (
                Line('', 'Are you the Brotherhood? I was on my way to join you. I would like it noted that I left on time.', (('Arm', 0),)),
                Line('', 'I began to count the guards. Then I stopped, for my health.', (('Arm', 1), ('Safe', 0))),
                Line('', 'Is that soup? The Brotherhood has soup? Then I have joined the right side.', (('Safe', 1),)),
                Line('What is that machine?', 'An arm. No maker, no screws, and no idea what it used to be attached to. I have stopped asking how big the rest is.'),
                Line("Give me the arm, and I'll get you out.", 'Agreed. It is heavier than it looks, and on Tuesday it moved. Say when, and I shall be behind you.', (('Arm', 0),), ('Arm', 1)),
                Line('Follow me.', 'Behind you. Directly behind you. In line with you, if possible.', (('Arm', 1), ('Safe', 0), ('Follow', 0)), ('Follow', 1)),
                Line('Wait here.', 'Here? Very well. I shall be a barrel.', (('Follow', 2), ('Safe', 0)), ('Follow', 3)))),
            Speaker(51, 'A big, gentle young tribal man with simple English. Slow, relieved, proud. Close microphone, no music.', (
                Line('', 'You are not Daisy. Good. Today is already better.', (('Loose', 0),)),
                Line('You can go home.', 'Nanuk goes. Nanuk goes fast. If somebody asks, Nanuk was very brave.', (('Loose', 0),), ('Loose', 1)),
                Line('', 'Nanuk is still going.', (('Loose', 2),))))),
        shouts=(Shout(784, 1500, 'Four of us to pick from, and you came to me first? I almost like you.', 'A big American gang boss of about fifty. Slow, grinning, southern. Close microphone, no music.'),),
        gifts=(Gift('Arm', ((ARM, 1),)),),
        arrive=(Bark(4, 'Ottoway, demolitions. Nine and a half fingers. The half taught me more than the rest.'), Bark(1, 'Four leaders. My father had four bosses. Nothing ever got done.'), Bark(0, "This is the last name on my list. Let's not add to the list.")),
        done=(Bark(4, 'Can we keep the arm? No? Can I ask again tomorrow?'), Bark(2, 'Everybody walked in, and everybody walked out. I had bandages for three.'), Bark(0, "Go home. That is an order, and it's a good one.")),
        out=(-6500, -5700), end="Four names, four lines through them. The scribe has a bed and a number, the arm has a crate with three locks, and Stroud has stopped calling you 'that one'.%r%rThe truck goes back the way it came.",
        ways=(Way('Back to Brahmin Wood', 'mission01'), Way('Stay a while', None)),
        follows={553: 'Follow'}, runs={51: 'Loose'}, truck=None, aside=None, parts=()),
}
