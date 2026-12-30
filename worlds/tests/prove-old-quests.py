"""Can every quest of Fallout 1 and 2 be given and finished in the finished lands? Worked out without the game.

    python worlds/tests/prove-old-quests.py <folder of the builds or of the finished mods> [fallout-1|fallout-2]

One line for every entry of both original quest lists: whether something in the finished plugin can put it on the list
and cross it off, and if not, what is missing. For that the original scripts are asked who changes the quest's number,
through which event, and what has to be true before, and each of these is looked for in the plugin. ``no way`` means no
chance at all. ``yes`` only means that nothing stands in the way in the files: whether it plays is for the game to say.
"""
import json
import pickle
import re
import sys
from collections import Counter, defaultdict
from functools import cached_property
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'worlds/tests')]
from old_world_plugin import CARRIES, GLOBAL, HOLDS, Plugin, Reach
from worlds.classic import events, export, intcode, owned, quests
from worlds.classic.people import THINGS
from worlds.classic.source import EXPORT
from worlds.classic.speech import Speech
from worlds.classic.target import OWN
from worlds.classic.worlds import WORLDS as finished

WORLDS = ('fallout-1', 'fallout-2')
KINDS = {'G': 'set_global_var', 'M': 'set_map_var', 'L': 'set_local_var', 'S': 'set_script_var', 'X': 'set_extern'}
DEEP = 7                                            # how many things that have to come before are followed
MOST_PATHS = 1500
# Places in the lands that The Long Haul's trips lead to. Their numbers may never change.
MARKS = {'fallout-1': (0x57a104, 0x1100, 0x1101, 0x1102, 0x110d), 'fallout-2': (0x406011, 0x1100, 0x1101, 0x1102, 0x1116)}
# The quests that the original itself cannot finish: what is there, and what is missing. The table must agree.
UNFINISHED = {
    'fallout-1': {
        239: ('Jarvis lies poisoned in the village and is there to be healed', 'no script ever touches the entry'),
        240: ('the antidote itself', 'no script ever touches the entry'),
        144: ('Saul boxes in the casino and talks', 'no script ever touches the entry'),
        145: ('Trish works in the casino and talks', 'no script ever touches the entry'),
        100: ('the deathclaw lives in its cave and its death is noted', 'the entry is asked about, but nothing writes it'),
        140: ('ZAX switches the traps of the Glow off', 'he notes 1 at most, the list wants more'),
        135: ('Razor and her Blades', 'the entry is asked about by six people who stand nowhere, and nothing writes it'),
        127: ('the words of Romero and Julianna', 'neither of the two stands on any map'),
        129: ('the map of the Followers notes the end', 'the briefcase lies nowhere, and those who ask for it stand nowhere'),
        133: ('Talius gives the task', 'the spies he speaks of, Heather among them, stand on no map'),
        130: ('the words of Jason', 'he stands on no map, and no script ever touches the entry'),
        128: ('Caleb and the Regulators ask about it', 'nothing writes it'),
    },
    'fallout-2': {
        108: ('Karl and his home', 'no script ever touches the entry'),
        396: ('the power plant can be repaired', 'no script ever touches the entry'),
        370: ('Myron gives the task and notes his part of it', 'he notes 3 at most, the list wants 4'),
        542: ('Eric gives the task', 'the console that ends it, and his neighbour Brian, stand on no map'),
    },
}
NOTHING, CIRCLE = frozenset(), frozenset({'goes in a circle'})
NOWHERE = frozenset({'the original never gives the thing it needs'})
NEVER, UNPLACED = frozenset({'no original script does it'}), frozenset({'the original has nobody for it on any map'})


