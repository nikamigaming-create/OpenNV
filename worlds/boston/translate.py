"""Turns compiled Papyrus into New Vegas script, one text file for each function, for xNVSE and JIP LN to compile while the game starts.

It translates what New Vegas can do in the same moment, and refuses the rest with a reason: a function is either whole or not there.

A script is written in one of two ways. Where the thing that it hangs on is known, what the editor set is filled in. Where another script speaks to
it, the thing comes as the first argument (rMe). Either way what a script keeps lies on its thing, under the name of the script that declares it, so
both find the same. ``given`` lays down there what the editor set.
``python -m worlds.boston.count`` runs it over every script of the player's own Fallout 4 and adds up both.
"""
import re
import zlib
from dataclasses import dataclass, field

from .attached import Thing
from .certain import UNKNOWN, settled, target as written
from .pex import AUTO, NATIVE, Function, Name

NOTHING = '::nonevar'
SAVED = 'FCB'                                       # begins the name of every value that has to outlive its function
OPERATORS = dict(iadd='+', fadd='+', isub='-', fsub='-', imul='*', fmul='*', fdiv='/', imod='%', eq='==', lt='<', le='<=', gt='>', ge='>=', join='+')
SIMPLE = {'int': 'int', 'float': 'float', 'bool': 'int', 'string': 'string_var', 'var': 'ref'}

# What a call becomes. {0} is whom it is said to, {1} and on what goes with it. A leading = means that it gives something back.
QUEST = {
    'setstage': 'SetStage {0} {1}', 'setcurrentstageid': 'SetStage {0} {1}', 'getstage': '=GetStage {0}', 'getcurrentstageid': '=GetStage {0}',
    'getstagedone': '=GetStageDone {0} {1}', 'isstagedone': '=GetStageDone {0} {1}', 'setobjectivedisplayed': 'SetObjectiveDisplayed {0} {1} {2}',
    'setobjectivecompleted': 'SetObjectiveCompleted {0} {1} {2}', 'isobjectivedisplayed': '=GetObjectiveDisplayed {0} {1}',
    'isobjectivecompleted': '=GetObjectiveCompleted {0} {1}', 'completeallobjectives': 'CompleteAllObjectives {0}', 'completequest': 'CompleteQuest {0}',
    'start': 'StartQuest {0}', 'stop': 'StopQuest {0}', 'isrunning': '=GetQuestRunning {0}', 'iscompleted': '=GetQuestCompleted {0}',
    'setobjectiveskipped': 'SetObjectiveDisplayed {0} {1} 0', 'setobjectivefailed': 'SetObjectiveDisplayed {0} {1} 0', 'setactive': 'ForceActiveQuest {0}', 'failallobjectives': 'FailQuest {0}'}
PLACED = {
    'enable': '{0}.Enable', 'disable': '{0}.Disable', 'enablenowait': '{0}.Enable', 'disablenowait': '{0}.Disable', 'isdisabled': '={0}.GetDisabled',
    'isenabled': '={0}.GetDisabled == 0', 'delete': '{0}.MarkForDelete', 'additem': '{0}.AddItem {1} {2} {3}', 'removeitem': '{0}.RemoveItem {1} {2} {3}',
    'getitemcount': '={0}.GetItemCount {1}', 'removeallitems': '{0}.RemoveAllItems {1}', 'activate': '{0}.Activate {1} {2}', 'lock': '{0}.Lock',
    'unlock': '{0}.Unlock', 'islocked': '={0}.GetLocked', 'setlocklevel': '{0}.Lock {1}', 'setopen': '{0}.SetOpenState {1}', 'getdistance': '={0}.GetDistance {1}',
    'moveto': '{0}.MoveTo {1} {2} {3} {4}', 'placeatme': '={0}.PlaceAtMe {1} {2}', 'getparentcell': '={0}.GetParentCell', 'getbaseobject': '={0}.GetBaseObject',
    'getpositionx': '={0}.GetPos X', 'getpositiony': '={0}.GetPos Y', 'getpositionz': '={0}.GetPos Z', 'getanglez': '={0}.GetAngle Z',
    'setposition': '{0}.SetPosEx {1} {2} {3}', 'setscale': '{0}.SetScale {1}', 'getscale': '={0}.GetScale', 'getlinkedref': '={0}.GetLinkedRef',
    'is3dloaded': '={0}.HasLoaded3D', 'blockactivation': '{0}.SetDestroyed {1}', 'setdestroyed': '{0}.SetDestroyed {1}',
    'addtomap': 'ShowMap {0} 0', 'placeactoratme': '={0}.PlaceAtMe {1} 1', 'getactorowner': '={0}.GetOwner', 'isinlocation': None,
    'ismapmarkervisible': '={0}.GetMapMarkerVisible', 'damageobject': '{0}.DamageObject {1}'}
ACTOR = {
    'kill': '{0}.KillActor {1}', 'killsilent': '{0}.KillActor', 'isdead': '={0}.GetDead', 'evaluatepackage': '{0}.EvaluatePackage', 'startcombat': '{0}.StartCombat {1}',
    'stopcombat': '{0}.StopCombat', 'isincombat': '={0}.IsInCombat', 'addtofaction': '{0}.AddToFaction {1} 0', 'removefromfaction': '{0}.RemoveFromFaction {1}',
    'isinfaction': '={0}.GetInFaction {1}', 'addspell': '{0}.AddSpell {1}', 'removespell': '{0}.RemoveSpell {1}', 'hasspell': '={0}.IsSpellTarget {1}',
    'equipitem': '{0}.EquipItem {1} {2} {3}', 'unequipitem': '{0}.UnequipItem {1} {2} {3}', 'isequipped': '={0}.GetEquipped {1}', 'addperk': '{0}.AddPerk {1}',
    'hasperk': '={0}.HasPerk {1}', 'removeperk': '{0}.RemovePerk {1}', 'setghost': '{0}.SetGhost {1}', 'setrestrained': '{0}.SetRestrained {1}',
    'setunconscious': '{0}.SetUnconscious {1}', 'isunconscious': '={0}.GetUnconscious', 'getlevel': '={0}.GetLevel', 'resurrect': '{0}.ResurrectActor',
    'getcombattarget': '={0}.GetCombatTarget', 'issneaking': '={0}.IsSneaking', 'isweapondrawn': '={0}.IsWeaponOut', 'getactorbase': '={0}.GetBaseObject',
    'getleveledactorbase': '={0}.GetBaseObject', 'getsitstate': '={0}.GetSitting', 'isinpowerarmor': '=0', 'showbartermenu': '{0}.ShowBarterMenu', 'playidle': '{0}.PlayIdle {1}', 'getdialoguetarget': '={0}.GetDialogueTarget'}
