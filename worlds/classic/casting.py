"""Who reads whose words: a sentence that tells the voice studio what somebody of the old games sounds like.

Everybody who is described by hand gets a voice made for them alone. The nameless share a few voices for each kind of
people, and the same one always speaks with the same voice.
"""
import hashlib

from . import core
from .cast import everybody

ROOM = 'Close microphone, no music.'
AGES = {'in the teens': 'A teenage {}.', 'young': 'A {} in the early twenties.', 'grown': 'A {} of about forty.', 'old': 'A {} of about seventy.',
        'ageless': 'A {} whose age nobody could guess.', 'ageless, ragged': 'A {} with a ruined throat, hoarse and rasping, as if burnt long ago.'}
CROWDS = {
    ('child', False): ('A boy of nine from the countryside of the American West. High, clear, cheeky.', 'A boy of twelve. Slightly hoarse, quick, tries to sound older than he is.'),
    ('child', True): ('A girl of eight from the countryside of the American West. Clear, bright, curious.', 'A girl of eleven. Dry, clever, a little bossy.'),
    ('ghoul', False): ('An old man with a ruined throat. Hoarse, rasping, dry, patient, amused by bad luck.', 'A man with burnt vocal cords. A deep wet rasp, slow, suspicious.',
                       'A man with a cracked, whispering rasp. Quick, nervous, friendly.'),
    ('ghoul', True): ('An old woman with a ruined throat. Hoarse, dry, motherly and tired.', 'A woman with burnt vocal cords. A low cracked rasp, sharp and wary.'),
    ('beast', False): ('A giant of a man. Enormously deep, slow, booming voice from a huge chest, simple words, dangerous.', 'A very large man. Deep growling voice, thick tongue, slow, thoughtful.'),
    ('beast', True): ('A very large woman. Extremely low, slow, growling voice, dangerous and calm.',)}


def of_one(person):
    """The voice of somebody described by hand."""
    said = person.voice
    kind = ('girl' if person.female else 'boy') if person.age == 'child' else 'woman' if person.female else 'man'
    who = f'A {kind}.' if person.age == 'child' else f'A {kind} of {person.years}.' if person.years and said['Age'] in ('young', 'grown', 'old') else AGES[said['Age']].format(kind)
    accent = said['Accent'].removeprefix('a ')
    return f"{who} {said['Depth'].capitalize()} voice, {accent} accent, {said['Pace']} pace. {said['Manner'].capitalize()}. {ROOM}"


def of_crowd(kind, female, script):
    """One of the voices that the nameless of a kind share."""
    voices = CROWDS.get((kind, female)) or [f"{v['direction']} {ROOM}" for v in core.voices().values() if v['sex'] == 'mf'[female] and v['register'] not in ('system', 'weathered')]
    return voices[int(hashlib.sha1(script.encode()).hexdigest(), 16) % len(voices)]


def speaker(campaign, script, female, kind):
    """What the one who speaks a script's lines sounds like."""
    found = [p for p in everybody().get((campaign, script), ()) if p.voice and p.female == bool(female)]
    return of_one(found[0]) if found else of_crowd(kind, bool(female), script)
