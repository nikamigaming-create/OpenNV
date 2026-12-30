"""What one can do with the pumps, machines and other things of the old maps: use them, try a skill on them, or something carried.

The old games let the player point anything at anything. Here a thing that its script gives an answer to can be activated, and
where there is a choice the game's own message box asks which. ``telling`` writes what then happens.
"""
from dataclasses import dataclass, field

from ..crosscountry.dialogue import assign
from ..crosscountry.records import P, rec, sub
from . import intcode as I
from . import owned
from . import structure as S
from .passages import ladders
from .telling import USED, Telling, converses

SCENERY, WALL, MISC = 2, 3, 5                           # kinds of old things that are neither carried nor alive
USE, WITH, SKILL, HURT = 'use', 'use_obj_on', 'use_skill_on', 'damage'
SKILLS = {6: 'Give first aid', 7: 'Use Medicine', 8: 'Sneak', 9: 'Pick the lock', 10: 'Steal', 11: 'Disarm it', 12: 'Use Science', 13: 'Repair it'}
BY_ITSELF = 'Use it'
BLAST = 'Set a charge against it'
CHARGES = ('WeapNVDynamite', 'WeapNVLongFuseDynamite', 'WeapNVC4PlasticExplosive', 'WeapNVTimeBomb')
FUSE = 6                                                # seconds to get away
LISTENED = 60                                           # how many forms one script listens to
MACHINE = 0x2d, 0, 'any'                                # the voice type, the sex and the kind of throat of a thing that talks
ROLLS = {'Roll': 100, 'RollTen': 10}                    # the sides of the dice


@dataclass
class Handled:
    """One script of things, with everything it can be asked for."""
    where: str
    name: str
    does: dict = field(default_factory=dict)            # {event: its function}
    items: tuple = ()
    skills: tuple = ()
    talks: bool = False                                 # whether it has a conversation of its own, like a computer


