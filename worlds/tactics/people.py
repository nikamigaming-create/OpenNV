"""Everybody who stands in a mission, on the side the original gave them.

Where they stand, which way they look, what they are called and whom they hate is the map's own. Faces, clothes and
arms come from people New Vegas already has, picked by what the original picture of somebody shows.
"""
import hashlib
import math
import re
from collections import Counter

from .likeness import cast
from ..classic.people import SANDBOX
from ..classic.target import OWN, sources
from ..crosscountry.records import P, rec, sub, text, u, ui

PLAYER = 0x1b2a4                          # the faction the player belongs to
ESSENTIAL = 0x2                           # falls, but does not die
NOTHING, ENEMY, ALLY, FRIEND = 0, 1, 2, 3
# What the picture is called, and who of New Vegas looks like that. The first line that fits counts.
LOOKS = (
    (r'Raider.*', r'VViperGangGun(AA|A|C|H)[MF][a-e]'),
    (r'Tribal.*', r'(NVDLC02)?Dead[Hh]orse(CM|CMF|AAM|AAMF)|(NVDLC02)DeadHorseType(Disciple|Stalker|Warrior)(Fem)?0[12]'),
    (r'Citizen.*', r'WestsideCitizen(AA|C|H)[MF]'),
    (r'Leather.*', r'HVBrotherhoodInitiate(AA|A|C|H)[MF]'),
    (r'(Metal|Power|Environmental).*', r'HVBrotherhoodOfSteelPaladin(AA|A|C|H)[MF]2?'),
    (r'.*Dog.*', r'CrDog'),
    (r'.*Brahmin.*', r'CrBrahmin'),
)
STAY = OWN | 0x945       # the day of whoever has something to say
FORMS = {b'INAM', b'VTCK', b'TPLT', b'RNAM', b'CNAM', b'PNAM', b'HNAM', b'ENAM', b'ZNAM', b'SPLO', b'EITM', b'LNAM', b'CSCR', b'CNTO', b'PKID', b'SNAM'}
OURS = {b'EDID', b'FULL', b'SCRI', b'SNAM', b'PKID', b'DEST', b'DMDL'}      # what a copy does not take over
OWN_WORD = 0x4 | 0x10 | 0x20 | 0x80 | 0x200                                 # sides, temper, day, name and script are no longer the pattern's


def lookalikes():
    """Everybody of New Vegas who fits a picture, as records that speak of forms in our own load order."""
    found = {look: {'male': [], 'female': []} for look, _ in LOOKS}
    for source in sources():
        for tag in (b'NPC_', b'CREA'):
            for _, row in source.named(tag):
                fields = dict(row)
                name = text(fields.get(b'EDID', b''))
                look = next((look for look, wanted in LOOKS if re.fullmatch(wanted, name)), None)
                if not look: continue
                row = [(key, u(source.form(value[:4])) + value[4:] if key in FORMS and len(value) >= 4 and not (key == b'LNAM' and tag == b'NPC_') and not (key == b'CNAM' and tag == b'CREA') else value) for key, value in row]
                woman = tag == b'NPC_' and fields[b'ACBS'][0] & 1
                found[look]['female' if woman else 'male'].append((tag.decode(), row))
    return found


def stay():
    """A day within four metres of the own place: sits, leans and looks about, and neither strolls off nor goes to watch a fight."""
    sandbox, calm, no_sleep_or_stroll, own_place, near = 12, 0x1000, 0x22, 3, 256
    nothing = b''.join(sub(moment, b'') + sub('INAM', u(0)) + sub('SCHR', bytes(18) + P('<H', 1)) + sub('TNAM', u(0)) for moment in ('POBA', 'POEA', 'POCA'))
    return rec('PACK', STAY, sub('EDID', 'FCTacticsStay') + sub('PKDT', P('<IBBHI', calm, sandbox, 0, 0, no_sleep_or_stroll)) +
               sub('PLDT', P('<iIi', own_place, 0, near)) + sub('PSDT', P('<bbBBi', -1, -1, 0, 255, 0)) + nothing)


