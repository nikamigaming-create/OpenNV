"""Where everything of the world builder lies on this PC. Nothing here is specific to one PC.

What is made, and what it is made from, stays in one folder that Git ignores: ``local/worlds`` beside this one, or
the folder named by OPENNV_WORLDS. Finished worlds are always in ``built`` there, one folder for each.
Games are found through their shops. What no shop knows is written down once in ``places.json`` in that folder:

    {"new_vegas": "...", "organizer": "...", "steam": "...", "blender": "...", "voice_studio": "..."}
"""
import json
import os
from functools import lru_cache
from pathlib import Path

SOURCE=Path(__file__).resolve().parent             # this folder
ROOT=SOURCE.parent                                 # the folder that holds the package
HOME=Path(os.environ.get('OPENNV_WORLDS') or ROOT/'local/worlds')
BUILT=HOME/'built'                                 # finished worlds
WORK=HOME/'work'                                   # what is made on the way, and what tests leave
TOOLS=HOME/'tools'                                 # voice models and their packages
CACHE=HOME/'cache'                                 # tables that are made again when they are missing
OUT=HOME/'outputs'                                 # what is handed on
PLACES=HOME/'places.json'
UNKNOWN=Path('not-found')

@lru_cache(None)
def _written():
    return json.loads(PLACES.read_text(encoding='utf8')) if PLACES.is_file() else {}

def place(name):
    """A folder or program outside of ours. An unknown one is a path that does not exist, so whoever needs it says so."""
    said=os.environ.get('OPENNV_'+name.upper()) or _written().get(name)
    return Path(said) if said else UNKNOWN/name

@lru_cache(None)
def new_vegas():
    from .classic import owned
    said=os.environ.get('FC_NEW_VEGAS') or _written().get('new_vegas')
    return Path(said) if said else owned.shop('Fallout New Vegas','Fallout New Vegas enplczru') or UNKNOWN/'new_vegas'