ALIAS = {'getreference': '={0}', 'getref': '={0}', 'getactorreference': '={0}', 'getactorref': '={0}', 'trytoenable': '{0}.Enable', 'trytodisable': '{0}.Disable',
         'trytoenablenowait': '{0}.Enable', 'trytodisablenowait': '{0}.Disable', 'trytokill': '{0}.KillActor', 'trytoevaluatepackage': '{0}.EvaluatePackage'}
OTHERS = {
    'globalvariable': {}, 'message': {'show': 'ShowMessage {0}'}, 'sound': {'play': '{1}.PlaySound3D {0}'}, 'faction': {'setenemy': 'SetEnemy {0} {1} 0 0', 'setally': 'SetAlly {0} {1} 1 1'},
    'formlist': {'getsize': '=ListGetCount {0}', 'getat': '=ListGetNthForm {0} {1}', 'addform': 'ListAddForm {0} {1}', 'hasform': '=(ListGetFormIndex {0} {1}) >= 0'},
    'cell': {'reset': 'ResetInterior {0}'}, 'weather': {'forceactive': 'ForceWeather {0} 1', 'setactive': 'SetWeather {0} 1'},
    'actorbase': {'setessential': 'SetEssential {0} {1}'}, 'musictype': {'add': 'PlayMusic {0}'}, 'spell': {'cast': '{1}.Cast {0} {2}'}}
WHOLE = {                                          # said to nobody
    ('game', 'getplayer'): '=player', ('game', 'rewardplayerxp'): 'RewardXP {1}', ('game', 'getform'): None, ('game', 'disableplayercontrols'): 'DisablePlayerControls',
    ('game', 'enableplayercontrols'): 'EnablePlayerControls', ('game', 'showtutorialmessage'): None, ('utility', 'randomint'): '=GetRandomInRange {1} ({2} + 1)',
    ('utility', 'randomfloat'): '={1} + ({2} - {1}) * Rand 0 1', ('utility', 'getcurrentgametime'): '=GameDaysPassed', ('utility', 'getcurrentrealtime'): None,
    ('math', 'abs'): '=Abs {1}', ('math', 'floor'): '=Floor {1}', ('math', 'ceiling'): '=Ceil {1}', ('math', 'sqrt'): '=Sqrt {1}',
    ('game', 'getcaps'): '=player.GetItemCount Caps001', ('game', 'giveplayercaps'): 'player.AddItem Caps001 {1}', ('game', 'removeplayercaps'): 'player.RemoveItem Caps001 {1}',
    ('debug', 'messagebox'): 'MessageBoxEx "%z" {1}', ('debug', 'notification'): 'MessageEx "%z" {1}'}
# What New Vegas does by itself or has nothing for, and nobody misses in the story: cameras of a talk, moods, achievements.
SILENT = {('game', 'startdialoguecameraorcenterontarget'), ('game', 'stopdialoguecamera'), ('game', 'addachievement'), ('debug', 'trace'), ('debug', 'tracestack'), ('debug', 'traceandbox'), ('debug', 'openuserlog'), ('debug', 'traceuser')}
MOODS = {'changeanimarchetype', 'changeanimflavor', 'changeanimfacearchetype'}
SPOKEN = {'saycustom', 'say', 'setvolume', 'forcestart', 'playsceneusingpackages'}

# What New Vegas can tell a script of: name of the event for SetEventHandler, and which of its two things is the one that it happens to.
EVENTS = {
    'onactivate': ('OnActivate', 0), 'ontriggerenter': ('OnTriggerEnter', 0), 'ontriggerleave': ('OnTriggerLeave', 0), 'ondeath': ('OnDeath', 0), 'ondying': ('OnDeath', 0),
    'onopen': ('OnOpen', 0), 'onclose': ('OnClose', 0), 'onload': ('OnLoad', 0), 'onhit': ('OnHit', 0), 'oncontainerchanged': ('OnAdd', 1),
    'onequipped': ('OnActorEquip', 1), 'onunequipped': ('OnActorUnequip', 1), 'oncombatstatechanged': ('OnStartCombat', 0), 'ondestructionstagechanged': ('OnDestructionStageChange', 0),
    'onread': ('OnActivate', 0)}

# Both games know these under one name. All others belong to Fallout 4 alone.
VALUES = {'aggression', 'confidence', 'assistance', 'health', 'strength', 'perception', 'endurance', 'charisma', 'intelligence', 'agility', 'luck', 'paralysis',
          'invisibility', 'fatigue', 'carryweight', 'speedmult', 'energyresist', 'damageresist', 'poisonresist', 'radresist', 'ignorecrippledlimbs',
          *(f'variable{i:02}' for i in range(1, 11))}
VALUED = {'getvalue': '={0}.GetAV {1}', 'getbasevalue': '={0}.GetBaseAV {1}', 'setvalue': '{0}.SetAV {1} {2}', 'modvalue': '{0}.ModAV {1} {2}',
          'damagevalue': '{0}.DamageAV {1} {2}', 'restorevalue': '{0}.RestoreAV {1} {2}', 'trytosetactorvalue': '{0}.SetAV {1} {2}'}