class People:
    """The sides, the records and the places of everybody in one mission."""

    def __init__(self, mission, key, first, names=(), needed=(), asleep=False):
        """``names``: what somebody is called here, by number. ``needed``: numbers of those whom the story cannot lose by accident. ``asleep``: nobody
        is the player's enemy before a script says so."""
        self.asleep = asleep
        self.mission, self.key, self.first = mission, key, first
        self.names, self.needed = dict(names), set(needed)
        self.bases, self.voices = {}, {}
        self.sides = {team['Number']: first + team['Number'] for team in mission.story['Teams'] if team['Enabled']}
        self.side_of = {}                 # whom somebody belongs to
        self.sides[1] = PLAYER            # the soldiers of the player's own squad
        self.next = first + 0x20
        self.records = {'NPC_': bytearray(), 'CREA': bytearray()}
        self.places, self.count, self.missing = [], Counter(), Counter()
        self.homes = {}                   # the number of the house in which somebody is, by the name of their reference
        self.speakers = {name for speech in mission.story['Speeches'] for name in speech['Speakers']}

    @property
    def feuds(self):
        """The sides that fight each other without the player. A script lets them begin when the player is there to see it."""
        return [(self.sides[team['Number']], self.sides[other]) for team in self.mission.story['Teams'] for other, feeling in enumerate(team['Feelings'])
                if feeling < 0 and 1 not in (team['Number'], other) and team['Number'] in self.sides and other in self.sides]

    @property
    def hostile(self):
        """The sides that hate the player."""
        return [self.sides[team['Number']] for team in self.mission.story['Teams'] if team['Number'] in self.sides and team['Number'] != 1 and team['Feelings'][1] < 0]

    def factions(self):
        """The feelings of the original's teams for each other, from -10 to 10, in New Vegas's four words."""
        out = b''
        for team in self.mission.story['Teams']:
            number = team['Number']
            if number not in self.sides or number == 1: continue
            said = sub('EDID', f'{self.key}Side{number}') + sub('FULL', team['Name'])
            for other, feeling in enumerate(team['Feelings']):
                if other not in self.sides: continue
                word = ENEMY if feeling < 0 else ALLY if feeling >= 10 else FRIEND if feeling else NOTHING
                if other == 1 and self.asleep and word == ENEMY: continue          # a script makes them enemies when the camp wakes
                if word and (self.sides[number], self.sides[other]) not in self.feuds: said += sub('XNAM', P('<IiI', self.sides[other], 0, word))
            out += rec('FACT', self.sides[number], said + sub('DATA', bytes(4)) + sub('CNAM', P('<f', 1.)))
        return out

    def called(self, person):
        said = person['Is']
        if (own := self.names.get(int(said['Id'].rsplit('/', 1)[-1]))): return own
        tag = said.get('Tag') or ''
        return tag if tag in self.speakers and tag.isalpha() and tag not in said['Shown'] else said['Shown']

    def settle(self, ground, homes):
        """Makes everybody and answers nothing: ``places`` holds form, spot, yaw, kind of reference and editor name. ``homes``: the houses."""
        patterns = lookalikes()
        used = set()
        teams = {player['Number']: player['Team'] for player in self.mission.story['Players']}
        angry = {team['Number'] for team in self.mission.story['Teams'] if min(team['Feelings']) < 0}
        for person in self.mission.story['People']:
            said = person['Is']
            picture = said['Sprite'].split('/')[-1].rsplit('.', 1)[0]
            look = next((look for look, _ in LOOKS if re.fullmatch(look, picture)), None)
            both = patterns.get(look) or {}
            pool = both.get(person['Gender']) or both.get('male')
            if not pool or 'Position' not in said:
                self.missing[picture if not pool else 'without a place'] += 1
                continue
            serial = said['Id'].rsplit('/', 1)[-1]
            tag, row = pool[int(hashlib.sha1(f'{self.key} {serial}'.encode()).hexdigest()[:8], 16) % len(pool)]
            if tag == 'NPC_':
                row = list(cast().apply(person, row, used))
            team = teams[said['Player']]
            quiet = 'noncom' in said['Entity'] or team not in angry
            name = f'{self.key}Person{serial}'
            self.records[tag] += rec(tag, self.next, self._copy(tag, row, name, self.called(person), self.sides.get(team), quiet, int(serial) in self.needed))
            self.bases[serial] = self.next
            self.side_of[int(serial)] = self.sides.get(team)
            if tag == 'NPC_': self.voices[serial] = ui(dict(row)[b'VTCK'])
            spot = self.mission.spot(said['Position'])
            home = homes.at(spot)
            if home is None: spot[2] += ground.drop(spot)[0]
            else: self.homes[name + 'Ref'] = home
            spot[2] += 4
            self.places.append((self.next, tuple(spot), self._yaw(said['Turn']), 'ACHR' if tag == 'NPC_' else 'ACRE', name + 'Ref'))
            self.count[look.strip('.*()')] += 1
            self.next += 1

    @staticmethod
    def _yaw(turn):
        """The way somebody looks, clockwise from north. Unturned people of the original look to the north of the map."""
        return -math.degrees(2 * math.atan2(turn[1], turn[3])) % 360

    @staticmethod
    def _copy(tag, row, name, called, side, quiet, needed):
        out, done = sub('EDID', name), set()
        for key, value in row:
            if key in OURS: continue
            if key == b'ACBS':
                flags = ui(value[22:24]) & ~OWN_WORD
                value = u(ui(value[:4]) & ~0x8 | ESSENTIAL * needed) + value[4:22] + P('<H', flags)
            if key == b'AIDT':
                # Whoever is only cautious runs from the first shot, and nobody can talk to them. Who has something to say stays, and stays out of it.
                stays = quiet and needed
                value = bytes([0 if quiet else 1, 4 if stays else 1 if quiet else 3]) + value[2:14] + bytes([0 if stays else value[14]]) + value[15:]
            if key in (b'CNAM', b'DATA') and 'day' not in done:
                # Most people walk over to watch a fight. Whoever has something to say stays where the player is sent.
                out += sub('PKID', STAY if quiet and needed else SANDBOX)
                done.add('day')
            out += sub(key.decode(), value)
            if key == b'OBND': out += sub('FULL', called)
            if key == b'ACBS' and side: out += sub('SNAM', P('<IB3x', side, 0))
        return out
