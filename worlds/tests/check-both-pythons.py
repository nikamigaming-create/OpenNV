"""The old worlds build with Python 3.11 and with 3.12: python worlds/tests/check-both-pythons.py

The Long Haul and the Tactics builder run on 3.11, the old worlds on 3.12. Each of the two reads every file of the
builder and then loads the builder itself, which needs no game and takes a few seconds.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = '3.11', '3.12'
FOLDERS = 'worlds/classic', 'worlds/crosscountry'
READ = '''
import ast, sys
from pathlib import Path
faults = []
for folder in sys.argv[1:]:
    for path in sorted(Path(folder).glob('*.py')):
        try:
            ast.parse(path.read_text(encoding='utf-8-sig'), str(path))
        except SyntaxError as fault:
            faults.append(f'{path}:{fault.lineno} {fault.msg}')
sys.exit('\\n'.join(faults) or 0)
'''
LOAD = 'import worlds.classic.build, worlds.classic.worlds, worlds.classic.voices'


def main():
    faults = []
    for version in VERSIONS:
        for given in (('-c', READ, *FOLDERS), ('-c', LOAD)):
            said = subprocess.run(['py', '-' + version, '-B', *given], cwd=ROOT, capture_output=True, text=True)
            if said.returncode:
                faults.append((version, said.stderr.strip().splitlines()[-3:]))
    assert not faults, faults
    print('ok check-both-pythons', *VERSIONS)


if __name__ == '__main__':
    sys.exit(main())
