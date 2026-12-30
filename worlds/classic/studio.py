"""Record what no actor of the old games recorded: python -m worlds.classic.studio fallout-1 [--people tycho ...] [--most 300] [--minutes 9]

``reader`` records them in the studio that the Tactics missions use as well. Nothing leaves this computer. A run that was stopped goes on where it was. Afterwards: python -m worlds.classic.voices fallout-1
"""
import argparse
import json
import subprocess
from pathlib import Path

from ..crosscountry import booth
from ..home import ROOT
from .order import rank
from .voices import for_studio, studio

DRIVER = ROOT/'worlds/classic/reader.py'
READER = booth.STUDIO/'python/Scripts/python.exe'
WELL = 14                                               # words in the breath that shows best who somebody is


def able():
    """Whether there is a studio on this computer."""
    return READER.is_file()


def samples(folder, rows):
    """By voice, the three breaths that it is made from: neither too short to know somebody by nor too long. Once chosen they stay."""
    path = folder/'casting.json'
    chosen = json.loads(path.read_text(encoding='utf8')) if path.is_file() else {}
    said = {}
    for row in rows: said.setdefault(row['voice'], []).append(row)
    for voice, own in said.items(): chosen.setdefault(voice, sorted(own, key=lambda row: abs(len(row['words'].split()) - WELL))[:3])
    path.write_text(json.dumps(chosen, indent=0), encoding='utf8')
    return chosen


def ask_for(campaign, people=(), most=None):
    """Write down what has to be recorded next, in the order of the story. Answers how many breaths that are, and of how many."""
    folder = studio(campaign)
    folder.mkdir(parents=True, exist_ok=True)
    rows = sorted(for_studio(campaign), key=lambda row: rank(campaign, row['script']))
    todo = [row for row in rows if not (folder/'voices'/row['take']).is_file() and (not people or row['script'] in people)][:most]
    chosen = samples(folder, rows)
    first = [row for voice in dict.fromkeys(row['voice'] for row in todo) for row in chosen[voice]]
    (folder/'lines.json').write_text(json.dumps(list({row['take']: row for row in first + todo}.values()), indent=0), encoding='utf8')
    return len(todo), len(rows)


def main():
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('campaign')
    ask.add_argument('--people', nargs='*', default=())
    ask.add_argument('--most', type=int)
    ask.add_argument('--minutes', type=float, help='stop after so long; the next run goes on')
    ask = ask.parse_args()
    print('%d of %d breaths to record' % ask_for(ask.campaign, ask.people, ask.most), flush=True)
    raise SystemExit(subprocess.run([str(READER), '-B', str(DRIVER), str(booth.STUDIO), str(studio(ask.campaign)), *([str(ask.minutes)] if ask.minutes else [])]).returncode)


if __name__ == '__main__': main()