class Handling:
    def __init__(self, speech, first):
        """``first``: the first of the form numbers for what can be activated."""
        self.s, self.next = speech, first
        self.stage = None                               # where everything is, as soon as that is known
        self.known = {}                                 # {script: Handled, or nothing}
        self.forms = {}                                 # {(model, script): form}
        self.record = b''
        self.talking = b''                              # the records of the things that talk
        self.touch = None                               # the script that keeps a thing from talking before it is asked to
        self.touches = b''

    # ---- which things
    def things(self, x, stem):
        """What the scripts of a map make of its things: {serial number: ('act', script)}."""
        run, climbs = owned.scripts(self.s.campaign, stem), ladders(self.s.campaign, stem)
        return {o['serial']: ('act', run[o['script']]) for o in x.objects
                if o['type'] in (SCENERY, WALL, MISC) and not o['door'] and o['script'] in run and run[o['script']] not in climbs and self.answers(run[o['script']], stem, o)}

    def answers(self, script, stem, thing):
        """What a script answers when somebody handles its thing, or nothing."""
        if script not in self.known:
            kinds = owned.kinds(self.s.campaign, {SCENERY: 'pro_scen', WALL: 'pro_wall', MISC: 'pro_misc'}[thing['type']])
            self.known[script] = self.look(script, stem, kinds.get(thing['pid'] & 0xffffff) or 'Something')
        return self.known[script]

    def look(self, script, stem, name):
        program = I.program(self.s.campaign, script)
        if not program:
            return None
        told = Handled(stem, name.encode('cp1252', 'ignore').decode('cp1252'), talks=converses(program))
        self.tell(script, told, lambda *_: None)
        told.items = tuple(n for n in asked_for(program, WITH, ('obj_pid', USED)) if self.s.item(n)) if WITH in told.does else ()
        told.skills = tuple(n for n in asked_for(program, SKILL, ('action_being_used',)) if n in SKILLS) if SKILL in told.does else ()
        return told if {USE, HURT} & set(told.does) or told.items or told.skills else None

    def tell(self, script, told, save):
        telling = Telling(self.s, save, self.stage)
        telling.thing = True
        told.does = {event: name for event in (USE, WITH, SKILL, HURT) if (name := telling.event(script, told.where, event))}
        return telling

    def form(self, model, script, mesh, bounds):
        """The number of what stands there, for one model and script."""
        if (model, script) not in self.forms:
            form = self.forms[model, script] = self.number()
            said = sub('EDID', f'{model}_{script}') + sub('OBND', P('<6h', *bounds)) + sub('FULL', self.known[script].name) + sub('MODL', mesh)
            if self.known[script].talks:
                self.talking += rec('TACT', form, said + sub('SCRI', self.held_back()) + sub('VNAM', MACHINE[0]))
            else:
                self.record += rec('ACTI', form, said)
        return self.forms[model, script]

    def number(self):
        self.next += 1
        return self.next - 1

    def held_back(self):
        """The script that keeps a thing silent when it is touched: what it does then is for its old script to say."""
        if self.touch is None:
            self.touch, name = self.number(), self.s.key + 'Touched'
            self.touches = rec('SCPT', self.touch, sub('EDID', name + 'Call') + assign(name, self.s.var('Touched'), 1, event=name + 'Call'))
        return self.touch

    def speakers(self):
        """The things that talk: {script: (the map it is on, its forms)}."""
        return {script: (told.where, [form for (_, owner), form in self.forms.items() if owner == script]) for script, told in self.known.items() if told and told.talks}

    # ---- the scripts
    def write(self, save, esp, stage):
        """Everything that happens when things are handled. Answers the calls that listen for it, to make when a game is loaded."""
        self.stage = stage
        lost, listens = {}, []
        key = self.s.key
        for script, told in self.known.items():
            if not told:
                continue
            for what, many in self.tell(script, told, save).lost.items():
                lost[what] = lost.get(what, 0) + many
            save(f'{key}Use_{script}', self.choice(script, told))
            save(f'{key}Did_{script}', self.chosen(told))
            for form in (form for (_, owner), form in self.forms.items() if owner == script):
                listens += [f'let rThing := GetFormFromMod "{esp}" "{form & 0xffffff:06X}"\n\tlet rUse := CompileScript "FCWorlds/{key}Use_{script}.txt"\n\tSetEventHandler "OnActivate" rUse "first"::rThing "second"::PlayerRef']
        save(f'{key}Charge', charge(key))
        save(f'{key}Bang', 'ref rSelf\nbegin function {rSelf}\n\trSelf.PlaceAtMe NVDynamiteExplosion 1\nend')
        for name, sides in ROLLS.items():
            save(key + name, roll(sides))
        items = sorted({n for told in self.known.values() if told for n in told.items})
        save(key + 'Thing', 'int iOld\nbegin function {iOld}\n' + ''.join(f'\t{"else" if n else ""}if iOld == {pid}\n\t\tSetFunctionValue {self.item(pid)}\n' for n, pid in enumerate(items)) + ('\tendif\n' if items else '') + 'end')
        print('  things to handle:', sum(bool(t) for t in self.known.values()), 'scripts,', len(self.forms), 'forms; not carried over:', dict(sorted(lost.items(), key=lambda row: -row[1])[:14]), flush=True)
        parts = [listens[n:n + LISTENED] for n in range(0, len(listens), LISTENED)]
        for n, part in enumerate(parts):
            save(f'{key}Listen{n}', 'ref rUse\nref rThing\nbegin function {}\n' + '\n'.join('\t' + line for line in part) + '\nend')
        return '\n'.join(f'Call (CompileScript "FCWorlds/{key}Listen{n}.txt")' for n in range(len(parts)))

    def item(self, pid):
        return next((name for name, number in self.s.items.items() if number == self.s.item(pid)), None) or self.s.own_items[pid][1]

    def options(self, told):
        """Everything the box can offer: (when, words, the call)."""
        call = lambda event, thing=0, skill=0: f'Call (CompileScript "FCWorlds/{told.does[event]}.txt") rSelf player {thing} {skill} 0'
        names = owned.kinds(self.s.campaign, 'pro_item')
        if USE in told.does:
            yield '', BY_ITSELF, call(USE)
        for n in told.skills:
            yield '', SKILLS[n], call(SKILL, skill=n)
        if HURT in told.does:
            yield ' + '.join(f'(player.GetItemCount {name})' for name in CHARGES), BLAST, f'Call (CompileScript "FCWorlds/{self.s.key}Charge.txt") rSelf (CompileScript "FCWorlds/{told.does[HURT]}.txt")'
        for n in told.items:
            yield f'player.GetItemCount {self.item(n)}', 'Use: ' + names.get(n, 'this'), call(WITH, thing=n)

    def choice(self, script, told):
        """Somebody has touched the thing: note what can be done now, and ask."""
        key, rows = self.s.key, list(self.options(told))
        once = f'\tif {self.talk_name()}\n\t\treturn\n\tendif\n' if told.talks else ''
        if len(rows) == 1 and not rows[0][0]:
            return f'ref rSelf\nref rWho\nbegin function {{rSelf, rWho}}\n{once}\t{rows[0][2]}\nend'
        lines = [f'player.AuxVarSetRef "*{key}Used" rSelf', f'player.AuxVarErase "*{key}Option"', f'let sSaid := "{told.name}"']
        for n, (when, words, _) in enumerate(rows):
            row = [f'player.AuxVarSetFlt "*{key}Option" {n} iRow', 'let iRow += 1', f'let sSaid := sSaid + "|{words}"']
            lines += [f'if eval {when}', *('\t' + line for line in row), 'endif'] if when else row
        lines += [f'player.AuxVarSetFlt "*{key}Options" iRow', f'MessageBoxExAlt (CompileScript "FCWorlds/{key}Did_{script}.txt") "%z|Leave it" sSaid', 'sv_Destruct sSaid']
        return 'ref rSelf\nref rWho\nint iRow\nstring_var sSaid\nbegin function {rSelf, rWho}\n' + once + '\n'.join('\t' + line for line in lines) + '\nend'

    def talk_name(self):
        """The variable that says a thing is about to talk. Its touch then means nothing else."""
        return self.s.var('Talks') and self.s.key + 'Talks'

    def chosen(self, told):
        """The box has been answered."""
        key = self.s.key
        does = ''.join(f'\t{"else" if n else ""}if iOption == {n}\n\t\t{call}\n' for n, (_, _, call) in enumerate(self.options(told)))
        return (f'int iButton\nint iOption\nref rSelf\nbegin function {{iButton}}\n\tif iButton >= (player.AuxVarGetFlt "*{key}Options")\n\t\treturn\n\tendif\n'
                f'\tlet iOption := player.AuxVarGetFlt "*{key}Option" iButton\n\tlet rSelf := player.AuxVarGetRef "*{key}Used"\n{does}\tendif\nend')


