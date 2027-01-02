"""Makes a game out of a mission: its quest in the journal, what people say, and the script that watches the goals.

What happens comes from ``tales``. A flag of a tale is a global variable of the plugin, so that the words somebody says can
set it and the script can see it, and so that it is kept in the player's save.
"""
import hashlib
import subprocess
from collections import namedtuple

from ..classic import voices as lips
from ..classic.target import OWN, greeting
from ..crosscountry.dialogue import GREETING, assign, condition
from ..crosscountry.records import P, glob, group, rec, ref, sub
from . import squad
from .people import PLAYER, stay
from .tales import ARM, POWDER, TALES, Bring, Flag, Kill, Line, Reach

PLUGIN, FOLDER = 'FCTactics.esp', 'FCTactics'
HEADING = 0x34                            # the game's own marker that also says which way to look
TALK, KEY = OWN | 0x940, 'FCTacticsT'     # the game cuts the names of sound files after ten letters of the quest, so it has no more
ITEM, FOLLOWS, FAR = OWN | 0x941, OWN | 0x942, OWN | 0x943
TRUCK, PARTS, OUT, ASIDE = 0x13, 0x14, 0x17, 0x18                  # markers of a mission: the truck, three parts, the way out, and where the squad waits
AT_TRUCK, OFF_TRUCK = 500, 900            # units from the truck at which the squad steps aside, and comes back
QUEST, FLAGS, RUN, TOPICS, LINES = 0xc00, 0xc01, 0xc3f, 0xc40, 0xc80
LONGEST, LIMIT = 440, 24000               # what the game reads of a line and of a script
THINGS = {POWDER: 0x136a1d, ARM: ITEM}
FOLLOWING, GOING, HOLD, FREE = 1, 3, 6, 7                   # the squad's orders
NEAR = 4200                               # 60 metres: before the player is there, nobody else can end a leader
PACE, WAIT, HUSH = 15, 12, 28             # frames between two looks; looks before the briefing, and between two remarks
ANYWHERE, BEHIND = 99999, 16              # units that lie within one land or one room for sure; looks until somebody who follows is fetched through a door
READ = .36                                # seconds somebody needs for one word
HAS_SCRIPT = 0x2000                       # without this mark the game speaks an answer, but never runs what it does
EMPTY = sub('SCHR', bytes(18) + b'\1\0')

Sound = namedtuple('Sound', 'folder file words spoken')
"""``folder``: the voice, as the game calls it. ``spoken``: how the studio designs the voice."""


def number(form): return f'{form & 0xffffff:06x}'
def form(value): return f'GetFormFromMod "{PLUGIN if value >= OWN else "FalloutNV.esm"}" "{number(value)}"'
def call(name): return f'CompileScript "{FOLDER}/{name}.txt"'
def near(who, other, far):
    """The row that puts 1 into iNear if two are this close. Whoever is in another room or outdoors is not, however few units lie between."""
    return f'let iNear := Call rNear {who} {other} {far}'