WAITS = {'wait', 'waitmenumode', 'waitgametime', 'waitfor3dload', 'waitforanimationevent', 'playanimationandwait', 'playgamebryoanimationandwait', 'playandwait'}
PARALLEL = {'callfunctionnowait', 'callfunction', 'callglobalfunctionnowait', 'callglobalfunction', 'setpropertyvalue', 'getpropertyvalue', 'setpropertyvaluenowait', 'getvariable'}
LISTENING = ('registerfor', 'unregisterfor', 'sendcustomevent', 'addinventoryeventfilter', 'sendstoryevent')
WORKSHOP = 'workshop'


NATIVE_KINDS = ('quest', 'actor', 'objectreference', 'referencealias', 'scene', 'locationalias', 'refcollectionalias', 'activemagiceffect', *OTHERS)
BROUGHT = ('quest', 'objectreference', 'actor', 'referencealias', 'form', 'scriptobject', 'alias', 'scene', 'topicinfo', 'package', 'terminal', 'perk', 'activemagiceffect')
RING = '''float fDue
float fId
int iTurn
ref rAgain
ref rCode
ref rMe
begin function {{rMe, iTurn, fId, fDue}}
	if eval ((AuxVarGetFlt "{key}" 0 rMe) != iTurn)
		return
	endif
	if GameDaysPassed < fDue
		let rAgain := CompileScript "{own}"
		CallAfterSeconds 2 rAgain 0 rMe iTurn fId fDue
		return
	endif
	let rCode := CompileScript "{file}"
	Call rCode {me}fId
end
'''                                                 # a clock that was set again or stopped has another turn by now, and stays still


class Refused(Exception):
    def __init__(self, kind, what=''):
        super().__init__(f'{kind}: {what}')
        self.kind, self.what = kind, what


@dataclass
class Made:
    """The functions of one script on one thing, as New Vegas script."""
    name: str
    files: dict = field(default_factory=dict)       # name of the function: text
    refused: dict = field(default_factory=dict)     # name of the function: Refused
    events: dict = field(default_factory=dict)      # Papyrus' name of an event: name of the function that answers
    notes: set = field(default_factory=set)         # what is not quite the same


class Book:
    """All scripts by name, so that a script can be read together with those that it grew out of."""

    def __init__(self, fetch):
        self.fetch, self.kept, self.anyones = fetch, {}, {}
        self.stand_in = None                         # a global that New Vegas has, for a trial whether the scripts compile without Fallout 4's own
        self.shared, self.without = {}, {}           # functions for whoever comes: file: (text, what it needs), and why one is not there

    def __call__(self, name):
        name = name.lower()
        if name not in self.kept:
            self.kept[name] = self.fetch(name)
        return self.kept[name]

    def line(self, name):
        """The script and those before it, down to what the game itself brings."""
        found = []
        while name and (one := self(name)):
            found.append(one)
            name = one.parent
        return found

    def family(self, kind):
        """Whether a type is a quest, something placed in the world, an alias, and so on."""
        for one in [kind.lower(), *(x.name.lower() for x in self.line(kind))]:
            if one in NATIVE_KINDS:
                return one
        return kind.lower()

    def own(self, kind):
        """Whether a type is a script that somebody wrote, and not one that the game brings."""
        return kind.lower() not in (*BROUGHT, *NATIVE_KINDS) and self(kind) is not None

    def anyone(self, kind, like):
        """A script for whatever thing it is called on."""
        kind = kind.lower()
        if kind not in self.anyones:
            self.anyones[kind] = Context(self, kind, {} if like.values is not None else None, place=like.place, fill=like.fill, names=like.names, anyone=True)
        return self.anyones[kind]


def plain(name):
    return re.sub(r'\W+', '', name)


