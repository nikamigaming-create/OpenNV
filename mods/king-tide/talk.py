"""What the people of King Tide say. Every line has its own recording, made by voices.py.

The sisters, the clerk and the valet answer when somebody speaks to them. The squad speaks up by itself: data/nvse/.../Banter.txt asks for its lines.
"""
from collections import namedtuple

from company import BOAT_PEOPLE, CLERK, OLD_WOMAN, SISTERS, SOLDIERLY_MAN, SQUAD, YOUNG_WOMAN
from kit.records import OWN, P, field, group, record
from kit.scripts import CAPS, NOTHING, script
from kit.theirs import borrowed

KEY = 'KingTideTa'                         # the game cuts the names of sound files after ten letters of the quest, so it has no more
QUEST, ROW, BANTER = OWN | 0x2626, OWN | 0x2627, OWN | 0x2629     # the quest of the talk, the quest of the sisters, the squad's lines
PARKING, VALET = OWN | 0x2794, OWN | 0x2795             # the quest of the car, and the robot that has kept it
ROOM = 16                                               # everybody has room for so many lines
# By speaker, in the order of SPEAKERS. The numbers after the first six were taken when the valet came, those after him with the boat people.
VOICES = *(OWN | 0x2620 + n for n in range(6)), OWN | 0x2796, *(OWN | 0x3680 + n for n in range(5))
LINES = *(OWN | 0x2660 + n * ROOM for n in range(6)), OWN | 0x27c0, *(OWN | 0x3800 + n * ROOM for n in range(5))
TOPICS = *(OWN | 0x26c0 + n * ROOM for n in range(6)), OWN | 0x27d0, *(OWN | 0x3880 + n * ROOM for n in range(5))
GREETING, GET_IS_ID, GET_STAGE, GET_ITEM_COUNT = 0xc8, 72, 58, 47
IS, AT_LEAST, BELOW = 0, 0x60, 0x80
WHO_SPEAKS, WHO_LISTENS = 0, 1
TIP = 50                                                # caps
HAS_SCRIPT = 0x2000                                     # without it the game never looks for the script of an answer