class Play:
    """One mission's game. ``people`` answers bases and voices, ``refs`` the form of everybody who stands there. ``rooms``: the cells of its houses."""

    def __init__(self, name, title, key, base, people, refs, rooms, voices):
        self.rooms = rooms
        self.tale, self.title, self.key, self.base, self.number = TALES[name], title, key, base, int(key[-2:])
        self.bases = {int(who): made for who, made in people.bases.items()}
        self.refs = {who: refs[f'{key}Person{who}Ref'] for who in self.bases if f'{key}Person{who}Ref' in refs}
        self.voice = {int(who): voices[made] for who, made in people.voices.items()}
        self.sounds, self.greetings, self.topics, self.serial, self.says = [], b'', b'', 0, []
        flags = [flag for speaker in self.tale.speakers for line in speaker.lines for flag, _ in (*line.when, *([line.sets] if line.sets else ()))]
        flags += [goal.marks for goal in self.tale.goals if goal.marks] + [f'Gave{n}' for n in range(len(self.tale.gifts))] + [f'Shout{n}' for n in range(len(self.tale.shouts))]
        self.feuds, self.hostile = people.feuds, people.hostile
        talking = {people.side_of.get(speaker.person) for speaker in self.tale.speakers} & {side for feud in self.feuds for side in feud}
        self.folk = [ref for who, ref in self.refs.items() if people.side_of.get(who) in talking]      # whoever can be spoken to in a feud, and all their people
        self.flags = ['State', 'Beat', 'Feud', 'Calm', *dict.fromkeys(flags)]

    def flag(self, name): return f'{self.key}{name}'
    def flag_form(self, name): return self.base + FLAGS + self.flags.index(name)

    # --- what people say
    def _say(self, person, folder, spoken, line, topic):
        """One line: its record, and what has to be recorded for it. What it sets counts from its first word, so nobody has to hear it out."""
        said = self.base + LINES + self.serial
        rules = condition(72, person) + b''.join(condition(74, self.flag_form(flag), float(value)) for flag, value in line.when)
        result = assign(self.flag(line.sets[0]), self.flag_form(line.sets[0]), line.sets[1]) if line.sets else EMPTY
        info = rec('INFO', said, sub('DATA', bytes(4)) + sub('QSTI', TALK) + sub('TRDT', P('<IIIB3xIB3x', 0, 50, 0, 1, 0, 1)) + sub('NAM1', line.answer) + sub('NAM2', '') + sub('NAM3', '')
                   + rules + result + sub('NEXT', b'') + EMPTY + sub('ANAM', person), HAS_SCRIPT if line.sets else 0)
        self.sounds.append(Sound(folder, f'{KEY}_{topic}_{said & 0xffffff:08x}_1'.lower(), line.answer, spoken))
        if topic == 'GREETING': self.greetings += info
        else:
            made = self.base + TOPICS + self.serial
            listed = b'\0\2' if line.asked else b'\0\0'                     # whether the player can choose it
            self.topics += rec('DIAL', made, sub('EDID', topic) + sub('QSTI', TALK) + sub('FULL', line.asked or topic) + sub('PNAM', P('<f', 90. - self.serial)) + sub('DATA', listed)) + group(made, 7, info)
        self.serial += 1
        if self.serial > LINES - TOPICS: raise ValueError('More lines than there are numbers for')
        return self.base + TOPICS + self.serial - 1

    def talk(self):
        """Everything that is said, and ``says``: which topic whoever speaks by themselves has."""
        for n, speaker in enumerate(self.tale.speakers):
            for line in speaker.lines: self._say(self.bases[speaker.person], self.voice[speaker.person], speaker.voice, line, f'T{self.number}S{n}L{self.serial}' if line.asked else 'GREETING')
        self.shouted = [self._say(self.bases[shout.person], self.voice[shout.person], shout.voice, Line('', shout.answer), f'T{self.number}X{self.serial}') for shout in self.tale.shouts]
        for bark in (*self.tale.arrive, *self.tale.done):
            who = squad.SQUAD[bark.recruit]
            self.says.append((squad.PLACED + bark.recruit, self._say(squad.PEOPLE + bark.recruit, who.folder, who.spoken, Line('', bark.answer), f'T{self.number}B{self.serial}')))

    # --- records
    def aim(self, goal):
        """What the journal's arrow points at."""
        how = goal.how
        if isinstance(how, Kill): return [self.refs[who] for who in how.people]
        if isinstance(how, Bring): return [self.base + OUT]
        if isinstance(how, Flag): return [self.refs[speaker.person] for speaker in self.tale.speakers if any(line.sets and line.sets[0] == how.name for line in speaker.lines)]
        return [self.base + OUT] if how.zone.west < self.tale.out[0] < how.zone.east and how.zone.south < self.tale.out[1] < how.zone.north else []

    def records(self):
        self.talk()
        quest = sub('EDID', f'{self.key}Quest') + sub('FULL', self.title) + sub('DATA', P('<BB2xf', 1, 60, 0))
        for stage in (10, 100): quest += sub('INDX', P('<H', stage))
        for goal in self.tale.goals: quest += sub('QOBJ', goal.number) + sub('NNAM', goal.words) + b''.join(sub('QSTA', P('<IB3x', target, 0)) for target in self.aim(goal))
        travel = squad.orders.package(self.base + RUN, f'{self.key}Away', squad.orders.TRAVEL, 300, squad.orders.RUN | squad.orders.SWIM)
        travel = travel.replace(P('<iIi', 0, squad.orders.PLAYER, 300), P('<iIi', 0, self.base + OUT, 300), 1)
        return {'GLOB': b''.join(glob(self.flag(name), self.flag_form(name)) for name in self.flags), 'QUST': rec('QUST', self.base + QUEST, quest), 'PACK': travel, 'DIAL': self.topics}

    def marks(self, clear):
        """The places a script or another mod can go by. ``clear`` answers the nearest open ground to a spot."""
        put = lambda number, spot, yaw=0, name='': ref(self.base + number, HEADING, clear(spot), yaw, name=self.key + name, persist=True)
        out = put(OUT, self.tale.out, 0, 'Out')
        if self.tale.truck: out += put(TRUCK, self.tale.truck[:2], self.tale.truck[2], 'Truck') + put(ASIDE, self.tale.aside, 0, 'Aside')
        return out + b''.join(put(PARTS + n, spot, 0, f'Part{n + 1}') for n, spot in enumerate(self.tale.parts))

    # --- the script
    def _reached(self, goal):
        """The rows that say whether a goal is reached, with the answer in iIs."""
        how = goal.how
        if isinstance(how, Reach): return [f'if fX > {how.zone.west} && fX < {how.zone.east} && fY > {how.zone.south} && fY < {how.zone.north}', '    let iIs := 1', 'endif']
        if isinstance(how, Flag): return [f'if {self.flag(how.name)} > 0', '    let iIs := 1', 'endif']
        if isinstance(how, Bring): return [f'let rOne := {form(self.refs[how.person])}', near('rOne', 'rOut', 900), 'if iNear', '    ' + near('player', 'rOut', 1800), '    let iIs := iNear', 'endif']
        rows = ['let iIs := 1']
        for who in how.people: rows += [f'let rOne := {form(self.refs[who])}', 'if (rOne.GetDead) == 0', '    let iIs := 0', f'    {near("rOne", "player", NEAR)}', '    if iNear', f'        let rBase := {form(self.bases[who])}', '        SetEssential rBase 0', '    endif', 'endif']
        return rows

    def _goals(self):
        rows = []
        for goal in self.tale.goals:
            ready = ' && '.join(f'iGoal{n}' for n in goal.after)
            won = [f'SetObjectiveCompleted rQuest {goal.number} 1', f'player.RewardXP {goal.xp}', f'let iGoal{goal.number} := 1'] + ([f'set {self.flag(goal.marks)} to 1'] if goal.marks else [])
            body = [f'if (GetObjectiveDisplayed rQuest {goal.number}) == 0', f'    SetObjectiveDisplayed rQuest {goal.number} 1', 'endif', 'let iIs := 0', *self._reached(goal), 'if iIs', *('    ' + row for row in won), 'endif']
            rows += [f'let iGoal{goal.number} := GetObjectiveCompleted rQuest {goal.number}', f'if iGoal{goal.number} == 0' + (f' && {ready}' if ready else ''), *('    ' + row for row in body), 'endif']
        return rows

    def _calm(self):
        """In a camp that sleeps nobody is an enemy and the squad holds its fire, until shots fall or the goal is reached that wakes them."""
        if not self.tale.quiet: return []
        flag, order = self.flag('Calm'), lambda number: ['    let rCall := CompileScript "FCSquad/Order.txt"', f'    Call rCall player {number} player']
        wake = [row for side in self.hostile for row in (f'    let rOne := {form(side)}', f'    let rBase := {form(PLAYER)}', '    SetEnemy rOne rBase 0 0')]
        return [f'if {flag} == 0', f'    set {flag} to 1', *order(HOLD), f'elseif {flag} == 1 && (player.IsInCombat || iGoal{self.tale.quiet})', f'    set {flag} to 2', *wake, *order(FREE), 'endif']

    def _feuds(self):
        """Sides that hate each other wait until the player has reached the first goal: nobody is beaten down unseen. When the leaders
        have fallen it is over at once for whoever has something to say and for all their people, so that they can be spoken to."""
        if not self.feuds: return []
        flag, leaders = self.flag('Feud'), [goal.number for goal in self.tale.goals if isinstance(goal.how, Kill) and not goal.extra]
        sides = lambda word: [row for ours, theirs in self.feuds for row in (f'    let rOne := {form(ours)}', f'    let rBase := {form(theirs)}', f'    SetEnemy rOne rBase {word} {word}')]
        calm = [row for ref in self.folk for row in (f'    let rOne := {form(ref)}', '    rOne.StopCombat')]
        over = [f'elseif {flag} == 1 && ' + ' && '.join(f'iGoal{n}' for n in leaders), f'    set {flag} to 2', *sides(1), *calm] if leaders else []
        return [f'if {flag} == 0 && iGoal{self.tale.goals[0].number}', f'    set {flag} to 1', *sides(0), *over, 'endif']

    def _people(self):
        """Who follows, who runs off, who shouts, and what somebody hands over."""
        rows = []
        for who, flag in self.tale.follows.items():
            flag, safe = self.flag(flag), next(self.flag(goal.marks) for goal in self.tale.goals if isinstance(goal.how, Bring) and goal.how.person == who)
            rows += [f'let rOne := {form(self.refs[who])}', f'let rPack := {form(FOLLOWS)}', f'if {flag} == 1 || ({flag} == 2 && (rOne.AuxVarGetFlt "*FCTWith") == 0)', f'    set {flag} to 2', '    rOne.AuxVarSetFlt "*FCTWith" 1', '    rOne.AddScriptPackage rPack',
                     f'elseif {flag} == 3 || ({flag} == 2 && {safe})', f'    set {flag} to 0', '    rOne.AuxVarSetFlt "*FCTWith" 0', '    rOne.RemoveScriptPackage rPack', 'endif', *self._fetch(flag)]
        for who, flag in self.tale.runs.items():
            rows += [f'if {self.flag(flag)} == 1', f'    set {self.flag(flag)} to 2', f'    let rOne := {form(self.refs[who])}', f'    let rPack := {form(self.base + RUN)}', '    rOne.AddScriptPackage rPack', 'endif']
        for n, shout in enumerate(self.tale.shouts):
            awake = f'{self.flag("Calm")} == 2 && ' if self.tale.quiet else ''
            rows += [f'let rOne := {form(self.refs[shout.person])}', near('rOne', 'player', shout.near), f'if {awake}{self.flag(f"Shout{n}")} == 0 && iNear && (rOne.GetDead) == 0', f'    set {self.flag(f"Shout{n}")} to 1', f'    let rTopic := {form(self.shouted[n])}', '    rOne.Say rTopic', 'endif']
        for n, gift in enumerate(self.tale.gifts):
            rows += [f'if {self.flag(gift.flag)} > 0 && {self.flag(f"Gave{n}")} == 0', f'    set {self.flag(f"Gave{n}")} to 1']
            for thing, many in gift.things:
                thing = THINGS.get(thing, thing)
                rows += [f'    let rBase := {form(thing)}' if thing >= OWN else f'    let rBase := GetFormFromMod "FalloutNV.esm" "{number(thing)}"', f'    player.AddItem rBase {many}']
            rows += ['endif']
        return rows

    @staticmethod
    def _fetch(flag):
        """Somebody who follows comes through a door behind the player. Who has not done it after some seconds is set down there."""
        return [near('rOne', 'player', ANYWHERE), 'let fHush := 0', f'if {flag} == 2 && iNear == 0 && (rOne.GetDead) == 0', '    let fHush := (rOne.AuxVarGetFlt "*FCTBehind") + 1', f'    if fHush > {BEHIND}', '        let fHush := 0',
                '        rOne.MoveTo player 0 -90 10', '    endif', 'endif', 'rOne.AuxVarSetFlt "*FCTBehind" fHush']

    def here(self):
        """A script that says whether somebody is in this mission, in the open or in one of its houses."""
        rows = ['SetFunctionValue 0', 'let rHere := rWho.GetParentWorldspace', f'let rHome := {form(self.base + 0x20)}', 'if eval rHere == rHome', '    SetFunctionValue 1', 'endif']
        if self.rooms: rows += ['if eval IsFormValid rHere', '    return', 'endif', 'let rHere := rWho.GetParentCell']
        for room in self.rooms: rows += [f'let rHome := {form(room)}', 'if eval rHere == rHome', '    SetFunctionValue 1', '    return', 'endif']
        return self._function('rWho', rows, 'ref rWho\nref rHere\nref rHome\n')

    def _remarks(self):
        """The squad says something now and then: first three things on arrival, then three when all is done."""
        beat = self.flag('Beat')
        rows = [f'if {beat} < {len(self.says)} && ({beat} < {len(self.tale.arrive)} || iAll)', '    let fHush := (player.AuxVarGetFlt "*FCTHush") + 1', f'    if fHush > {HUSH}', '        let fHush := 0']
        for n, (who, topic) in enumerate(self.says):
            rows += [f'        {"if" if n == 0 else "elseif"} {beat} == {n}', f'            let rOne := {form(who)}', f'            let rTopic := {form(topic)}']
        rows += ['        endif', '        if (rOne.IsInCombat) == 0 && (rOne.GetDead) == 0', '            rOne.Say rTopic', f'            set {beat} to {beat} + 1', '        endif', '    endif', '    player.AuxVarSetFlt "*FCTHush" fHush', 'endif']
        return rows

    def scripts(self):
        """The scripts of this mission by name. The state is 0 before the briefing, 1 while somebody else tells something first, and 2 after it."""
        state, out = self.flag('State'), {f'{self.key}Here': self.here()}
        needed = ' && '.join(f'iGoal{goal.number}' for goal in self.tale.goals if not goal.extra)
        rows = [f'let rQuest := {form(self.base + QUEST)}', f'let rOut := {form(self.base + OUT)}', 'let rNear := CompileScript "FCSquad/Near.txt"', f'if {state} == 1', '    return', f'elseif {state} == 0', '    let fHush := (player.AuxVarGetFlt "*FCTWait") + 1', f'    if fHush == {WAIT}',
                f'        MessageBoxExAlt ({call(f"{self.key}Told1")}) "{self.title.upper()}%r%r{self.tale.briefing[0]}|Go on"', f'    elseif fHush > {5 * WAIT}', '        let fHush := 0', '    endif', '    player.AuxVarSetFlt "*FCTWait" fHush', '    return', 'endif',
                'let fX := player.GetPos X', 'let fY := player.GetPos Y', *self._goals(), *self._calm(), *self._feuds(), *self._people(), *([f'let rCall := {call("Aside")}', 'Call rCall'] if self.tale.truck else []), f'if {needed}', '    let iAll := 1', 'endif', *self._remarks(),
                near('player', 'rOut', 700), 'if iAll && iNear && (player.AuxVarGetFlt "*FCTAsked") == 0 && (player.IsInCombat) == 0', '    player.AuxVarSetFlt "*FCTAsked" 1',
                f'    MessageBoxExAlt ({call(f"{self.key}Out")}) "{self.tale.end}|{"|".join(way.button for way in self.tale.ways)}"', 'endif', near('player', 'rOut', 1400), 'if iNear == 0', '    player.AuxVarSetFlt "*FCTAsked" 0', 'endif']
        names = ''.join(f'int iGoal{goal.number}\n' for goal in self.tale.goals)
        out[self.key] = self._function('', rows, 'ref rQuest\nref rOut\nref rOne\nref rBase\nref rPack\nref rTopic\nref rCall\nref rNear\nfloat fX\nfloat fY\nfloat fHush\nint iIs\nint iNear\nint iAll\n' + names)
        last = len(self.tale.briefing)
        for page in range(1, last + 1):
            rows = [f'MessageBoxExAlt ({call(f"{self.key}Told{page + 1}")}) "{self.tale.briefing[page]}|{"Go on" if page + 1 < last else "Understood"}"'] if page < last else \
                [f'set {state} to 2', f'let rQuest := {form(self.base + QUEST)}', 'StartQuest rQuest', 'ForceActiveQuest rQuest', f'let rCall := {call("Join")}', f'Call rCall {self.number}']
            out[f'{self.key}Told{page}'] = self._function('iButton', rows, 'int iButton\nref rQuest\nref rCall\n')
        rows = []
        for n, way in enumerate(self.tale.ways):
            if way.to: rows += [f'if iButton == {n}', f'    CompleteQuest rQuest', f'    let rPlace := {form(OWN | int(way.to[-2:]) * 0x40000 | 0x10)}', '    player.MoveTo rPlace', 'endif']
        out[f'{self.key}Out'] = self._function('iButton', [f'let rQuest := {form(self.base + QUEST)}', *rows], 'int iButton\nref rQuest\nref rPlace\n')
        return out

    @staticmethod
    def _function(takes, rows, names): return names + f'begin function {{ {takes} }}\n' + '\n'.join('    ' + row for row in rows) + '\nend'


