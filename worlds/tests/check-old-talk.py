"""Does the converter still follow every conversation of the built towns of Fallout 1 and 2?

It needs the maps that the builder has read from the owner's games, and neither New Vegas nor a build. A script counts as
followed when none of its steps had to be left out. Those that are still too branched are named here, so that the list can
only become shorter.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import intcode, owned
from worlds.classic.people import THINGS
from worlds.classic.source import EXPORT
from worlds.classic.speech import Speech

STILL_LOST = {
    'fallout-1': set(),
    'fallout-2': {'hcmarcus', 'scvortis', 'scbuster', 'fcdragon', 'fclopan'},
}
SECONDS = 240                                              # for both games together, on five processes
ITEMS = {thing: 0x1000+n for n, thing in enumerate(sorted(set(THINGS.values())))}


def talkers(campaign):
    """Every script with a conversation in it, with the first map it is used on."""
    found = {}
    for file in sorted((EXPORT/campaign/'maps').glob('*.json')):
        if file.stem == 'sites':
            continue
        stem = file.stem.rsplit('-', 1)[0]
        names = owned.scripts(campaign, stem)
        for thing in json.loads(file.read_text(encoding='utf8'))['objects']:
            script = names.get(thing['script'])
            if thing['type'] == 1 and script and script not in found:
                program = intcode.program(campaign, script)
                if program and intcode.way_in(program, 'talk_p_proc'):
                    found[script] = stem
    return found


def convert(campaign, stem, script):
    """The number of responses, and the steps that had to be left out."""
    speech = Speech(campaign, 'TEST', 0x5000000, ITEMS, THINGS)
    speech.talk(script, stem)
    return speech.count['responses'], [what for what in speech.lost if what.startswith('skipped')]


def main():
    gizmo = Speech('fallout-1', 'TEST', 0x5000000, ITEMS, THINGS)
    gizmo.talk('gizmo', 'junkcsno')
    if gizmo.vars['TESTL_gizmo_7'][1] != 1000:
        raise SystemExit("Gizmo's reward does not start at what his script says")
    wrong = []
    with Pool(5) as pool:
        waiting = [(campaign, script, pool.apply_async(convert, (campaign, stem, script)))
                   for campaign in STILL_LOST for script, stem in talkers(campaign).items()]
        for campaign, script, answer in waiting:
            responses, skipped = answer.get(SECONDS)
            if bool(skipped) != (script in STILL_LOST[campaign]):
                wrong.append((campaign, script, responses, skipped))
    if not waiting:
        raise SystemExit('No maps to check')
    print(len(waiting), 'conversations,', sum(map(len, STILL_LOST.values())), 'known to be too branched')
    if wrong:
        raise SystemExit(f'Not as expected: {wrong}')


if __name__ == '__main__':
    main()