def charge(key):
    """One of the player's charges goes off beside a thing a little later, and then what the old game had for its damage happens."""
    taken = ''.join(f'\t{"else" if n else ""}if player.GetItemCount {name}\n\t\tplayer.RemoveItem {name} 1\n' for n, name in enumerate(CHARGES))
    return (f'ref rSelf\nref rThen\nbegin function {{rSelf, rThen}}\n{taken}\tendif\n\tMessageEx "The fuse burns. Get away from it."\n'
            f'\tCallAfterSeconds {FUSE} (CompileScript "FCWorlds/{key}Bang.txt") 0 rSelf\n\tCallAfterSeconds {FUSE + 1} rThen 0 rSelf player 0 0 0\nend')


def roll(sides):
    """The old dice: 0 and 1 for a bad and a plain failure, 2 and 3 for success and a very good one."""
    return f'''float fSkill
float fBy
begin function {{fSkill}}
\tlet fBy := fSkill - (GetRandomPercent * {sides} / 100) - 1
\tif fBy >= 0
\t\tSetFunctionValue (2 + (GetRandomPercent < (fBy * {100 // sides} / 10)))
\telse
\t\tSetFunctionValue (GetRandomPercent >= (0 - (fBy * {100 // sides} / 10)))
\tendif
end'''


def asked_for(program, event, what):
    """The numbers that an event compares something with, in the order it asks."""
    found, names, seen = {}, {what}, set()
    todo = [S.event(program, event)[0]]
    while todo:
        for row in S.walk(todo.pop(0)):
            if row[0] == 'put' and row[2] in names:
                names.add(row[1])
            elif row[0] == 'if':
                found.update(dict.fromkeys(compared(row[1], names)))
            elif row[0] == 'call' and isinstance(row[1], int) and row[1] not in seen:
                seen.add(row[1])
                todo.append(S.step(program, row[1])[0])
    return tuple(found)


def compared(question, names):
    """The numbers that one of these values is compared with inside a question."""
    if not isinstance(question, tuple):
        return
    if question[0] in ('==', '!=') and question[1] in names and isinstance(question[2], int):
        yield question[2]
    for part in question[1:]:
        yield from compared(part, names)