class Writer:
    """One function."""

    def __init__(self, script, function, context):
        self.script, self.function, self.context = script, function, context
        self.kinds = {n.lower(): t for n, t in (*function.takes, *function.locals)}
        self.names, self.forms, self.scripts, self.lines = {}, {}, {}, []

    # --- names and values

    def kind(self, value):
        """The Papyrus type of a value."""
        if not isinstance(value, Name):
            return {bool: 'bool', int: 'int', float: 'float', str: 'string'}.get(type(value), 'none')
        word = value.word.lower()
        return 'self' if word == 'self' else self.kinds.get(word) or self.context.kind(word) or 'none'

    def sort(self, kind):
        if kind.endswith('[]'):
            return 'array_var'
        if '#' in kind:
            raise Refused('structs', kind)
        return SIMPLE.get(kind.lower(), 'ref')

    def own(self, word):
        """A local value under a name that New Vegas takes."""
        word = word.lower()
        if word not in self.names:
            letter = {'int': 'i', 'float': 'f', 'string_var': 's', 'array_var': 'a', 'ref': 'r'}[self.sort(self.kinds[word])]
            self.names[word] = f'{letter}{plain(word)[:20].capitalize()}{len(self.names)}'
        return self.names[word]

    def form(self, thing):
        """A record, asked for once at the top of the function."""
        if thing.alias >= 0:
            thing = self.context.filled(thing)
        if thing.form == 0:
            return '0'
        if thing.form == 0x14:
            return 'player'
        where = self.context.place(thing.form)
        if where is None:
            raise Refused('a thing that was not brought along', f'{thing.form:06X}')
        return self.forms.setdefault(where, f'rForm{len(self.forms)}')

    def whoever(self, name):
        """The lines that find the thing of this script."""
        said = self.me()
        return [f'\tlet {n} := GetFormFromMod "{place[0]}" "{place[1]:06X}"'.replace(n, name) for place, n in self.forms.items()] or [f'\tlet {name} := {said}']

    def me(self):
        return 'rMe' if self.context.anyone else self.form(self.context.me)

    def remembered(self, key, sort, whom):
        """What lies on a thing under a name."""
        if sort not in ('int', 'float', 'ref', 'string_var'):
            raise Refused('kept texts and lists', key)
        return f'(AuxVarGet{dict(ref="Ref", string_var="Str").get(sort, "Flt")} "{key}" 0 {whom})'

    def remember(self, key, sort, whom, text):
        if sort not in ('int', 'float', 'ref', 'string_var'):
            raise Refused('kept texts and lists', key)
        if sort == 'ref' and text == '0':
            self.lines.append(f'AuxVarErase "{key}" 0 {whom}')               # nobody, which is what an empty place reads as
            return
        self.lines.append(f'AuxVarSet{dict(ref="Ref", string_var="Str").get(sort, "Flt")} "{key}" ({text}) 0 {whom}')

    def constant(self, value):
        if value is None:
            return '0'
        if isinstance(value, bool):
            return str(int(value))
        if isinstance(value, Thing):
            return self.form(value)
        if isinstance(value, str):
            return '"' + value.replace('%', '%%').replace('"', '%q') + '"'
        if isinstance(value, float):
            return f'{value:.6f}'.rstrip('0').rstrip('.')
        if isinstance(value, dict):
            raise Refused('structs', 'a property')
        if isinstance(value, list):
            return '(Ar_List ' + ', '.join(map(self.constant, value)) + ')' if value else '(Ar_Construct "array")'
        return str(value)

    def say(self, value):
        if not isinstance(value, Name):
            return self.constant(value)
        word = value.word.lower()
        if word == 'self':
            return self.me()
        if word in self.kinds:
            return self.own(word)
        kind, what = self.context.find(word)
        if kind == 'constant':
            return self.constant(what)
        return self.remembered(what, self.sort(self.context.kind(word)), self.me())

    def put(self, target, text):
        word = target.word.lower()
        if word == NOTHING:
            self.lines.append(text)
        elif word in self.kinds:
            self.lines.append(f'let {self.own(word)} := {text}')
        else:
            kind, what = self.context.find(word)
            if kind == 'constant':
                raise Refused('kept texts and lists', word)
            self.remember(what, self.sort(self.context.kind(word)), self.me(), text)

    # --- one step

    def step(self, name, values):
        if name in OPERATORS:
            self.put(values[0], f'{self.say(values[1])} {OPERATORS[name]} {self.say(values[2])}')
        elif name == 'idiv':
            self.put(values[0], f'Floor ({self.say(values[1])} / {self.say(values[2])})')
        elif name == 'not':
            self.put(values[0], f'({self.say(values[1])}) == 0')
        elif name in ('ineg', 'fneg'):
            self.put(values[0], f'0 - {self.say(values[1])}')
        elif name in ('assign', 'cast'):
            target = self.sort(self.kind(values[0])) if values[0].word.lower() != NOTHING else ''
            text, source = self.say(values[1]), self.kind(values[1])
            if source.lower() == 'var' and target not in ('', 'ref'):
                raise Refused('steps on lists and types', 'a number or text out of a value of any kind')
            if name == 'cast' and target == 'string_var' and self.sort(source) != 'string_var':
                text = f'sv_Construct "%g" {text}' if source.lower() in ('int', 'float', 'bool') else f'sv_Construct "%n" {text}'
            elif name == 'cast' and self.kind(values[0]).lower() == 'int' and source.lower() == 'float':
                text = f'Floor {text}'
            elif name == 'cast' and self.kind(values[0]).lower() == 'bool' and self.sort(source) == 'ref':
                text = f'{text} != 0'
            elif name == 'cast' and self.kind(values[0]).lower() == 'bool' and self.sort(source) == 'array_var':
                text = f'(Ar_Size {text}) > 0'
            elif target == 'array_var' and text == '0':
                text = 'Ar_Construct "array"'
            self.put(values[0], text)
            if name == 'cast':
                self.check(values[0], source)
        elif name == 'is' and self.context.book.own(values[2].word if isinstance(values[2], Name) else values[2]):
            self.put(values[0], f'(AuxVarGetFlt "{hangs(values[2].word if isinstance(values[2], Name) else values[2])}" 0 {self.say(values[1])}) != 0')
        elif name == 'call':
            self.call(values[0], values[1], values[2], values[3])
        elif name == 'callstatic':
            self.whole(values[0].word.lower(), values[1].word.lower(), values[2], values[3])
        elif name == 'callparent':
            self.use(self.context.parent(self.script, values[0].word), values[1], values[2])
        elif name == 'return':
            if values[0] is not None:
                self.lines.append(f'SetFunctionValue ({self.say(values[0])})')
            self.lines.append('return')
        elif name == 'array':
            self.put(values[0], 'Ar_Construct "array"')
        elif name == 'length':
            self.put(values[0], f'Ar_Size {self.say(values[1])}')
        elif name == 'item':
            self.put(values[0], f'{self.held(self.say(values[1]), "form[]")}[{self.say(values[2])}]')
        elif name == 'find':
            into = self.own(values[1].word)
            self.lines += [f'let {into} := Ar_Find {self.say(values[2])} {self.say(values[0])}', f'if eval ({into} < 0)', f'let {into} := -1', 'endif']
        elif name == 'setitem':
            self.lines.append(f'let {self.held(self.say(values[0]), "form[]")}[{self.say(values[1])}] := {self.say(values[2])}')
        elif name == 'add':
            self.lines.append(f'Ar_Append {self.say(values[0])} {self.say(values[1])}')
        elif name in ('get', 'set'):
            if self.kind(values[1]) != 'self':
                return self.foreign(name, *values)
            word = Name(self.context.behind(values[0].word))
            self.put(values[2], self.say(word)) if name == 'get' else self.put(word, self.say(values[2]))
        elif name in ('struct', 'member', 'setmember', 'findstruct', 'rfindstruct'):
            raise Refused('structs', name)
        elif name != 'nop':
            raise Refused('steps on lists and types', name)

    def check(self, target, source):
        """Papyrus gives nothing if the thing does not carry the script that it is taken for."""
        word = target.word.lower()
        wanted = self.kinds.get(word, '')
        known = [self.context.name_of_script] if source == 'self' else [source]
        if not self.context.book.own(wanted) or source == 'none' or any(one.name.lower() == wanted.lower() for k in known for one in self.context.book.line(k)):
            return
        self.lines += [f'if eval ((AuxVarGetFlt "{hangs(wanted)}" 0 {self.own(word)}) == 0)', f'let {self.own(word)} := 0', 'endif']

    def foreign(self, name, word, whom, other):
        """A value of another script, which lies on its thing. """
        kind, script = self.kind(whom), None
        for script in self.context.book.line(kind):
            prop = next((p for p in script.properties.values() if p.name.lower() == word.word.lower()), None)
            if prop:
                break
        else:
            raise Refused('values of another script', f'{kind}.{word}')
        if not prop.flags & AUTO:
            raise Refused('worked-out properties', word.word)
        key, sort = kept(script.name, prop.behind), self.sort(prop.type)
        if name == 'get':
            self.put(other, self.remembered(key, sort, self.say(whom)))
        else:
            self.remember(key, sort, self.say(whom), self.say(other))

    def elsewhere(self, kind, word, whom, target, values):
        """A function of another script, or None. It is told whom it is for."""
        if not self.context.book.own(kind):
            return False
        other = self.context.book.anyone(kind, self.context)
        made = other.own(None, word)
        if not made:
            return False
        takes = next(f[word] for f in made[0].states.values() if word in f).takes
        self.context.others.add((other, word))
        self.put(target, ' '.join([f'Call {self.file(other.file((None, None, word)))}', self.say(whom), *self.given(values, takes)]))
        return True

    def given(self, values, takes):
        said = [self.say([] if v is None and kind.endswith('[]') else v) for v, (_, kind) in zip(values, takes)]
        return [f'(0 - {v[1:]})' if v.startswith('-') else v for v in said]         # behind another number it would be taken away from it

    def clock(self, word, values):
        """Starts or stops a clock of this script. In the game's own hours it is looked at every two seconds."""
        hours, number = word.endswith('gametime'), values[1] if word.startswith('start') and len(values) > 1 else values[0] if not word.startswith('start') and values else 0
        answer = self.context.own(self.script, 'ontimergametime' if hours else 'ontimer')
        if not answer:
            return
        title = ('hours' if hours else 'seconds') + (f'_{number}' if isinstance(number, int) else '')
        key, me = self.context.kept(title), self.me()
        self.lines.append(f'AuxVarSetFlt "{key}" ((AuxVarGetFlt "{key}" 0 {me}) + 1) 0 {me}')
        if word.startswith('start'):
            own, file = f'FCBoston/{self.context.name}_ring_{title}.txt', self.context.file(answer)
            self.context.rings[own] = RING.format(key=key, own=own, file=file, me='rMe ' if self.context.anyone else ''), {file}
            due = f'(GameDaysPassed + ({self.say(values[0])}) / 24)' if hours else '0'
            self.lines.append(f'CallAfterSeconds {"2" if hours else self.say(values[0])} {self.file(own)} 0 {me} (AuxVarGetFlt "{key}" 0 {me}) {self.say(number)} {due}')

    def held(self, text, kind='form'):
        """New Vegas takes an order only for a name, so what was looked up gets one first."""
        if not text.startswith('('):
            return text
        word = f'::held{len(self.names)}'
        self.kinds[word] = kind
        self.lines.append(f'let {self.own(word)} := {text}')
        return self.own(word)

    def fill(self, pattern, target, whom, values):
        gives, pattern = pattern.startswith('='), pattern.removeprefix('=')
        said = [whom, *(self.say(v) for v in values)]
        said += ['0'] * 8
        said = [self.held(s) if f'{{{k}}}.' in pattern else s for k, s in enumerate(said)]
        text = pattern.format(*(f'({s})' if ' ' in s and not s.startswith(('(', '"')) else s for s in said))
        if gives and target.word.lower() == NOTHING:
            return
        self.put(target if gives else Name(NOTHING), text)

    def use(self, made, target, values):
        """Another translated function, asked for once at the top."""
        script, state, word = made
        takes = next(f[word] for f in script.states.values() if word in f).takes
        sure = {n: [] if v is None and kind.endswith('[]') else v for v, (n, kind) in zip(values, takes) if v is None or type(v) in (bool, list) or v == -1}
        made = self.context.fixed(made, sure)
        me = ['rMe'] if self.context.anyone and not (made[1] or '').startswith('helper') else []
        self.put(target, ' '.join([f'Call {self.file(self.context.file(made))}', *me, *self.given(values, takes)]))

    def file(self, name):
        return self.scripts.setdefault(name, f'rCode{len(self.scripts)}')

    def call(self, name, whom, target, values):
        word, kind = name.word.lower(), self.kind(whom)
        if word in WAITS:
            raise Refused('waits', word)
        if word in PARALLEL:
            raise Refused('parallel calls', word)
        if word.startswith(LISTENING):
            raise Refused('listening to other things', word)
        if WORKSHOP in word or WORKSHOP in kind.lower():
            raise Refused('settlements', word)
        if kind != 'self' and self.elsewhere(kind, word, whom, target, values):
            return None
        family = self.context.family if kind == 'self' else self.context.book.family(kind)
        if kind == 'self' and (made := self.context.own(self.script, word)):
            return self.use(made, target, values)
        if kind == 'self' and word == 'gotostate':
            self.lines.append(f'AuxVarSetFlt "{self.context.kept("state")}" {self.context.state(values[0])} 0 {self.me()}')
            return None
        if kind == 'self' and word == 'getstate':
            raise Refused('kept texts and lists', word)
        if kind == 'self' and word in ('starttimer', 'canceltimer', 'starttimergametime', 'canceltimergametime'):
            self.clock(word, values)
            return None
        if word in MOODS:
            return None
        if word == 'kill' and values[:1] in ([], [None]):
            word = 'killsilent'                                              # by nobody
        if word == 'getowningquest':
            self.put(target, self.remembered(self.context.kept('quest'), 'ref', 'rMe') if self.context.anyone else self.form(self.context.quest))
            return None
        if family == 'scene' or word in SPOKEN:
            raise Refused('dialogue scenes', word)
        if family == 'globalvariable' and word in ('getvalue', 'getvalueint', 'setvalue', 'setvalueint', 'mod'):
            called = self.context.called(whom.word.lower()) if whom.word.lower() not in self.kinds else None
            if called is None:
                raise Refused('no such order in New Vegas', 'a global without its name')
            if word.startswith('set'):
                self.lines.append(f'set {called} to {self.say(values[0])}')
            elif word == 'mod':
                self.lines.append(f'set {called} to {called} + ({self.say(values[0])})')
            else:
                self.put(target, f'Floor {called}' if word == 'getvalueint' else called)
            return None
        if word in VALUED and family in ('actor', 'objectreference', 'referencealias'):
            called = self.context.called(values[0].word.lower()) if isinstance(values[0], Name) and values[0].word.lower() not in self.kinds else None
            if (called or '').lower() not in VALUES:
                raise Refused("values of Fallout 4's own", called or word)
            said = [f'({self.say(v)})' for v in values[1:]]
            self.put(target if VALUED[word][0] == '=' else Name(NOTHING), VALUED[word].lstrip('=').format(self.say(whom), called, *said))
            return None
        tables = {'quest': [QUEST], 'actor': [ACTOR, PLACED], 'objectreference': [PLACED], 'referencealias': [ALIAS]}.get(family, [OTHERS.get(family, {})])
        pattern = next((t[word] for t in tables if t.get(word)), None)
        if family == 'spell' and word == 'cast' and values[1:2] in ([], [None]):
            pattern = '{1}.CastImmediateOnSelf {0}'                          # at nobody else
        if pattern is None:
            if any(word in f and not f[word].flags & NATIVE for one in self.context.book.line(kind) for f in one.states.values()):
                raise Refused('functions of another script', f'{kind}.{word}')
            raise Refused('no such order in New Vegas', f'{family}.{word}')
        self.fill(pattern, target, self.say(whom), values)

    def whole(self, where, word, target, values):
        if (where, word) in SILENT:
            return
        if word in WAITS:
            raise Refused('waits', word)
        if WORKSHOP in where:
            raise Refused('settlements', word)
        pattern = WHOLE.get((where, word))
        if pattern is None and (made := self.context.library(where, word)):
            return self.use(made, target, values)
        if pattern is None:
            raise Refused('no such order in New Vegas', f'{where}.{word}')
        self.fill(pattern, target, '', values)

    # --- the way through the steps

    def block(self, start, end, deep=0):
        """Steps ``start`` up to ``end``. Papyrus only ever jumps the way that its compiler writes: over a branch, or back to a loop's head."""
        if deep > 40:
            raise Refused('tangled jumps')
        steps, i = self.function.steps, start
        heads = {}
        for k in range(start, end):
            name, values = steps[k]
            if name == 'jump' and values[0] < 0 and k + values[0] >= start:
                heads.setdefault(k + values[0], k)
        while i < end:
            if i in heads:
                back = heads.pop(i)
                i = self.loop(i, back, deep)
                continue
            name, values = steps[i]
            if name in ('jumpif', 'jumpunless'):
                i = self.branch(i, end, name, values, deep)
            elif name == 'jump':
                if values[0] != 1:
                    raise Refused('tangled jumps')
                i += 1
            else:
                self.step(name, values)
                i += 1

    def branch(self, i, end, name, values, deep):
        steps, target = self.function.steps, i + values[1]
        if not i < target <= end:
            raise Refused('tangled jumps')
        said = self.say(values[0])
        self.lines.append(f'if eval ({said})' if name == 'jumpunless' else f'if eval (({said}) == 0)')
        last, after = steps[target - 1], target
        if target - 1 > i and last[0] == 'jump' and last[1][0] > 0:
            after = target - 1 + last[1][0]
            if after > end:
                raise Refused('tangled jumps')
            self.block(i + 1, target - 1, deep + 1)
            if after > target:
                self.lines.append('else')
                self.block(target, after, deep + 1)
        else:
            self.block(i + 1, target, deep + 1)
        self.lines.append('endif')
        return after

    def loop(self, head, back, deep):
        """while: the question is worked out anew each time round."""
        steps, out = self.function.steps, back + 1
        way = next((k for k in range(head, back) if steps[k][0] == 'jumpunless' and k + steps[k][1][1] == out), None)
        if way is None:
            raise Refused('tangled jumps')
        self.lines.append('while 1')
        self.block(head, way, deep + 1)
        self.lines += [f'if eval (({self.say(steps[way][1][0])}) == 0)', 'break', 'endif']
        self.block(way + 1, back, deep + 1)
        self.lines.append('loop')
        return out

    def text(self):
        me = ['rMe'] if self.context.anyone else []
        takes = me + [self.own(name) for name, _ in self.function.takes]
        self.block(0, len(self.function.steps))
        kinds = {self.names[w]: self.sort(self.kinds[w]) for w in self.names}
        head = [f'{kinds[n]} {n}' for n in self.names.values()] + [f'ref {n}' for n in (*me, *self.forms.values(), *self.scripts.values())]
        body = [f'let {name} := GetFormFromMod "{place[0]}" "{place[1]:06X}"' for place, name in self.forms.items()]
        body += [f'let {name} := CompileScript "{file}"' for file, name in self.scripts.items()]
        deep, lines = 1, []
        for line in body + self.lines:
            word = line.split(' ', 1)[0]
            deep -= word in ('endif', 'else', 'loop')
            lines.append('\t' * deep + line)
            deep += word in ('if', 'else', 'while')
        return '\n'.join([*head, 'begin function {' + ', '.join(takes) + '}', *lines, 'end', ''])


