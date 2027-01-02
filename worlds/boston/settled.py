"""Counts which quests of the player's own Fallout 4 touch its settlements, and in which stages. Those are the steps to leave out.

python -m worlds.boston.settled

It reads what a quest's stages do. What hangs on a quest's people and things, and what it only asks for, is not counted.
"""
from . import attached, pex
from .owned import Files, Master, text


def workshop(name):
    """All of Fallout 4's scripts for settlements begin with this word."""
    return name.lower().startswith('workshop')


def words(values):
    for value in values:
        if isinstance(value, (list, tuple)):
            yield from words(value)
        elif isinstance(value, pex.Name):
            yield value.word.lower()


def touches(script, function):
    """Whether a function uses anything whose kind is one of the settlements' scripts."""
    kinds = [(name, kind) for name, (kind, _) in script.variables.items()] + [(p.name, p.type) for p in script.properties.values()]
    theirs = {name.lower() for name, kind in (*kinds, *function.takes, *function.locals) if workshop(kind)}
    return any(word in theirs or workshop(word) for _, values in function.steps for word in words(values))


def stages(script, fragments):
    """(all stages that do something, those that touch settlements)"""
    functions = {f.name.lower(): f for _, f in script.functions()}
    does = [(stage, functions[name.lower()]) for (stage, _), name in fragments.items() if name.lower() in functions]
    return len(does), [stage for stage, function in does if touches(script, function)]


def main():
    files = Files()
    quests = []
    for record in Master(files.folder / 'Fallout4.esm').rows((b'QUST',), (b'QUST',)):
        rows = record.fields()
        said = dict(rows)
        if b'FULL' not in said or b'QOBJ' not in said:                  # no name or no goal: the player never sees it
            continue
        name, every, some = text(said.get(b'EDID', b'')), 0, []
        script = attached.read(said[b'VMAD'], True) if b'VMAD' in said else None
        path = script and script.script and script.script.name and 'scripts\\' + script.script.name.lower().replace(':', '\\') + '.pex'
        if path and path in files:
            every, some = stages(pex.read(files.read(path)), script.fragments)
        quests.append((name, every, some))
    touched = [q for q in quests if q[2]]
    print(f'{len(touched)} of {len(quests)} quests touch settlements, in {sum(len(q[2]) for q in touched)} of {sum(q[1] for q in quests)} stages')
    for name, every, some in sorted(touched):
        print(f'{name:32} {len(some):3} of {every:3}:', *sorted(set(some)))


if __name__ == '__main__':
    main()
