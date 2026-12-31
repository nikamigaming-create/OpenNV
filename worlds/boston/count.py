"""Counts over every script of the player's own Fallout 4 what the translator can take and what it cannot, and why.

python -m worlds.boston.count [numbers.json]
"""
import json
import sys
from collections import Counter

from . import pex
from .owned import Files
from .translate import Book, Context, Refused, translate


def kind(name):
    parts = name.split('\\')
    if 'fragments' in parts:
        return 'fragments of ' + parts[parts.index('fragments') + 1]
    return 'default scripts' if parts[-1].startswith('default') else 'other scripts'


def count(names, book):
    told = {}
    for name in names:
        rows = told.setdefault(kind(name), dict(scripts=0, whole=0, functions=0, taken=0, reasons=Counter(), whats=Counter(), waits=0, states=0))
        script = book(name)
        own = [(s, f) for s, f in script.functions() if f.steps and f.name.lower() not in ('getstate', 'gotostate')]
        if not own:
            continue
        try:
            refused = translate(Context(book, name)).refused
        except Refused as why:
            refused = {f'{script.name}.{s}.{f.name}': why for s, f in own}
        bad = [refused[key] for s, f in own if (key := f'{script.name}.{s}.{f.name}') in refused]
        rows['scripts'] += 1
        rows['whole'] += not bad
        rows['functions'] += len(own)
        rows['taken'] += len(own) - len(bad)
        rows['states'] += len(script.states) > 1
        rows['reasons'].update(why.kind for why in bad)
        rows['whats'].update(f'{why.kind}: {why.what}' for why in bad)
    return told


def main():
    files = Files()
    names = [n.removeprefix('scripts\\').removesuffix('.pex') for n in files.names if n.startswith('scripts\\') and n.endswith('.pex')]
    known = set(names)

    def fetch(name):
        name = name.replace(':', '\\')
        return pex.read(files.read(f'scripts\\{name}.pex')) if name in known else None

    told = count(names, Book(fetch))
    whole = dict(scripts=0, whole=0, functions=0, taken=0, states=0)
    reasons, whats = Counter(), Counter()
    for title, rows in sorted(told.items(), key=lambda row: -row[1]['functions']):
        print(f'{title:28} {rows["whole"]:5} of {rows["scripts"]:5} scripts whole, {rows["taken"]:6} of {rows["functions"]:6} functions = {rows["taken"] / max(1, rows["functions"]):.0%}')
        for key in whole:
            whole[key] += rows[key]
        reasons.update(rows['reasons'])
        whats.update(rows['whats'])
    print(json.dumps(whole))
    print('\n'.join(f'{n:6} {why}' for why, n in reasons.most_common()))
    print('\n'.join(f'{n:6} {what}' for what, n in whats.most_common(45)))
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'w') as file:
            json.dump(dict(whole=whole, reasons=reasons, whats=whats.most_common(200), kinds=told), file, indent=1)


if __name__ == '__main__':
    main()
