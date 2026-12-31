"""Cross-check temporary native tables against the same private MO2 overlay."""
import os
from pathlib import Path
import shutil
import subprocess

PROJECT = Path(__file__).resolve().parents[1] / 'smooth-land/index-audit/IndexAudit.csproj'


def entries(path):
    for row in path.read_text(encoding='utf-8-sig').splitlines():
        if row and not row.startswith('#'):
            yield row


def child(parent, name):
    if not name or name in ('.', '..') or Path(name).name != name or (parent / name).parent != parent:
        raise ValueError('Invalid mod or plugin name')
    return parent / name


def sources(root):
    home = root / 'organizer'
    profile = home / 'profiles/ttw'
    mods = [child(home / 'mods', row[1:]) for row in entries(profile / 'modlist.txt') if row.startswith('+')]
    layers = [home / 'overwrite', *mods, root / 'game/Data']
    active = [name.casefold() for name in entries(profile / 'plugins.txt')]
    order = [name.casefold() for name in entries(profile / 'loadorder.txt') if name.casefold() in active]
    if not active or active != order or len(set(active)) != len(active):
        raise ValueError('Ambiguous private plugin order')
    result = []
    for name in active:
        if Path(name).suffix not in ('.esp', '.esm'):
            raise ValueError('Unexpected plugin type')
        match = next((child(layer, name) for layer in layers if child(layer, name).is_file()), None)
        if not match:
            raise FileNotFoundError(name)
        result.append(match)
    return result


def compare(root):
    path = root / 'wire/cells.bin'
    if not path.is_file():
        raise RuntimeError('Missing cell lookup audit')
    local = Path('D:/code/gd/dotnet/dotnet.exe')
    dotnet = os.environ.get('OPENNV_DOTNET') or (local if local.is_file() else shutil.which('dotnet'))
    if not dotnet:
        raise FileNotFoundError('Set OPENNV_DOTNET to the .NET 10 executable')
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1')
    subprocess.run([dotnet, 'run', '--project', PROJECT, '-c', 'Release', '--', path, *sources(root)],
                   env=env, check=True, timeout=90)
