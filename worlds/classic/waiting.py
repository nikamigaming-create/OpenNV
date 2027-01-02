"""Scripts that are read when they are needed, and not all at once while the game starts.

The script extender compiles every file under ``user_defined_functions`` before the main menu comes. For each word it
goes through all variables of all plugins, so the 7,600 scripts of both old games took about two minutes. A file beside
that folder is compiled the first time somebody calls it, and kept from then on. Most scripts belong to one person or
one door, and nobody meets all of them in one evening.
"""
import re
from pathlib import Path

EARLY, LATER = 'NVSE/user_defined_functions/FCWorlds', 'NVSE/FCWorlds'
NAMED = re.compile(r'"FCWorlds[/\\]([^"/\\]+)"')
CODE = 'cp1252'


def folders(data):
    """Both places where the scripts of a land can be."""
    return [folder for folder in (Path(data)/EARLY, Path(data)/LATER) if folder.is_dir()]


def begun(data):
    """The scripts that the game runs from its first moment on, by name."""
    return {name.lower() for file in (Path(data)/'NVSE/Plugins/Scripts').glob('*.txt') for name in NAMED.findall(file.read_text(CODE))}


def told(text, moved):
    """The same script with the new place of every script that has ``moved``."""
    return NAMED.sub(lambda found: f'"../FCWorlds/{found[1]}"' if found[1].lower() in moved else found[0], text)


def follow(data, land):
    """Tells the scripts of a plugin that belongs to ``land`` where the scripts of that land wait."""
    moved = {file.name.lower() for file in (Path(land)/LATER).glob('*.txt')}
    for file in (Path(data)/EARLY).glob('*.txt'):
        file.write_bytes(told(file.read_bytes().decode(CODE), moved).encode(CODE))


def wake(data):
    """Puts every waiting script back, so that a part of them can be written anew."""
    early, later = Path(data)/EARLY, Path(data)/LATER
    early.mkdir(parents=True, exist_ok=True)
    for file in later.glob('*.txt'):
        file.replace(early/file.name)
    for file in early.glob('*.txt'):
        file.write_bytes(file.read_bytes().replace(b'"../FCWorlds/', b'"FCWorlds/'))


def wait(data):
    """Moves every other script out of the folder that is read at the start, and tells all scripts where it is now."""
    early, later, first = Path(data)/EARLY, Path(data)/LATER, begun(data)
    moved = {file.name.lower() for file in early.glob('*.txt')} - first
    later.mkdir(parents=True, exist_ok=True)
    for old in later.glob('*.txt'):
        if old.name.lower() not in moved:
            old.unlink()

    for file in early.glob('*.txt'):
        said = file.read_bytes().decode(CODE)
        made = told(said, moved).encode(CODE)
        if file.name.lower() in moved:
            (later/file.name).write_bytes(made)
            file.unlink()
        elif made != said.encode(CODE):
            file.write_bytes(made)
    return len(moved)
