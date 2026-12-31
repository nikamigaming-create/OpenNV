"""What the people of High Water say. Every line has its own recording, made by voices.py.

The sisters and the clerk answer when somebody speaks to them. The squad speaks up by itself: data/nvse/.../Banter.txt asks for its lines.
"""
from collections import namedtuple

from company import CLERK, OLD_WOMAN, SISTERS, SOLDIERLY_MAN, SQUAD, YOUNG_WOMAN
from kit.records import OWN, P, field, group, record
from kit.scripts import NOTHING, script
from kit.theirs import borrowed

KEY = 'HighWaterT'                         # the game cuts the names of sound files after ten letters of the quest, so it has no more
VOICES, QUEST, ROW, BANTER = OWN | 0x2620, OWN | 0x2626, OWN | 0x2627, OWN | 0x2629     # voice types, the quest of the talk, the quest of the sisters, the squad's lines
LINES, TOPICS, ROOM = OWN | 0x2660, OWN | 0x26c0, 16             # everybody has room for so many lines
GREETING, GET_IS_ID, GET_STAGE = 0xc8, 72, 58
IS, BELOW = 0, 0x80
HAS_SCRIPT = 0x2000                                     # without it the game never looks for the script of an answer

Line = namedtuple('Line', 'asked answer when goes_to', defaults=(None, None))
"""``asked``: what the player says; nothing for the greeting. ``when``: (IS or BELOW, stage of the row) for lines that have their time.
``goes_to``: the stage that begins with it."""
# ``voice``: how the voice was designed, in words for the studio. ``theirs``: a voice of the game that goes on shouting in fights, as (number, name).
Speaker = namedtuple('Speaker', 'name form woman voice lines theirs', defaults=(None,))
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
        Line('Two sisters named Hobbs rang here once.', "They did. In the same minute, on two lines. Each of them took one room, for the other. I offered both of them a double. Both said the other one snores. Here is the page.", (IS, 10), 20))),
    # The squad, three lines each: in the boat, on the way to the landing, and when the night is over.
    Speaker('Brill', SQUAD, 1, 'A Black American woman of about sixty, an army sergeant. Deep, level, worn, used to being obeyed and never loud. Dry humour with a straight face. Close microphone, no music.', (
        Line('', "Eyes on the water. If it blinks, it's not a log."), Line('', "That sign had no power this morning. Somebody would like us to come closer."), Line('', "Count yourselves. Good. Same number as breakfast.")), (OLD_WOMAN, 'FemaleOld01')),
    Speaker('Pardo', SQUAD + 1, 0, 'A Hispanic American man of about forty five, an army mechanic. Gruff, quick, warm underneath, always defending his engine. Close microphone, no music.', (
        Line('', "Engine's fine. That noise is the engine being fine."), Line('', "Three of us in a boat, and one hard hat. You will all be sorry when the pelicans come."), Line('', "That pelican had my sandwich. I saw its face. It saw mine.")), (SOLDIERLY_MAN, 'MaleAdult01DefaultB')),
    Speaker('Sato', SQUAD + 2, 1, 'A young Japanese American woman, about twenty two, a private and a marksman. Clear, light, precise, hiding that she is afraid of deep water. Close microphone, no music.', (
        Line('', "How deep is it here? I'm only asking for the report."), Line('', "I can hit a bird at three hundred metres. I'd just rather do it from something that doesn't move."), Line('', "The roof is good. I like roofs. We could stay on the roof.")), (YOUNG_WOMAN, 'FemaleAdult01Default')))


def spoken():
    """Every line: its number, who says it, the name of its topic, and the line."""
    for k, speaker in enumerate(SPEAKERS):
        for n, line in enumerate(speaker.lines): yield k * ROOM + n, speaker, f'HW{speaker.name}{n}' if line.asked or speaker.theirs else 'GREETING', line


def file(number, speaker, topic):
    """Where the game looks for the recording of a line, without its ending."""
    return f"sound/voice/highwater.esp/{speaker.theirs[1] if speaker.theirs else 'hw' + speaker.name}/{KEY}_{topic}_{LINES + number & 0xffffff:08x}_1".lower()


def voice(speaker): return speaker.theirs[0] if speaker.theirs else VOICES + SPEAKERS.index(speaker)
def only(kind, value, question, about): return field('CTDA', P('<IfIIIII', kind, value, question, about, 0, 0, 0))


def records():
    """The voices, the quest that holds the talk, the talk, and the list of the squad's lines: by kind."""
    greetings = topics = b''
    banter = []
    for number, speaker, topic, line in spoken():
        said = field('DATA', bytes(4)) + field('QSTI', QUEST) + field('TRDT', P('<IIIB3xIB3x', 0, 50, 0, 1, 0, 1)) + field('NAM1', line.answer) + field('NAM2', '') + field('NAM3', '')
        said += only(IS, 1., GET_IS_ID, speaker.form) + (only(line.when[0], float(line.when[1]), GET_STAGE, ROW) if line.when else b'')
        # The stage begins with the answer and not after it, so that nobody misses it by walking away.
        said += (script(('SetStage', ROW, line.goes_to)) if line.goes_to else NOTHING) + field('NEXT', b'') + NOTHING + field('ANAM', speaker.form)
        info, form = record('INFO', LINES + number, said, HAS_SCRIPT if line.goes_to else 0), TOPICS + number
        if topic == 'GREETING': greetings += info; continue
        if speaker.theirs: banter.append((number % ROOM, number, form))
        topics += record('DIAL', form, field('EDID', topic) + field('QSTI', QUEST) + field('FULL', line.asked or topic) + field('PNAM', P('<f', 60. + 40 * bool(line.when) - number % ROOM)) + field('DATA', b'\0\0' if speaker.theirs else b'\0\2')) + group(form, 7, info)
    hello = b''.join(field(tag, data) + (field('QSTI', QUEST) if tag == 'EDID' else b'') for tag, data in borrowed('DIAL', GREETING) if tag not in ('INFC', 'INFX'))
    return {'VTYP': b''.join(record('VTYP', voice(s), field('EDID', f'HW{s.name}') + field('DNAM', bytes([1 | 2 * s.woman]))) for s in SPEAKERS if not s.theirs),
            'DIAL': record('DIAL', GREETING, hello) + group(GREETING, 7, greetings) + topics,
            'QUST': record('QUST', QUEST, field('EDID', KEY) + field('FULL', 'High Water') + field('DATA', P('<BB2xf', 0x11, 50, 0))),
            'FLST': record('FLST', BANTER, field('EDID', 'HWBanter') + b''.join(field('LNAM', form) for *_, form in sorted(banter)))}
