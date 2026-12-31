"""Does a death in the old lands change the same things in New Vegas as in the old game?

It makes up what the world remembers at the moment somebody dies, runs the old script's way through it and the converted
scripts, and compares every number afterwards. It needs the owner's Fallout 1 and 2 and neither New Vegas nor a build.
"""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import intcode, owned
from worlds.classic.deaths import DUDE, SETS, Deaths
from worlds.classic.people import THINGS
from worlds.classic.source import EXPORT
from worlds.classic.speech import MOST, TITLES, Speech

WORLDS, SEED = 60, 7
NAME = re.compile(r'\b(TEST\w+|GameDaysPassed|fNew\d+)\b')


class Unknown(Exception):
    """Something New Vegas cannot answer, so there is nothing to compare."""


class Memory(dict):
    """What the world remembers. Whatever nobody has touched yet stands at nothing."""

    def __missing__(self, name):
        return 0


def standing(campaign):
    """Everybody's script, with the first map it stands on."""
    first = {}
    for path in sorted((EXPORT / campaign / 'maps').glob('*.json')):
        if path.stem == 'sites':
            continue
        stem = path.stem.rsplit('-', 1)[0]
        scripts = owned.scripts(campaign, stem)
        for thing in json.loads(path.read_text(encoding='utf8'))['objects']:
            script = scripts.get(thing['script'])
            if thing['type'] == 1 and script and intcode.program(campaign, script):
                first.setdefault(script, stem)
    return first


def worked_out(text, memory):
    """What a sum or a question of a New Vegas script comes to."""
    text = text.replace('&&', ' and ').replace('||', ' or ').replace('/', '//')
    return int(eval(NAME.sub(lambda name: f'memory[{name[0]!r}]', text), {}, {'memory': memory, 'rKiller': memory['killer'], 'player': 1}))


def run(text, memory, scripts):
    """Runs one converted script on what the world remembers."""
    blocks = []                                             # for each open question: is this part running, was one of its parts taken
    for line in map(str.strip, text.split('\n')):
        word = line.split(' ')[0]
        outer = all(running for running, _ in blocks[:-1])
        if word == 'if':
            yes = all(running for running, _ in blocks) and bool(worked_out(line[len('if eval '):], memory))
            blocks.append((yes, yes))
        elif word == 'elseif':
            taken = blocks[-1][1]
            yes = outer and not taken and bool(worked_out(line[len('elseif eval '):], memory))
            blocks[-1] = yes, taken or yes
        elif word == 'else':
            blocks[-1] = not blocks[-1][1], True
        elif word == 'endif':
            blocks.pop()
        elif not all(running for running, _ in blocks):
            continue
        elif word == 'Call':
            call = re.fullmatch(r'Call \(CompileScript "FCWorlds/TEST(Death\d+)\.txt"\) rDead rKiller', line)
            if not call:
                raise ValueError(f'Unknown death callback: {line}')
            run(scripts[call[1]], memory, scripts)
        elif line.startswith('let fNew'):
            name, value = line[4:].split(' := ')
            memory[name] = worked_out(value, memory)
        elif word == 'set':
            name, value = line[4:].split(' to ')
            memory[name] = worked_out(value, memory)
    assert not blocks


def old_value(deaths, what, memory):
    """The same number as the old script works it out."""
    if what == DUDE:
        return memory['killer']
    if isinstance(what, (int, float)):
        return what
    if what[0] == 'not':
        return int(not old_value(deaths, what[1], memory))
    if what[0] == '&' and isinstance(what[1], tuple) and what[1][0] == 'global_var' and isinstance(what[2], int):
        # In the plugin this flag lives in a separate global. Read it without asking the translator.
        return memory[f'{deaths.s.key}G{what[1][1]}_{what[2]}']
    if what[0] in intcode.DO and len(what) == 3:
        a, b = (old_value(deaths, part, memory) for part in what[1:])
        return intcode.DO[what[0]](a, b)
    text = deaths.value(what)
    if text is None:
        raise Unknown(what)
    return worked_out(text, memory)


def compare(deaths, script, where):
    """How many made-up worlds one death was compared in."""
    texts = [deaths.script(ways) for ways in deaths.parts(script, where)]
    speech = deaths.s
    if not any(texts):
        return 0
    by_name = {name: text for text, name in deaths.texts.items()}
    enter = intcode.way_in(speech.program, 'destroy_p_proc')
    ways = intcode.paths(speech.program, *enter, settled=deaths.settled, most=MOST)
    compared = 0
    for _ in range(WORLDS):
        memory = Memory({name: random.choice((0, 0, 1, 1, 2, 3, 5, 12, 13, 26, 40)) for name in speech.vars})
        memory.update(killer=random.randint(0, 1), GameDaysPassed=random.randint(0, 400))
        after = Memory(memory)
        try:
            way = next(w for w in ways if all(bool(old_value(deaths, e, memory)) == yes for e, yes in w.when))
            expected = {}
            for step in way.then:
                if step[0] not in SETS or step[1] in TITLES and speech.campaign == 'fallout-2':
                    continue
                if isinstance(step[2], tuple) and step[2][0] in '|&':
                    on = step[2][0] == '|'
                    flag = step[2][2] if on else ~step[2][2]
                    expected[deaths.name(speech.var(f'G{step[1]}_{flag}'))] = int(on)
                    continue
                expected[deaths.name(speech.memory((step[0][4:], step[1])))] = old_value(deaths, step[2], memory)
        except (Unknown, StopIteration):
            continue
        for text in filter(None, texts):
            run(by_name[text], after, by_name)
        for name, value in expected.items():
            if after[name] != value:
                raise SystemExit(f'{speech.campaign} {script}: {name} is {after[name]} and should be {value}')
        changed = {name for name in memory if after[name] != memory[name]}
        if changed - set(expected):
            raise SystemExit(f'{speech.campaign} {script}: also changed {changed - set(expected)}')
        compared += 1
    return compared


def depth(text):
    return max(len(line) - len(line.lstrip()) for line in text.split('\n'))


def main():
    random.seed(SEED)
    for campaign in sys.argv[1:] or ('fallout-1', 'fallout-2'):   # name one to run both side by side
        speech = Speech(campaign, 'TEST', 0x5000000, {thing: 0x1000 for thing in THINGS.values()}, THINGS)
        deaths, compared, people = Deaths(speech), 0, 0
        for script, where in standing(campaign).items():
            try:
                same = compare(deaths, script, where)
            except intcode.TooMany:
                deaths.skipped.append(script)
                continue
            compared += same
            people += bool(same)
        if people < 100:
            raise SystemExit(f'{campaign}: only {people} deaths could be compared')
        if deaths.skipped or any(len(text) > 24000 for text in deaths.texts):
            raise SystemExit(f'{campaign}: too branched {deaths.skipped}, longest {max(map(len, deaths.texts))}')
        print(campaign, people, 'deaths,', compared, 'made-up worlds,', len(deaths.texts), 'scripts, too branched:', deaths.skipped,
              'longest', max(map(len, deaths.texts)), 'deepest', max(map(depth, deaths.texts)))


if __name__ == '__main__':
    main()