def kept(script, word):
    """The name of a value on its thing. It names the script that declares the value, so whoever reads it finds the same."""
    return f'{SAVED}_{plain(script)}_{plain(word)}'.lower()


def hangs(script):
    """The mark on a thing that says it carries a script."""
    return f'{SAVED}_is_{plain(script)}'.lower()


class Context:
    """One script on one thing: its own values, and what the others that it speaks of have become.

    ``place`` gives the plugin and number that a record of Fallout 4 has got in New Vegas, ``fill`` what stands in a place of the quest,
    ``names`` what a global or a value of a person is called. Without them only the count is meant, and everything is taken to be there.
    """

    def __init__(self, book, name, values=None, me=Thing(1), quest=Thing(1), title=None, place=None, fill=None, names=None, anyone=False):
        self.book, self.line = book, book.line(name)
        self.name, self.me, self.quest = title or ('Any_' if anyone else '') + plain(name), me, quest
        self.anyone, self.name_of_script, self.others, self.rings = anyone, name, set(), {}
        self.root = next((one.name for one in reversed(self.line) if one.name.lower() not in BROUGHT), name)       # a state and a clock belong to the whole line
        self.values = values
        self.place = place or (lambda form: ('X.esp', form & 0xffffff))
        self.fill = fill or (lambda alias: Thing(1))
        self.names = names
        self.family = book.family(name)
        self.found, self.changed, self.wanted = {}, set(), {}
        for script in reversed(self.line):
            for prop in script.properties.values():
                if prop.flags & AUTO:
                    self.found[prop.behind.lower()] = prop.type, 'property', prop.name.lower(), script.variables.get(prop.behind, ('', None))[1], script.name
            for word, (kind, first) in script.variables.items():
                self.found.setdefault(word.lower(), (kind, 'variable', word.lower(), first, script.name))
            for _, function in script.functions():
                for step, values_ in function.steps:
                    if into := written(step, values_):      # what a script writes to is no constant, however it was set in the editor
                        self.changed.add(into.word.lower())
                    if step == 'set' and values_[1] == Name('self'):
                        self.changed.add(f'::{values_[0].word.lower()}_var')

    def kind(self, word):
        return self.found[word][0] if word in self.found else ''

    def kept(self, word):
        return kept(self.root, word)

    def find(self, word):
        if word not in self.found:
            raise Refused('unknown names', word)
        kind, sort, name, first, script = self.found[word]
        if word in self.changed or self.anyone and sort == 'property':
            return 'kept', kept(script, word)
        value = [] if first is None and kind.endswith('[]') else first
        if sort == 'property' and self.values is not None and name in self.values:
            value = self.values[name]
        elif sort == 'property' and self.values is None and kind.lower() not in SIMPLE:
            value = [] if kind.endswith('[]') else Thing(1)
        return 'constant', value

    def called(self, word):
        """The name of a global or of a value of a person."""
        kind, what = self.find(word)
        if self.names is None:                      # a property is nearly always named after what it holds
            return self.book.stand_in if self.book.stand_in and self.kind(word).lower() == 'globalvariable' else self.found[word][2]
        return self.names(what.form) if kind == 'constant' and isinstance(what, Thing) else None

    def behind(self, name):
        for script in self.line:
            for prop in script.properties.values():
                if prop.name.lower() == name.lower():
                    if prop.flags & AUTO:
                        return prop.behind
                    raise Refused('worked-out properties', name)
        raise Refused('unknown names', name)

    def filled(self, thing):
        return self.fill(thing)

    def states(self):
        names = sorted({s.lower() for script in self.line for s in script.states} - {''})
        return ['', *names]

    def state(self, value):
        """A number for a state, the same in every script of the line. 0 is what nobody has set yet: the one that it begins in."""
        if isinstance(value, Name) or value.lower() not in self.states():
            raise Refused('unknown names', 'a state')
        return 1 + (zlib.crc32(value.lower().encode()) & 0xffff) if value else 1

    def own(self, script, word):
        """A function that this script or an older one brings itself: (script, state, name). None: the game brings it."""
        for one in self.line:
            for state, functions in one.states.items():
                if word in functions and not functions[word].flags & NATIVE and one.name.lower() not in ('quest', 'objectreference', 'actor', 'referencealias', 'form', 'scriptobject', 'alias'):
                    return one, None, word
        return None

    def library(self, where, word):
        """A function that belongs to no thing, out of another script."""
        script = self.book(where)
        function = script and script.states.get('', {}).get(word)
        if not function or function.flags & NATIVE:
            return None
        return script, 'helper', word

    def fixed(self, made, sure):
        """The version of a function for what is certain at this call. A function that depends on the state of its script has only one version."""
        script, state, word = made
        if state != 'helper' and (self.anyone or state is not None or not sure or any(word in f for one in self.line for s, f in one.states.items() if s)):
            return made
        tag = zlib.crc32(repr(sorted(sure.items())).encode()) & 0xffff if sure else 0
        fresh = script, f'helper{tag:04x}' if state == 'helper' else f'sure{tag:04x}', word
        self.wanted[self.file(fresh)] = fresh, sure
        return fresh

    def certain(self, word):
        """What a value of the script itself is on this thing, if nothing ever changes it."""
        if self.values is None or word not in self.found or word in self.changed or self.anyone and self.found[word][1] == 'property':
            return UNKNOWN
        return self.find(word)[1]

    def parent(self, script, word):
        at = self.line.index(script)
        for one in self.line[at + 1:]:
            if word.lower() in one.states.get('', {}):
                return one, '', word.lower()
        raise Refused('no such order in New Vegas', f'parent.{word}')

    def file(self, made):
        script, state, word = made
        if state and state.startswith('helper'):
            return f'FCBoston/Helper_{plain(script.name)}_{plain(word)}_{state[6:]}.txt'
        return f'FCBoston/{self.name}_{plain(word)}' + ('' if state is None else f'_{self.line.index(script)}_{plain(state)}') + '.txt'



