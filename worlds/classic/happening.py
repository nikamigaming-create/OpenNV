"""What maps and people of the old games do by themselves: when the player comes and goes, while they are near, and when they are hurt.

``telling`` writes each of these events as a function. Here two loops call them. One knows on which floor of which old map the
player stands and notices every change, the other gives everybody on that floor their turn.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from . import intcode as I
from . import owned
from .events import map_script
from .source import M, TURN, place
from .telling import Telling

ENTER, LEAVE, STAY, TURN_, HURT = 'map_enter', 'map_exit', 'map_update', 'critter', 'damage'
NEAR = 75 * M                                           # as far as a floor on the land reaches from its middle
SOON = 10                                               # frames between two looks for what a talk has led to
WHERE, TURNS = 30, 90                                   # frames between two looks at where the player is, and between two turns
PART = 40                                               # how many calls stand in one function
SHOWN = 16                                              # kinds of steps that are named because they are not carried over
# Lines that change something. A script in which none of them comes up is only for show.
MATTERS = re.compile(r'let FCF|AddItem|RemoveItem|RewardXP|Disable|Enable|Kill|StartCombat|StartConversation|MoveTo|SetPos|Unlock|Lock|TravelTo|CallAfter|Alarm\.txt|Cancel\.txt|ActorValue|GameHour')

HELPERS = {
    'Random': '''int iLow
int iHigh
int iRoll
begin function {iLow, iHigh}
	let iRoll := (GetRandomPercent * 100 + GetRandomPercent) % (iHigh - iLow + 1)
	SetFunctionValue (iLow + iRoll)
end''',
    'Tile': '''ref rWho
float fX
float fY
int iAcross
int iDown
begin function {rWho}
	let fX := (rWho.GetPos X) - KEYBaseX
	let fY := (rWho.GetPos Y) - KEYBaseY
	let iAcross := Floor (0.5 - (0.8660254 * fX + 0.5 * fY) / 60.62178)
	let iDown := Floor (0.5 + (0.5 * fX - 0.8660254 * fY) / 70 + 0.5 * (iAcross % 2))
	SetFunctionValue (iDown * 200 + iAcross)
end''',
    'Between': '''int iOne
int iOther
float fX
float fY
begin function {iOne, iOther}
	let fX := ((iOne % 200) - (iOther % 200)) * 0.8660254
	let fY := (Floor (iOne / 200)) - (Floor (iOther / 200)) - 0.5 * ((iOne % 2) - (iOther % 2))
	SetFunctionValue (Sqrt (fX * fX + fY * fY))
end''',
    'Step': '''int iTile
int iWay
int iFar
int iAcross
int iThere
float fDown
begin function {iTile, iWay, iFar}
	let iAcross := iTile % 200
	let iThere := iAcross + iFar * ((iWay == 3 || iWay == 4) - (iWay == 0 || iWay == 1))
	let fDown := (Floor (iTile / 200)) - 0.5 * (iAcross % 2) + iFar * ((iWay == 2) - (iWay == 5) + 0.5 * (iWay == 1 || iWay == 3) - 0.5 * (iWay == 0 || iWay == 4))
	SetFunctionValue ((Floor (fDown + 0.5 * (iThere % 2) + 0.5)) * 200 + iThere)
end''',
    'Put': '''ref rWho
int iTile
float fAcross
float fDown
begin function {rWho, iTile}
	let fAcross := 0 - 0.8660254 * (iTile % 200)
	let fDown := (Floor (iTile / 200)) - 0.5 * ((iTile % 200) % 2)
	if eval (rWho.GetInSameCell player) == 0 && rWho != player
		rWho.MoveTo player
	endif
	let fDown := fDown * 70
	let fAcross := fAcross * 70
	rWho.SetPos X (KEYBaseX + 0.8660254 * fAcross + 0.5 * fDown)
	rWho.SetPos Y (KEYBaseY + 0.5 * fAcross - 0.8660254 * fDown)
	rWho.SetPos Z ((player.GetPos Z) + 10)
end''',
    'Walk': '''ref rWho
int iTile
ref rGoal
begin function {rWho, iTile}
	let rGoal := rWho.AuxVarGetRef "*KEYGoal"
	if eval IsReference rGoal == 0
		let rGoal := player.PlaceAtMe XMarker 1
		rWho.AuxVarSetRef "*KEYGoal" rGoal
	endif
	rGoal.MoveTo player
	Call (CompileScript "FCWorlds/KEYPut.txt") rGoal iTile
	rWho.TravelToRef rGoal
end''',
    'Inside': '''int iTile
int iLeft
int iRight
int iTop
int iBottom
int iAcross
int iDown
begin function {iTile, iLeft, iRight, iTop, iBottom}
	let iAcross := iTile % 200
	let iDown := Floor (iTile / 200)
	SetFunctionValue (iAcross >= iLeft && iAcross <= iRight && iDown >= iTop && iDown <= iBottom)
end'''}


@dataclass
class Ground:
    """One floor of an old map as it lies in the new game. ``room``: its cell, or nothing on the land."""
    origin: tuple
    middle: tuple
    room: int | None = None

    def base(self):
        """Where the corner of the old map lies: the first of all tiles."""
        return (np.array(self.origin) - TURN @ np.array(self.middle) * M)[:2]

    def spot(self, tile):
        return tuple(round(float(v)) for v in TURN @ (place(tile) - np.array(self.middle)) * M + np.array(self.origin))


@dataclass
class Somebody:
    """One person as they stand on a map: their script, the old number of their kind, and the number of their reference."""
    script: str
    kind: int
    floor: tuple
    ref: int


@dataclass
class Stage:
    """All that events have to know about where things are. It is kept for a later change of the words."""
    esp: str
    world: str
    grounds: dict = field(default_factory=dict)         # {(map, level): Ground}
    people: list = field(default_factory=list)
    brought: dict = field(default_factory=dict)         # {(map, the script that brings them, their kind, their script): reference}
    marks: dict = field(default_factory=dict)           # {map: the name of the marker of its town}

    def one(self, script):
        """The reference of the only one with this script, or nothing."""
        refs = {p.ref for p in self.people if p.script == script}
        return refs.pop() if len(refs) == 1 else None

    def ref(self, number):
        return f'GetFormFromMod "{self.esp}" "{number & 0xffffff:06X}"'


def stage(esp, world, floors, rooms, folk, marks):
    """The stage of a land that has just been built. ``rooms``: the floors that are cells of their own."""
    indoors = {floor.name: floor.first for floor in rooms}
    made = Stage(esp, world, {name: Ground(tuple(floor.origin), tuple(floor.middle), indoors.get(name)) for name, floor in floors.items()}, marks=marks)
    made.people = [Somebody(script, kind, floor, folk.refs[form]) for form, (script, kind, floor) in folk.whose.items() if form in folk.refs]
    made.brought = {(folk.whose[form][2][0], *key): folk.refs[form] for form, key in folk.brought.items() if form in folk.refs}
    return made


class Happening:
    def __init__(self, speech, stage, told=()):
        """``told``: scripts of people and maps whose part is written anew elsewhere."""
        self.s, self.stage, self.told = speech, stage, told
        self.key = speech.key
        self.numbers = {floor: n for n, floor in enumerate(sorted(stage.grounds), 1)}
        self.run = {}                                   # {(script, map, event): the function's name}
        self.lost = defaultdict(int)

    def write(self, save):
        """Every event of every map and everybody on it. Answers the loops that run them."""
        maps = {stem: self.map_script(stem) for stem in {stem for stem, _ in self.stage.grounds}}
        for stem, script in maps.items():
            self.tell(script, stem, (ENTER, LEAVE, STAY), save)
        for script, stem in dict.fromkeys((p.script, p.floor[0]) for p in self.stage.people if p.script and p.script not in self.told):
            self.tell(script, stem, (ENTER, STAY, TURN_, HURT), save)
        for event in (ENTER, LEAVE, STAY):
            self.of_maps(event, maps, save)
        self.of_people('Come', (ENTER,), save)
        self.of_people('Turn', (STAY, TURN_), save)
        self.of_people('Hurt', (HURT,), save)
        self.after_talks(save)
        for name, text in HELPERS.items():
            save(self.key + name, text.replace('KEY', self.key))
        save(self.key + 'Where', self.where())
        self.visits(save)
        save(self.key + 'Now', self.now())
        save(self.key + 'Hit', f'ref rSelf\nref rWho\nbegin function {{rSelf, rWho}}\n\tCall (CompileScript "FCWorlds/{self.key}Hurt.txt") rSelf\nend')
        print('  events of maps and people:', len(self.run), 'not carried over:', dict(sorted(self.lost.items(), key=lambda row: -row[1])[:SHOWN]), flush=True)
        return (('Clock', 1, 1), ('Where', WHERE, 1), ('Now', TURNS, 1), ('Later', SOON, 3))

    def map_script(self, stem):
        """A map has a script of its own, by its own name in most cases."""
        script = map_script(self.s.campaign, stem)
        return None if script in self.told else script

    def tell(self, script, stem, events, save):
        program = script and I.program(self.s.campaign, script)
        if not program:
            return
        texts = {}
        telling = Telling(self.s, texts.__setitem__, self.stage)
        for event in events:
            texts.clear()
            telling.done.clear()
            name = telling.event(script, stem, event)
            if name and any(MATTERS.search(text) for text in texts.values()):
                self.run[script, stem, event] = name
                for title, text in texts.items():
                    save(title, text)
        for what, many in telling.lost.items():
            self.lost[what] += many

    # ---- who gets their turn
    def of_maps(self, event, maps, save):
        """One function for an event of all maps: it takes the number of the floor."""
        rows = []
        for floor, n in self.numbers.items():
            name = self.run.get((maps[floor[0]], floor[0], event))
            if name:
                rows.append(f'if iFloor == {n}\n\t\tCall (CompileScript "FCWorlds/{name}.txt") player player 0 0 0')
        save(self.key + event.title().replace('_', ''), 'int iFloor\nbegin function {iFloor}\n' + ''.join(f'\t{"else" if n else ""}{row}\n' for n, row in enumerate(rows)) + ('\tendif\n' if rows else '') + 'end')

    def of_people(self, title, events, save):
        """One function for an event of everybody. With somebody given it is only for them."""
        chosen = {}
        for floor, n in self.numbers.items():
            calls = [(p.ref, name) for p in self.stage.people if p.floor == floor for event in events if (name := self.run.get((p.script, floor[0], event)))]
            for at in range(0, len(calls), PART):
                part = f'{self.key}{title}{n}_{at // PART}'
                chosen.setdefault(n, []).append(part)
                save(part, self.turns(calls[at:at + PART]))
        lines = [f'if iFloor == {n}\n' + '\n'.join(f'\t\tCall (CompileScript "FCWorlds/{part}.txt") rOnly' for part in parts) for n, parts in chosen.items()]
        save(self.key + title, f'ref rOnly\nint iFloor\nbegin function {{rOnly}}\n\tlet iFloor := {self.name("Floor")}\n' + ''.join(f'\t{"else" if n else ""}{line}\n' for n, line in enumerate(lines)) + ('\tendif\n' if lines else '') + 'end')

    def turns(self, calls):
        lines = []
        for ref, name in calls:
            lines += [f'let rSelf := {self.stage.ref(ref)}', 'if eval (IsReference rSelf) && (IsReference rOnly == 0 || rOnly == rSelf)', '\tif eval (rSelf.GetDead == 0)', f'\t\tCall (CompileScript "FCWorlds/{name}.txt") rSelf player 0 0 0', '\tendif', 'endif']
        return 'ref rOnly\nref rSelf\nbegin function {rOnly}\n' + '\n'.join('\t' + line for line in lines) + '\nend'

    # ---- what a talk leads to
    def after_talks(self, save):
        """A result script leaves a number. Once the talk is over, the function with that number runs for whoever has spoken."""
        telling, rows = Telling(self.s, save, self.stage), []
        for (script, stem, deeds), number in self.s.later.items():
            telling.done.clear()
            name = script not in self.told and telling.after(script, stem, deeds, number)
            if name:
                rows.append((number, f'let rSelf := {self.speaker(script, save)}\n\t\tCall (CompileScript "FCWorlds/{name}.txt") rSelf player 0 0 0'))
        for what, many in telling.lost.items():
            self.lost[what] += many
        parts = [rows[at:at + PART] for at in range(0, len(rows), PART)]
        for at, part in enumerate(parts):
            save(f'{self.key}After{at}', 'int iWhich\nref rSelf\nbegin function {iWhich}\n' + ''.join(f'\t{"else" if n else ""}if iWhich == {number}\n\t\t{does}\n' for n, (number, does) in enumerate(part)) + '\tendif\nend')
        after = self.name('After')
        calls = ''.join(f'\n\tCall (CompileScript "FCWorlds/{self.key}After{at}.txt") iNext' for at in range(len(parts)))
        save(self.key + 'Later', f'''int iNext
begin function {{}}
	if {after} > 0
		player.AuxVarSetFlt "*{after}" {after} -1
		let {after} := 0
	endif
	if MenuMode || (player.AuxVarSize "*{after}") < 1
		return
	endif
	let iNext := player.AuxVarGetFlt "*{after}" 0
	player.AuxVarErase "*{after}" 0{calls}
end''')

    def speaker(self, script, save):
        """How to find whoever has just spoken: the only one with this script, or the nearest of them."""
        refs = sorted({p.ref for p in self.stage.people if p.script == script})
        if len(refs) == 1:
            return self.stage.ref(refs[0])
        name = f'{self.key}Near_{script}'
        lines = [line for ref in refs for line in (f'let rOne := {self.stage.ref(ref)}', 'if eval (IsReference rOne) && (rOne.GetDistance player) < fLeast', '\tlet fLeast := rOne.GetDistance player', '\tlet rBest := rOne', 'endif')]
        save(name, 'ref rOne\nref rBest\nfloat fLeast\nbegin function {}\n\tlet fLeast := 100000\n' + ''.join(f'\t{line}\n' for line in lines) + '\tSetFunctionValue rBest\nend')
        return f'Call (CompileScript "FCWorlds/{name}.txt")'

    # ---- the two loops
    @staticmethod
    def number(n):
        return f'{n:.1f}' if n >= 0 else f'(0 - {-n:.1f})'

    def name(self, what):
        self.s.var(what)
        return self.key + what

    def where(self):
        """On which floor the player is now. Going from one to another ends one stay and begins the next."""
        here, there, first, days = map(self.name, ('Floor', 'Map', 'First', 'Days'))
        rooms = [(n, self.stage.grounds[floor].room) for floor, n in self.numbers.items() if self.stage.grounds[floor].room is not None]
        land = [(n, self.stage.grounds[floor].origin) for floor, n in self.numbers.items() if self.stage.grounds[floor].room is None]
        inside = ''.join(f'\t\t\t{"else" if at else ""}if eval rCell == ({self.stage.ref(room)})\n\t\t\t\tlet iNow := {n}\n' for at, (n, room) in enumerate(rooms))
        outside = ''.join(f'\t\tlet fFar := (fX - ({x:.0f})) * (fX - ({x:.0f})) + (fY - ({y:.0f})) * (fY - ({y:.0f}))\n\t\tif fFar < fLeast\n\t\t\tlet fLeast := fFar\n\t\t\tlet iNow := {n}\n\t\tendif\n'.replace('(-', '(0 - ') for n, (x, y, _) in land)
        call = lambda name, given: f'Call (CompileScript "FCWorlds/{self.key}{name}.txt") {given}'
        return f'''ref rCell
int iNow
int iOld
int iMap
int iFresh
float fX
float fY
float fFar
float fLeast
begin function {{}}
	let iOld := {here}
	if player.IsInInterior
		let rCell := player.GetParentCell
		if eval rCell == (player.AuxVarGetRef "*{self.key}Cell")
			let iNow := iOld
		else
			player.AuxVarSetRef "*{self.key}Cell" rCell
{inside}			endif
		endif
	elseif player.GetInWorldspace {self.stage.world}
		player.AuxVarErase "*{self.key}Cell"
		let fX := player.GetPos X
		let fY := player.GetPos Y
		let fLeast := {NEAR ** 2:.0f}
{outside}	endif
	if iNow && {first} == 0
		let {first} := GameDaysPassed + 1
	endif
	let {days} := ({first} > 0) * (GameDaysPassed + 1 - {first})
	if iNow == iOld
		if iNow && {self.key}Pending && MenuMode == 0
			{call("Due", "").rstrip()}
		endif
		return
	endif
	let iMap := Call (CompileScript "FCWorlds/{self.key}MapOf.txt") iNow
	let iFresh := iMap != {there}
	if iOld && iFresh
		{call("Leave", "iOld")}
		{call("MapExit", "iOld")}
	endif
	let {here} := iNow
	let {there} := iMap
	if iNow == 0
		return
	endif
	{call("Arrive", "iNow iFresh")}
	if iFresh
		{call("MapEnter", "iNow")}
	endif
	{call("Come", "0")}
end'''

    def by_floor(self, given, lines):
        """A function that does something else for every floor. ``lines``: what, for a floor."""
        return f'begin function {{{given}}}\n' + ''.join(f'\t{"else" if at else ""}if iFloor == {n}\n' + ''.join(f'\t\t{line}\n' for line in lines(floor)) for at, (floor, n) in enumerate(self.numbers.items())) + '\tendif\nend'

    def visits(self, save):
        """What is known of every map: its old number, whether the player has been there, and how long ago."""
        maps = owned.maps(self.s.campaign)
        level, new, away, x, y = map(self.name, ('Level', 'New', 'Away', 'BaseX', 'BaseY'))
        left = lambda floor: self.name('Left_' + floor[0])
        save(self.key + 'MapOf', 'int iFloor\n' + self.by_floor('iFloor', lambda floor: [f'SetFunctionValue {maps.get(floor[0], 0)}']))
        save(self.key + 'Leave', 'int iFloor\n' + self.by_floor('iFloor', lambda floor: [f'let {left(floor)} := GameDaysPassed + 1']))
        save(self.key + 'Arrive', 'int iFloor\nint iFresh\nfloat fLeft\n' + self.by_floor('iFloor, iFresh', lambda floor: [
            f'let {level} := {floor[1]}', *(f'let {name} := {self.number(at)}' for name, at in zip((x, y), self.stage.grounds[floor].base())), f'let fLeft := {left(floor)}']).removesuffix('end') + f'''	if iFresh
		let {new} := fLeft == 0
		let {away} := (0 - 1)
		if fLeft
			let {away} := Floor (GameDaysPassed + 1 - fLeft)
		endif
	endif
end''')

    def now(self):
        """The turn of everything on this floor. Nothing goes on behind a menu or in a conversation."""
        here = self.name('Floor')
        return f'''begin function {{}}
	if {here} == 0 || MenuMode
		return
	endif
	Call (CompileScript "FCWorlds/{self.key}MapUpdate.txt") {here}
	Call (CompileScript "FCWorlds/{self.key}Turn.txt") 0
end'''