def shared(plays):
    """What all missions use together, by kind: the talk, the squad, the arm, and how somebody follows."""
    hello = b''.join(sub(key.decode(), value) + (sub('QSTI', TALK) if key == b'EDID' else b'') for key, value in greeting() if key not in (b'INFC', b'INFX'))
    package = squad.orders.package(FOLLOWS, 'FCTacticsFollow', squad.orders.FOLLOW, 160, squad.orders.RUN | squad.orders.SWIM)
    arm = rec('MISC', ITEM, sub('EDID', 'FCTacticsArm') + sub('OBND', P('<6h', -8, -8, 0, 8, 8, 8)) + sub('FULL', 'Machine Arm of No Known Maker') + sub('MODL', r'Clutter\Junk\SensorModule.NIF') + sub('DATA', P('<If', 400, 12.)))
    return {'DIAL': rec('DIAL', GREETING, hello) + group(GREETING, 7, b''.join(play.greetings for play in plays)),
            'QUST': rec('QUST', TALK, sub('EDID', KEY) + sub('FULL', 'Fallout Tactics') + sub('DATA', P('<BB2xf', 0x11, 82, 0))),
            'GLOB': glob('FCTacticsFar', FAR), 'PACK': package + stay(), 'MISC': arm}


def gather():
    """The scripts that keep the squad with the player from one mission to the next. Who is somewhere in the mission already, in a house
    or outside, stays there: they come through doors by themselves, and some have orders to wait."""
    rows = ['if iLand > FCTacticsFar', '    set FCTacticsFar to iLand', 'endif']
    for n, recruit in enumerate(squad.SQUAD):
        rows += [f'if FCTacticsFar >= {recruit.joins}', f'    let rOne := {form(squad.PLACED + n)}', '    let iThere := Call rHere rOne', '    if iThere == 0 && (rOne.GetDead) == 0',
                 f'        rOne.MoveTo player {-140 + 70 * n} -170 10', '    endif', 'endif']
    come = 'int iLand\nint iThere\nref rOne\nref rHere\nbegin function { iLand, rHere }\n' + '\n'.join('    ' + row for row in rows) + '\nend'
    rows = [f'let rOrders := {form(squad.ORDERS)}', 'let rCall := CompileScript "FCSquad/Join.txt"']
    for n, recruit in enumerate(squad.SQUAD): rows += [f'if iLand >= {recruit.joins}', f'    let rOne := {form(squad.PLACED + n)}', '    Call rCall rOne rOrders', 'endif']
    join = 'int iLand\nref rOne\nref rOrders\nref rCall\nbegin function { iLand }\n' + '\n'.join('    ' + row for row in rows) + '\nend'
    return {'Come': come, 'Join': join}