class World:
    """One old game beside the land made from it."""
    def __init__(self, campaign, folder):
        self.campaign, self.plugin = campaign, Plugin(folder)
        self.reach, self.places = Reach(self.plugin), events.places(campaign)
        self.asked, self.asking, self.kept, self.busy = {}, set(), {}, set()
        self.items = {k//100: v for k, v in owned.messages(campaign, 'game\\pro_item.msg').items() if k % 100 == 0}

    @cached_property
    def floors(self):
        """The floors that are in the plugin, each with the scripts that stand there."""
        names, found = self.plugin.names.values(), {}
        rooms = {tuple(m.groups()) for n in names if (m := re.fullmatch(self.plugin.key + r'(\w+)L(\d)', n))}
        lands = {m[1] for n in names if (m := re.match(self.plugin.key + r'_(\w+)_\d+(?:_|$)', n))}
        for file in (EXPORT/self.campaign/'maps').glob('*-?.json'):
            stem, level = file.stem.rsplit('-', 1)
            said = json.loads(file.read_text(encoding='utf8'))
            if (stem, level) in rooms or said['outdoors'] and stem in lands:
                run = owned.scripts(self.campaign, stem)
                found[stem, int(level)] = {run[o['script']] for o in said['objects'] if o['script'] in run}
        return found

    @cached_property
    def writers(self):
        """Who changes what: {(sort of variable, whose, number): deeds}."""
        found = defaultdict(set)
        for script in self.places:
            for deed in events.deeds(self.campaign, script):
                kind = next((k for k, step in KINDS.items() if step == deed.what[0]), None)
                if kind:
                    whose = script if kind in 'LS' else ''
                    found[kind, whose, deed.what[1]].add(deed)
        return found

    @cached_property
    def speech(self):
        kept = pickle.loads((EXPORT/self.campaign/'talk.pickle').read_bytes())
        return Speech(self.campaign, self.plugin.key, OWN, kept['items'], THINGS)

    def variable(self, form):
        """A variable of the plugin as (sort, whose, number) in the old game, or nothing."""
        m = re.fullmatch(self.plugin.key + r'(G|M_\w+_|L_\w+_|S_\w+_|X_)(\w+?)(?:_(\d+))?', self.plugin.names.get(form, ''))
        if not m:
            return None
        sort, whose = m[1][0], m[1][2:-1]
        return sort, whose if sort in 'LSM' else '', int(m[2]) if m[2].isdigit() and sort != 'X' else m[2]

    # ---- what is missing
    def lacks(self, old, sign, wanted):
        """The fewest things without which a variable cannot get there. Nothing when it can."""
        name = self.plugin.key + {'G': f'G{old[2]}', 'X': f'X_{old[2]}'}.get(old[0], f'{old[0]}_{old[1]}_{old[2]}')
        form = self.plugin.numbers.get(name)
        if form and self.reach.comes_to(form, sign, wanted) is not None:
            return NOTHING
        key = old, sign, wanted
        if key in self.asked:
            return self.asked[key]
        if key in self.asking or len(self.asking) > DEEP:
            return CIRCLE
        self.asking.add(key)
        ways = [self.way_lacks(deed, form, sign, wanted) for deed in self.ways(old, sign, wanted)]
        self.asking.discard(key)
        ways = [w for w in ways if w != CIRCLE] or ways
        found = min(ways, key=lambda w: (len(w), sorted(w)), default=frozenset({f'nothing sets {name[4:]}'}) if self.asking else self.never(old, sign, wanted))
        if not self.asking:
            self.asked[key] = found
        return found

    def ways(self, old, sign, wanted):
        """The original deeds that bring a variable there."""
        sort, whose, number = old
        found = self.writers.get((sort, '' if sort == 'M' else whose, number), ())
        if sort == 'M':
            found = [d for d in found if any(stem == whose for stem, _ in self.places[d.script])]
        found = sorted((d for d in found if not isinstance(d.what[2], (int, float)) or HOLDS[sign](d.what[2], wanted)), key=str)
        return [d for d in found if d.what[2] == wanted] or found

    def never(self, old, sign, wanted):
        """Whether the original has a script for it at all. Some were written for people who were never put on a map."""
        for script in dict.fromkeys(owned.programs(self.campaign)):
            if script not in self.places and any(d.what[:2] == (KINDS[old[0]], old[2]) and (not isinstance(d.what[2], int) or HOLDS[sign](d.what[2], wanted)) for d in events.deeds(self.campaign, script)):
                return UNPLACED
        return NEVER

    @cached_property
    def operators_by_form(self):
        """Only writers of this variable can pass brings(). Keep original order."""
        found = defaultdict(list)
        for operator in self.plugin.operators:
            for form in dict.fromkeys(key for key, _ in operator.sets):
                found[form].append(operator)
        return found

    def way_lacks(self, deed, form, sign, wanted):
        """What one original way lacks."""
        here = [floor for floor, scripts in self.floors.items() if deed.script in scripts or any(stem == floor[0] and kind in (events.MAP, events.MADE) for stem, kind in self.places[deed.script])]
        if not here:
            return frozenset({f'floor {self.home(deed.script)}'})
        if deed.event not in ('talk', 'destroy'):
            return self.event_lacks(deed, form, sign, wanted)
        who = self.plugin.speakers(deed.script)
        if not who & set(self.reach.people):
            return frozenset({f'nobody there: {deed.script}'})
        made = [one for one in self.operators_by_form.get(form, ())
                if (who.intersection(one.who) or self.followed(one, deed)) and self.brings(one, form, sign, wanted)]
        if not made:
            return self.never_written(deed)
        return min((self.operator_lacks(one) for one in made), key=lambda w: (len(w), sorted(w)))

    def brings(self, one, form, sign, wanted):
        """Whether something that can happen sets a variable to what is wanted."""
        return any(f == form and ((v := self.reach.sum(e)) is None or any(HOLDS[sign](x, wanted) for x in v)) for f, e in one.sets)

    def followed(self, one, deed):
        """Whether something happens in a script made from the old one that a deed belongs to."""
        return isinstance(one.after, tuple) and one.after[1].startswith(f'On_{deed.script}_')

    def event_lacks(self, deed, form, sign, wanted):
        """What an event of a thing, a person or a map lacks."""
        made = [self.operator_lacks(one) for one in self.operators_by_form.get(form, ())
                if self.followed(one, deed) and self.brings(one, form, sign, wanted)]
        return min(made, key=lambda w: (len(w), sorted(w)), default=frozenset({f'event {deed.event}: {deed.script}'}))

    def home(self, script):
        """The map that somebody stands on."""
        return ' or '.join(sorted({stem for stem, _ in self.places[script]})[:2])

    def operator_lacks(self, one):
        """What keeps something that is in the plugin from ever happening."""
        if id(one) in self.kept:
            return self.kept[id(one)]
        if id(one) in self.busy:
            return CIRCLE
        self.busy.add(id(one))
        out = set()
        for some in one.asks:
            if not any(self.reach.holds(a) for a in some):
                out |= min((self.ask_lacks(a) for a in some), key=len)
        if one.where is not None and one.where not in self.reach.near:
            out.add('a place that nothing leads to')
        if one.after is not None and one.after not in self.reach.topics:
            before = [w for o in self.offering[one.after] if (w := self.operator_lacks(o)) != CIRCLE]
            out |= min(before, key=lambda w: (len(w), sorted(w)), default=frozenset({'nobody offers the answer'}))
        self.busy.discard(id(one))
        self.kept[id(one)] = frozenset(out) or CIRCLE
        return self.kept[id(one)]

    @cached_property
    def offering(self):
        """Who offers each topic."""
        found = defaultdict(list)
        for one in self.plugin.operators:
            for topic in one.offers:
                found[topic].append(one)
        return found

    def ask_lacks(self, ask):
        fn, form, sign, wanted = ask
        if fn == CARRIES:
            number = next((old for old, (own, *_) in self.speech.own_items.items() if own == form), None)
            if number is not None and not export.left(self.campaign) and number not in self.found:
                return NOWHERE
            return frozenset({f'item {self.plugin.titles.get(form) or self.plugin.names.get(form, hex(form))}'})
        old = self.variable(form)
        if fn != GLOBAL or not old or isinstance(wanted, tuple):
            return frozenset({f'question about {self.plugin.names.get(form, form)}'})
        return self.lacks(old, sign, wanted)

    @cached_property
    def found(self):
        """The old number of everything that lies on a map, that somebody has, or that a script makes."""
        out = {deed.what[1] for script in self.places for deed in events.deeds(self.campaign, script) if deed.what[0] == 'create_object'}
        for script in self.places:
            for deed in events.deeds(self.campaign, script):
                out |= {step[1] for step in deed.what if isinstance(step, tuple) and step[0] == 'create_object'}
        todo = [o for file in (EXPORT/self.campaign/'maps').glob('*-?.json') for o in json.loads(file.read_text(encoding='utf8'))['objects']]
        while todo:
            one = todo.pop()
            out.add(one['pid'])
            todo += one.get('inventory') or ()
        return out

    def never_written(self, deed):
        """Why the builder left out what somebody would do."""
        if deed.event == 'destroy':
            return frozenset({f'death of {deed.script} not carried over'})
        speech, program = self.speech, intcode.program(self.campaign, deed.script)
        speech.enter(deed.script, sorted(self.places[deed.script])[0][0])
        came = events.reached(program, 'talk')
        at, goal = program.index[deed.step.lower()], lambda then: any(t[:2] == deed.what[:2] and t[2] == deed.what[2] for t in then)
        while at is not None:
            try:
                paths = intcode.paths(program, program.procs[at][0], inline=lambda name: False, most=MOST_PATHS)
            except (intcode.TooMany, ValueError, IndexError):
                return frozenset({f'too branched: {deed.script}'})
            blocked = [frozenset(self.about(e) for e, yes in p.when if speech.clauses(e, yes) is False) for p in paths if goal(p.then)]
            if blocked and min(blocked, key=len):
                return min(blocked, key=lambda b: (len(b), sorted(b)))
            child, at = at, came.get(at)
            goal = lambda then, name=program.procs[child][0].lower(), n=child: any(
                t[0] == 'call' and t[1].lower() == name or t[0] in events.WORDS and n in t[1:] or t[0] in events.WORDS and any(isinstance(x, tuple) and str(x[-1]).lower() == name for x in t[1:]) for t in then)
        return frozenset({f'words left out: {deed.script}'})

    def about(self, e):
        """What a question is about that New Vegas has no answer to."""
        text = intcode.show(e)
        item = re.search(r'carrie[sd](?:_obj)?\(\w+, (\d+)', text)
        if item:
            return f'item {self.items.get(int(item[1]), item[1])}'
        if isinstance(e, tuple) and e[0] in ('==', '!=') and isinstance(e[1], tuple) and e[1][0] in HOLDS:
            return 'question that compares a comparison'
        return 'question ' + re.sub(r'\(.*', '', text.strip('('))

    # ---- the table
    def mark(self, variable, wanted):
        """The number a step of a quest stands at. More than that may mean that it went wrong, so it only counts where the
        original has no way to exactly this number."""
        start = owned.beginnings(self.campaign)[variable]
        exact = start == wanted or any(d.what[2] == wanted for d in self.writers.get(('G', '', variable), ()))
        return ('==' if exact else '>='), wanted

    def table(self):
        for town, rows in quests.tasks(self.campaign).items():
            for title, variable, shown, done in rows:
                given, finished = (self.lacks(('G', '', variable), *self.mark(variable, n)) for n in (shown, done))
                yield town, title, variable, given, finished


def sort_of(cause):
    """The general cause behind one that names somebody."""
    return cause.split(':')[0] if cause.startswith(('event', 'nobody', 'too', 'words')) else cause.split()[0] if cause.startswith(('item', 'floor', 'question')) else 'death not carried over' if cause.startswith('death') else cause


def main():
    folder, wanted = Path(sys.argv[1]), [a for a in sys.argv[2:] if a in WORLDS] or WORLDS
    for campaign in wanted:
        fresh = folder/campaign/'Data'
        world = World(campaign, fresh if fresh.is_dir() else folder/finished[campaign][0])
        rows, causes, sorts = list(world.table()), Counter(), Counter()
        print(f'\n{campaign}: {len(rows)} quests, {len(world.floors)} floors in the land')
        gone = [f'{n:06X}' for n in MARKS[campaign] if n not in {form & 0xffffff for form, _, _, _ in world.plugin.placed}]
        print('places of the trips:', 'all there' if not gone else f'MISSING {gone}')
        for town, title, variable, given, done in rows:
            missing = given | done
            causes.update(missing)
            sorts.update({sort_of(c) for c in missing})
            print(f'{town:22.22} | {title:58.58} | G{variable:<4}| {"no" if given else "yes":3} | {"no" if done else "yes":3} | {"; ".join(sorted(missing))}')
        print(f'given {sum(not r[3] for r in rows)}, done {sum(not r[4] for r in rows)}, both {sum(not r[3] and not r[4] for r in rows)} of {len(rows)}')
        never = UNFINISHED[campaign]
        print(f'not finished in the original: {len(never)}')
        for town, title, variable, *_ in rows:
            if variable in never:
                print(f'  {title} There is: {never[variable][0]}. Missing: {never[variable][1]}.')
        print('listed as unfinished, but it can be done:', sorted(r[2] for r in rows if r[2] in never and not r[4]))
        print('left for us:', sorted(r[2] for r in rows if r[2] not in never and r[3] | r[4]))
        print('causes by sort:', dict(sorts.most_common()))
        print('single causes:', dict(causes.most_common(25)))


if __name__ == '__main__':
    main()