def written_out(context):
    """Everything that a script does on its thing, before it is known whether all that it needs is there."""
    made, needs, everywhere, owners, wanted = Made(context.name), {}, {}, {}, {}

    def write(script, state, word, function, whose, sure=None):
        file, title = whose.file((script, state, word)), f'{script.name}.{state}.{function.name}'
        owners[file] = title
        try:
            writer = Writer(script, settled(function, sure or {}, whose.certain), whose)
            text = writer.text()
        except Refused as why:
            made.refused[title] = why
            return
        made.files[file], needs[file] = text, set(writer.scripts)
        wanted.update({name: (*want, whose) for name, want in whose.wanted.items()})
        context.others |= whose.others
        for name, (ring, some) in whose.rings.items():
            made.files[name], needs[name] = ring, some

    for script in context.line:
        if script.name.lower() in BROUGHT:
            break
        for state, functions in script.states.items():
            for word, function in functions.items():
                if function.flags & NATIVE or word in ('getstate', 'gotostate'):
                    continue
                write(script, state, word, function, context)
                everywhere.setdefault(word, {}).setdefault(state.lower(), (script, state, word, function))
    done = set()
    while todo := [name for name in wanted if name not in done]:
        for name in todo:
            done.add(name)
            (script, state, word), sure, whose = wanted[name]
            if state.startswith('helper'):
                whose = Context(context.book, script.name, {}, place=context.place, fill=context.fill, names=context.names)
            write(script, state, word, next(f[word] for f in script.states.values() if word in f), whose, sure)
    for word, states in everywhere.items():
        file = context.file((None, None, word))
        try:
            made.files[file], needs[file] = first(context, word, states)
        except Refused:                             # a list of structs among what it takes: its own functions say so
            continue
        if word in EVENTS:
            made.events[word] = file
    return made, needs, owners