def aside(base):
    """Whoever follows the player steps back from the truck, so that nobody stands at its door or climbs on its bed."""
    return f'''ref rTruck
ref rAside
ref rOne
ref rCall
int iSlot
int iMove
int iNear
float fFar
begin function {{  }}
    let rTruck := {form(base + TRUCK)}
    let fFar := {OFF_TRUCK}
    let rCall := CompileScript "FCSquad/Near.txt"
    let iNear := Call rCall player rTruck {OFF_TRUCK}
    if iNear
        let fFar := player.GetDistance rTruck
    endif
    if fFar > {AT_TRUCK} && fFar < {OFF_TRUCK}
        return
    endif
    let rAside := {form(base + ASIDE)}
    let rCall := CompileScript "FCSquad/Order.txt"
    while iSlot < 5
        let rOne := player.AuxVarGetRef "_FCSquad" iSlot
        let iSlot += 1
        if eval IsReference rOne
            let iMove := rOne.AuxVarGetFlt "_FCSqMove"
            if fFar <= {AT_TRUCK} && iMove == {FOLLOWING}
                rOne.AuxVarSetFlt "_FCTAside" 1
                Call rCall rOne {GOING} rAside
            elseif fFar >= {OFF_TRUCK} && (rOne.AuxVarGetFlt "_FCTAside")
                rOne.AuxVarSetFlt "_FCTAside" 0
                if iMove == {GOING}
                    Call rCall rOne {FOLLOWING} player
                endif
            endif
        endif
    loop
end'''


