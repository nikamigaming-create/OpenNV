"""The standing inspector. python -B worlds/inspector/go.py <what> <land> ...

Use check.py --help for a standalone ray check with temporary output and an explicit test copy.

rays <land>                       reads the plugin, sends out all rays, and writes down what they found
pictures <land+land> <minutes> [squares]   takes the pictures in New Vegas, of what has changed if no squares are named; go.sh starts it when it is our turn
good <land> <squares>             somebody looked at them and found nothing
review <land> <square> <subject> <reviewer> <observation>   one of nine independent reviews
fault <land> <square> <1 to 9> <what> [view] [four parts of one]    somebody looked and found this
ray <land> <number> <0 to 9> [what]   the rays are right about this one, and how bad it is; 0: they are not, and why
list <land>                       what goes to the builder
page <land>                       writes the page
For a private review replace <land> with --view-slot <name> in good, fault, ray, list or page.
"""
import json
import sys
from pathlib import Path

import survey
from lands import LANDS
from notes import Notes

FOLDER = Path(__file__).resolve().parents[2] / 'local/inspector'


def _plan(folder):
    return json.loads((folder / 'plan.json').read_text())


def changed(folder):
    """Squares that have no pictures yet, or are no longer what the pictures show."""
    notes = Notes(folder)
    return [name for name in notes.plan['squares'] if not notes.current(name)]


def main(what, name, *rest):
    if name == '--view-slot':
        from private_views import slot
        if not rest or what not in ('good', 'fault', 'ray', 'list', 'page'):
            raise SystemExit(__doc__)
        folder = slot(rest[0])
        rest = rest[1:]
        if what == 'page':
            print(Notes(folder).page(private=True))
            return
    elif what == 'pictures':
        import show                             # opens the way to the game, which nothing else needs
        minutes, *names = rest
        for one in name.split('+'):
            if _plan(FOLDER / one).get('build') != survey.build(LANDS[one]):
                survey.survey(LANDS[one], FOLDER / one)     # it was built anew while we waited for our turn
        wanted = [(LANDS[one], FOLDER / one, names or changed(FOLDER / one)) for one in name.split('+')]
        show.main([row for row in wanted if row[2]], float(minutes))
        return
    else:
        land, folder = LANDS[name], FOLDER / name
    if what == 'rays':
        plan = survey.survey(land, folder)
        print(f'{land.title}: {len(plan["squares"])} squares, {len(plan["faults"])} faults found by rays, {len(changed(folder))} squares to picture')
        for message in plan['warnings']:
            print(f'Warning: {message}')
    elif what in ('good', 'fault', 'ray', 'review'):
        notes = Notes(folder)
        getattr(notes, what)(*rest)
        notes.save()
    elif what in ('list', 'page'):
        print(getattr(Notes(folder), what)())
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(*sys.argv[1:])