Line = namedtuple('Line', 'asked answer when goes_to costs recorded', defaults=(None, None, 0, True))
"""``asked``: what the player says; nothing for the greeting. ``when``: (IS or BELOW, stage of the speaker's quest) for lines that have their
time. ``goes_to``: the stage that begins with it. ``costs``: caps without which it cannot be said. ``recorded``: whether it has been spoken."""
# ``voice``: how the voice was designed, in words for the studio. ``theirs``: a voice of the game that goes on shouting in fights, as (number, name).
# ``quest``: the one that the stages of the lines belong to.
Speaker = namedtuple('Speaker', 'name form woman voice lines theirs quest', defaults=(None, ROW))
SPEAKERS = (
    Speaker('Ardith', SISTERS, 1, 'An American woman of about sixty five from the Gulf coast. Low, dry, unhurried, a little hoarse. She states facts and leaves it at that. Close microphone, no music.', (
        Line('', "Truck goes there. Dog goes where it likes. You're dry until you say otherwise."),
        Line('Who is your partner?', "I don't have a partner. I have a tank, and somebody downstairs drinks out of it."),
        Line('How do I get to Miami?', "Not in that. Go down and take the boat. Don't tell her I said so. Don't tell her I said anything."),
        Line('What is in the box on the rope?', "The money. She pulls it down on Mondays, I pull it up on Tuesdays. It has never been one cap short. That's what I can't forgive."),
        Line('What happened between you two?', "We both rang the hotel, the night before the water. I rang first. She says she rang first. It's written in their book. You want to be useful, go and read it.", (BELOW, 10), 10),
        Line('I have the page from the hotel.', "Same minute. One room each. I paid for hers, and she... she paid for mine. Well. Go and tell her that her pump leaks. No. Tell her I know it doesn't.", (IS, 20), 30))),
    Speaker('Nell', SISTERS + 1, 1, 'An American woman of about sixty from the Florida swamps. Lighter and quicker than her years, amused, a warm rasp, southern vowels. Close microphone, no music.', (
        Line('', "Mind the gap. The gap is most of Florida."),
        Line("Why don't you talk to your sister?", "I said the water would come. She said the water would come. We can't both have been right."),
        Line('Can I take the boat?', "Take her. Sit down, hold on, and if something knocks from below, don't knock back. She'll go to Miami. She always does."),
        Line('What lives out there?', "Gators. Two heads and one stomach. They argue about who gets to eat. You want to be past them while they're still arguing."),
        Line('Who was right about the flood?', "We both rang the hotel, the night before. Somebody rang first, and that somebody was me. The night clerk has it in his book. Take the boat and look.", (BELOW, 10), 10),
        Line('Ardith says your pump does not leak.', "She said that? Out loud? Then take what's in the box. Tomorrow it comes up light, and she'll have to climb down here and shout at me. I've missed that.", (IS, 30), 40))),
    Speaker('Pell', CLERK, 0, 'An old American man, a night clerk in a grand hotel. Soft, courteous, very tired, perfect manners, every word in its place. Close microphone, no music.', (
        Line('', "Good evening. The pool is open. The lobby is closed. The lobby is also the pool."),
        Line('I was told there is a room under my name.', "There is. Eleven oh one. Paid until the end of the world, and then somebody came by and paid again. There are two names on it. I may not say whose the other one is."),
        Line('Where are the other guests?', "Below. We have had no complaints since the water reached the complaints desk."),
        Line('How long have you worked nights?', "It has been one night so far. A long one. I am told there is a day shift."),
        Line('Two sisters named Hobbs rang here once.', "They did. In the same minute, on two lines. Each of them took one room, for the other. I offered both of them a double. Both said the other one snores. Here is the page.", (IS, 10), 20),
        Line('What is that on the second hook?', "A ticket for the garage. It goes with the other name, so I may not offer it to you. I can, however, look at the bell for a moment. The service lift is on my left.", recorded=False))),
    # The squad, three lines each: in the boat, on the way to the landing, and when the night is over.
    Speaker('Brill', SQUAD, 1, 'A Black American woman of about sixty, an army sergeant. Deep, level, worn, used to being obeyed and never loud. Dry humour with a straight face. Close microphone, no music.', (
        Line('', "Eyes on the water. If it blinks, it's not a log."), Line('', "That sign had no power this morning. Somebody would like us to come closer."), Line('', "Count yourselves. Good. Same number as breakfast.")), (OLD_WOMAN, 'FemaleOld01')),
    Speaker('Pardo', SQUAD + 1, 0, 'A Hispanic American man of about forty five, an army mechanic. Gruff, quick, warm underneath, always defending his engine. Close microphone, no music.', (
        Line('', "Engine's fine. That noise is the engine being fine."), Line('', "Three of us in a boat, and one hard hat. You will all be sorry when the pelicans come."), Line('', "That pelican had my sandwich. I saw its face. It saw mine.")), (SOLDIERLY_MAN, 'MaleAdult01DefaultB')),
    Speaker('Sato', SQUAD + 2, 1, 'A young Japanese American woman, about twenty two, a private and a marksman. Clear, light, precise, hiding that she is afraid of deep water. Close microphone, no music.', (
        Line('', "How deep is it here? I'm only asking for the report."), Line('', "I can hit a bird at three hundred metres. I'd just rather do it from something that doesn't move."), Line('', "The roof is good. I like roofs. We could stay on the roof.")), (YOUNG_WOMAN, 'FemaleAdult01Default')),
    # A Mister Handy. Without the car's own mod stage 15 never comes, and then the ticket gets the answer for an empty space.
    Speaker('Valet', VALET, 0, 'A robot butler with an old fashioned British stage voice, heard through a small metal speaker. Immaculate, patient, faintly hurt, every consonant polished. Dry, never cheerful. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "Good evening. You are standing in the exit. May I see your ticket?", (BELOW, 20)),
        Line('', "She is yours. I am merely standing here. With my claw out. For the air.", (IS, 20)),
        Line('', "Mind the kerb on the way up. And thank you. I shall be insufferable about it to the lift.", (IS, 25)),
        Line('', "Welcome back. We parted rather quickly, you and I. I have gone over it many times.", (IS, 30)),
        Line('', "Welcome back. I have kept your place dry. I have also kept the fifty caps. In the evenings I look at them.", (IS, 35)),
        Line('I have a ticket.', "So you have. Number two. And I have a space with a name on it, and no car in the space. It has never happened before. Kindly hold on to the ticket. I shall hold on to the space.", (IS, 10)),
        Line('I have a ticket.', "Number two. Left with me on the twenty-first of October, 2077, for one night. I have run her for ten minutes every evening since. She is ready. She has been ready for some time.", (IS, 15), 20),
        Line('What is that whine?', "The blower. It is the last one there is, so it has nobody to be quiet for."),
        Line('How does one drive out of a drowned hotel?', "Up the ramp. That door has held for two hundred years, and behind it the hotel has its own road under the bay. It comes up on the mainland. The architect did not trust causeways. We used to smile about him."),
        Line('The name on the fender. King Tide?', "That is what she is called. Everybody upstairs believes it is the weather."),
        Line('Here. For your trouble. [50 caps]', "Fifty. Nobody has ever... Excuse me. I have something in one of my eyes. It will be the damp.", (IS, 20), 25, TIP))), quest=PARKING),
    # The boat people of the drowned city. They know the water and their neighbours, and nothing of why anybody was called here.
    Speaker('Oakes', BOAT_PEOPLE, 1, 'A Black American woman of about seventy, captain of a paddle steamer that no longer moves. Broad, warm, slow, amused by everybody. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "Wipe your feet. I know. Do it anyway."),
        Line('Does this ship still sail?', "She hasn't moved in forty years. The city moved. We used to be tied up outside it."),
        Line('What do you trade in?', "Anything that floats up. Chairs, mostly. Nobody down there is sitting on them."),
        Line('How do I find my way through the houses?', "The boulevard runs under the palms. Stay between them and you'll only hit cars. The side canals go through, all but the ones that don't."),
        Line('Can I get out past the expressway?', "Half of it stands, and the other half lies in front. Some have gone to look for a gap. They come back and trade me the boat.")))),
    Speaker('Reck', BOAT_PEOPLE + 1, 0, 'A white American man of about forty, a deckhand and guard. Flat, patient, sunburnt, never in a hurry to finish a sentence. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "Keep your hands where the gators can see them."),
        Line('What are you guarding?', "The chairs."), Line('Has anybody ever stolen one?', "Once. He's still out there. So is the chair.")))),
    Speaker('Varga', BOAT_PEOPLE + 2, 1, 'A Latin American woman of about thirty who lives alone in a lighthouse. Bright, quick, out of practice at talking, sometimes too loud. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "You took the stairs! Everybody takes the stairs once."),
        Line('Who is the light for?', "Whoever sees it. Nobody has come from that side in my time. But I'd feel stupid if it was tonight and I had gone to bed."),
        Line('What can you see from up here?', "Thirty five piles, twelve of them lit. Past those the swell picks up, and small boats get smaller. On a clear night there are windows burning on the long island. I wave. You never know."),
        Line('Who lights the lamps on the piles?', "I do. The pelicans put them out.")))),
    Speaker('Oriel', BOAT_PEOPLE + 3, 0, 'An Asian American man of about seventy, a fisherman. Quiet, dry, contented, speaks as if he might wake the fish. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "Shh. You're standing over the kitchen."),
        Line('What do you catch here?', "Whatever lives on the third floor. The second floor catches us."), Line('Is this your house?', "It is now. We had the ground floor. We moved up.")))),
    Speaker('Cass', BOAT_PEOPLE + 4, 1, 'An Asian American woman of about thirty, a fisherman\'s daughter. Brisk, teasing, practical. Close microphone, no music.', tuple(line._replace(recorded=False) for line in (
        Line('', "If you've come about the noise, that's the stove."),
        Line('Why do the flamingos stand on that roof?', "It's the last shallow place in town. They've been queueing for it since before I was born."),
        Line('Are there many of you out here?', "You see the lights, over behind the road? Somebody's cooking under every one. We don't visit. It's four hours with a paddle, and then you have to be nice.")))))


