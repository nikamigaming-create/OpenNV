"""Counts over every script of the player's own Fallout 4 what the translator can take and what it cannot, and why.

python -m worlds.boston.count [numbers.json] [--write folder]

With a folder it also writes a random part of the scripts that were taken, for New Vegas's own compiler to judge (compile.cmd).
"""
import argparse
import json
import random
from collections import Counter
from pathlib import Path

from . import pex
from .owned import Files
from .translate import Book, Context, Refused, translate_all

SAMPLE = 4000                                        # all at once are more than a 32-bit game can hold


def kind(name):
    parts = name.split('\\')
    if 'fragments' in parts:
        return 'fragments of ' + parts[parts.index('fragments') + 1]
    return 'default scripts' if parts[-1].startswith('default') else 'other scripts'


def count(names, book, folder=None):
    told, contexts, refused, texts = {}, [], {}, {}
    for name in names:
        try:
            contexts.append((name, Context(book, name)))
        except Refused as why:
            refused[name] = why
    for (name, _), made in zip(contexts, translate_all([c for _, c in contexts])):
        refused[name] = made.refused
        texts.update(made.files)
    for file in random.Random(1).sample(sorted(texts), min(SAMPLE, len(texts))) if folder else ():
        path = folder / 'NVSE/user_defined_functions' / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(texts[file], 'cp1252', 'replace')
    for name in names:
        rows = told.setdefault(kind(name), dict(scripts=0, whole=0, functions=0, taken=0, reasons=Counter(), whats=Counter(), waits=0, states=0))
        script, some = book(name), refused[name]
        own = [(s, f) for s, f in script.functions() if f.steps and f.name.lower() not in ('getstate', 'gotostate')]
        if not own:
            continue
        bad = [some] * len(own) if isinstance(some, Refused) else [some[key] for s, f in own if (key := f'{script.name}.{s}.{f.name}') in some]
        rows['scripts'] += 1
        rows['whole'] += not bad
        rows['functions'] += len(own)
        rows['taken'] += len(own) - len(bad)
        rows['states'] += len(script.states) > 1
        rows['reasons'].update(why.kind for why in bad)
        rows['whats'].update(f'{why.kind}: {why.what}' for why in bad)
    return told


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('numbers', nargs='?', type=Path)
    parser.add_argument('--write', type=Path)
    asked = parser.parse_args()
    files = Files()
    names = [n.removeprefix('scripts\\').removesuffix('.pex') for n in files.names if n.startswith('scripts\\') and n.endswith('.pex')]
    known = set(names)

    def fetch(name):
        name = name.replace(':', '\\')
        return pex.read(files.read(f'scripts\\{name}.pex')) if name in known else None

    book = Book(fetch)
    book.stand_in = asked.write and 'GameHour'
    told = count(names, book, asked.write)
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
    if asked.numbers:
        asked.numbers.write_text(json.dumps(dict(whole=whole, reasons=reasons, whats=whats.most_common(200), kinds=told), indent=1))


if __name__ == '__main__':
    main()