def given(context):
    """Lays down on the thing, once in a game, which scripts it carries and what their values begin with."""
    writer, done = Writer(None, Function('given', 'none', 0, [], [], []), context), kept(context.root, 'given')
    me = writer.me()
    writer.lines += [f'if eval (AuxVarGetFlt "{done}" 0 {me})', 'return', 'endif', f'AuxVarSetFlt "{done}" 1 0 {me}']
    for script in context.line:
        if script.name.lower() not in BROUGHT:
            writer.remember(hangs(script.name), 'int', me, '1')
    if context.quest.form:
        writer.remember(context.kept('quest'), 'ref', me, writer.form(context.quest))
    for word, (kind, sort, name, value, script) in context.found.items():
        if sort == 'property' and name in (context.values or {}):
            value = context.values[name]
        if value in (None, 0, '', False) or isinstance(value, (list, dict)):
            continue
        try:
            writer.remember(kept(script, word), writer.sort(kind), me, writer.constant(value))
        except Refused:                             # the thing did not come along, and a script that asks for it finds nothing
            continue
    return writer.text()


def translate_all(contexts):
    """Scripts with all others that they speak to. A function that needs a refused one is refused with it."""
    raw, ahead = {}, list(contexts)
    while ahead:
        context = ahead.pop()
        if context.name not in raw:
            raw[context.name] = written_out(context)
            ahead += [other for other, _ in context.others]
    files, needs, owners, users, lost = {}, {}, {}, {}, []
    for made, some, whose in raw.values():
        files.update(made.files)
        needs.update(some)
        owners.update({file: (made, title) for file, title in whose.items()})
    for file, some in needs.items():
        for other in some:
            users.setdefault(other, []).append(file)
        if missing := [other for other in some if other not in files]:
            lost.append((file, missing[0]))
    while lost:
        file, missing = lost.pop()
        if files.pop(file, None) is None:
            continue
        if file in owners:
            made, title = owners[file]
            made.refused[title] = Refused('needs a refused function', owners[missing][1] if missing in owners else missing.split('/')[-1])
        lost += [(user, file) for user in users.get(file, ())]
    for made, _, _ in raw.values():
        made.files = {file: text for file, text in made.files.items() if file in files}
        made.events = {word: file for word, file in made.events.items() if file in files}
    shared = {name: made for name, (made, _, _) in raw.items()}
    for context in contexts:
        ahead, mine = list(shared[context.name].files), shared[context.name].files
        while ahead:
            for other in needs.get(ahead.pop(), ()):
                if other not in mine:
                    mine[other] = files[other]
                    ahead.append(other)
    return [shared[context.name] for context in contexts]