def spoken():
    """Every line: its number, who says it, the name of its topic, and the line."""
    for k, speaker in enumerate(SPEAKERS):
        for n, line in enumerate(speaker.lines): yield k * ROOM + n, speaker, f'KT{speaker.name}{n}' if line.asked or speaker.theirs else 'GREETING', line


def info(number): return LINES[number // ROOM] + number % ROOM
def heading(number): return TOPICS[number // ROOM] + number % ROOM


def file(number, speaker, topic):
    """Where the game looks for the recording of a line, without its ending."""
    return f"sound/voice/kingtide.esp/{speaker.theirs[1] if speaker.theirs else 'kt' + speaker.name}/{KEY}_{topic}_{info(number) & 0xffffff:08x}_1".lower()


def voice(speaker): return speaker.theirs[0] if speaker.theirs else VOICES[SPEAKERS.index(speaker)]
def only(kind, value, question, about, whom=WHO_SPEAKS): return field('CTDA', P('<IfIIIII', kind, value, question, about, 0, whom, 0))


def records():
    """The voices, the quest that holds the talk, the talk, and the list of the squad's lines: by kind."""
    greetings = topics = b''
    banter = []
    for number, speaker, topic, line in spoken():
        said = field('DATA', bytes(4)) + field('QSTI', QUEST) + field('TRDT', P('<IIIB3xIB3x', 0, 50, 0, 1, 0, 1)) + field('NAM1', line.answer) + field('NAM2', '') + field('NAM3', '')
        said += only(IS, 1., GET_IS_ID, speaker.form) + (only(line.when[0], float(line.when[1]), GET_STAGE, speaker.quest) if line.when else b'')
        if line.costs: said += only(AT_LEAST, float(line.costs), GET_ITEM_COUNT, CAPS, WHO_LISTENS)
        # The stage begins with the answer and not after it, so that nobody misses it by walking away.
        said += (script(('SetStage', speaker.quest, line.goes_to)) if line.goes_to else NOTHING) + field('NEXT', b'') + NOTHING + field('ANAM', speaker.form)
        answer, form = record('INFO', info(number), said, HAS_SCRIPT if line.goes_to else 0), heading(number)
        if topic == 'GREETING': greetings += answer; continue
        if speaker.theirs: banter.append((number % ROOM, number, form))
        topics += record('DIAL', form, field('EDID', topic) + field('QSTI', QUEST) + field('FULL', line.asked or topic) + field('PNAM', P('<f', 60. + 40 * bool(line.when) - number % ROOM)) + field('DATA', b'\0\0' if speaker.theirs else b'\0\2')) + group(form, 7, answer)
    hello = b''.join(field(tag, data) + (field('QSTI', QUEST) if tag == 'EDID' else b'') for tag, data in borrowed('DIAL', GREETING) if tag not in ('INFC', 'INFX'))
    return {'VTYP': b''.join(record('VTYP', voice(s), field('EDID', f'KT{s.name}') + field('DNAM', bytes([1 | 2 * s.woman]))) for s in SPEAKERS if not s.theirs),
            'DIAL': record('DIAL', GREETING, hello) + group(GREETING, 7, greetings) + topics,
            'QUST': record('QUST', QUEST, field('EDID', KEY) + field('FULL', 'King Tide') + field('DATA', P('<BB2xf', 0x11, 50, 0))),
            'FLST': record('FLST', BANTER, field('EDID', 'KTBanter') + b''.join(field('LNAM', form) for *_, form in sorted(banter)))}