def ship(plays, data, store):
    """Writes the scripts, the shared squad's scripts, and a sound for every line. Answers what ``voices`` has to record into ``store``."""
    tick = 'ref rHere\nref rWorld\nref rCall\nint iHere\nbegin function {}\n'
    scripts = gather()
    for play in plays:
        scripts |= play.scripts()
        if play.tale.truck: scripts['Aside'] = aside(play.base)
        rows = [f'let rHere := {call(f"{play.key}Here")}', 'let iHere := Call rHere player', 'if iHere', f'    if (player.AuxVarGetFlt "*FCTLand") != {play.number}', f'        player.AuxVarSetFlt "*FCTLand" {play.number}', f'        let rCall := {call("Come")}',
                f'        Call rCall {play.number} rHere', '    endif', f'    let rCall := {call(play.key)}', '    Call rCall', '    return', 'endif']
        tick += ''.join(f'    {row}\n' for row in rows)
    tick += '    let rWorld := player.GetParentWorldspace\n    if eval !(IsFormValid rWorld)\n        return\n    endif\n'
    scripts['Tick'] = tick + '    player.AuxVarSetFlt "*FCTLand" 0\nend'
    start = f'ref rCall\nif IsModLoaded "{PLUGIN}"\n    let rCall := {call("Tick")}\n    if eval IsFormValid rCall\n        SetGameMainLoopCallback rCall 1 {PACE} 1\n    else\n        PrintC "{FOLDER}: Tick did not compile"\n    endif\nendif'
    for name, text in scripts.items(): save(data / f'NVSE/user_defined_functions/{FOLDER}/{name}.txt', text)
    save(data / f'NVSE/Plugins/Scripts/gr_{FOLDER}.txt', start)
    squad.orders.ship(data)
    lines = []
    lips.start()
    for sound in [sound for play in plays for sound in play.sounds]:
        path, take = data / 'sound/voice' / PLUGIN.lower() / sound.folder / sound.file, hashlib.sha1(f'{sound.spoken} {sound.words}'.encode()).hexdigest()[:20] + '.wav'
        path.parent.mkdir(parents=True, exist_ok=True)
        if (store / take).is_file(): lips.one((str(path), '', '', str(store / take), sound.words, None))          # with the movements of the mouth
        else: quiet(path.with_suffix('.ogg'), READ * (2 + len(sound.words.split())))
        lines.append({'take': take, 'voice': sound.spoken, 'words': sound.words})
    return lines


def quiet(path, seconds):
    """Silence for as long as a line takes to read, until somebody has recorded it."""
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', f'{seconds:.2f}', '-c:a', 'libvorbis', '-q:a', '0', str(path)], check=True)


def save(path, text):
    if len(text) > LIMIT or max(map(len, text.splitlines())) > LONGEST: raise ValueError(f'{path.name}: {len(text)} letters, the longest line {max(map(len, text.splitlines()))}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((text + '\n').replace('\n', '\r\n').encode('cp1252'))