def translate(context):
    return translate_all([context])[0]


def first(context, word, states):
    """What the outside calls: it asks for the state that the script is in and hands on to the function of that state."""
    takes = next(iter(states.values()))[3].takes
    kinds = [Writer(None, next(iter(states.values()))[3], context).sort(kind) for _, kind in takes]
    me = ['rMe'] if context.anyone else []
    names = [f'{ {"ref": "r", "array_var": "a", "string_var": "s"}.get(k, "f")}Given{i}' for i, k in enumerate(kinds)]
    order = sorted(states.items(), key=lambda row: row[0] == '')
    files = [context.file(row[:3]) for _, row in order]
    lines = [*(f'ref {n}' for n in me), *(f'{k} {n}' for k, n in zip(kinds, names)), *(f'ref rCode{i}' for i in range(len(files))), 'int iState',
             f'begin function {{{", ".join([*me, *names])}}}', *(f'\tlet rCode{i} := CompileScript "{file}"' for i, file in enumerate(files))]
    calls = [f'SetFunctionValue ({" ".join(["Call", f"rCode{i}", *me, *names])})' for i in range(len(files))]
    if len(order) == 1 and order[0][0] == '':
        return '\n'.join([*lines, '\t' + calls[0], 'end', '']), set(files)
    begins = context.line[0].begins
    begin = context.state(begins) if begins else 0
    whose = 'rMe' if context.anyone else 'rOwn'
    if not context.anyone:
        lines = ['ref rOwn', *lines, *Writer(None, next(iter(states.values()))[3], context).whoever('rOwn')]
    lines += [f'\tlet iState := AuxVarGetFlt "{context.kept("state")}" 0 {whose}']
    for k, (state, _) in enumerate(order):
        if state == '':
            lines += ['\telse', '\t\t' + calls[k]]
        else:
            number = context.state(state)
            lines += [f'\t{"elseif" if k else "if"} eval (iState == {number}{" || iState == 0" if number == begin else ""})', '\t\t' + calls[k]]
    return '\n'.join([*lines, '\tendif', 'end', '']), set(files)
