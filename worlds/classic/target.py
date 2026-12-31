"""What the worlds are built on, and where everything is on this PC.

One build serves New Vegas alone and Tale of Two Wastelands, flat or in VR: it leans on New Vegas and three of its
add-ons, and Tale of Two Wastelands holds those same four files. Whatever needs more is an extra of its own
(``waste_link``), so that nothing here ever asks for Fallout 3, Tale of Two Wastelands or The Long Haul.

Every folder can be named by an environment variable, because the worker processes start afresh and must agree with
the process that started them. Without any, the folders of ``worlds.home`` are used.
"""
import json
import os
from functools import lru_cache
from pathlib import Path
from .. import home
from ..crosscountry import records as R
from . import receipts

GREETING=0xc8
BASE='FalloutNV.esm'
ADDONS={'HonestHearts.esm':'Honest Hearts','OldWorldBlues.esm':'Old World Blues','LonesomeRoad.esm':'Lonesome Road'}
MASTERS=(BASE,*ADDONS)
OWN=len(MASTERS)<<24                                # what the form number of a new record starts with
ARCHIVES=('Fallout - Meshes.bsa','Fallout - Textures.bsa','Fallout - Textures2.bsa')

def named(variable,default):
    """A folder from the environment, or our own."""
    said=os.environ.get(variable)
    return Path(said) if said else default

GAME=named('FC_NEW_VEGAS',R.GAME.parent)
DATA=GAME/'Data'
ROOM=named('FC_WORKROOM',home.HOME)                  # a player's own workroom holds everything the tool makes on the way
EXPORT,CACHE=ROOM/'exports',ROOM/'cache'
BUILT=named('FC_BUILT',ROOM/'built')                 # where a build in the making goes

def notes(campaign):
    """What a build remembers about itself, beside the export it read."""
    folder=EXPORT/campaign
    folder.mkdir(parents=True,exist_ok=True)
    return folder

def missing():
    """The masters that are not there."""
    return [m for m in MASTERS if not (DATA/m).is_file()]

def sources():
    """Every master, in load order."""
    prefix={m.lower():n<<24 for n,m in enumerate(MASTERS)}
    for name in MASTERS:
        path=DATA/name
        if not path.is_file():raise FileNotFoundError(f'{name} is missing from {DATA}')
        with path.open('rb') as f:
            head=f.read(24)
            if head[:4]!=b'TES4':raise ValueError(f'{path} is not a game plugin')
            needs=[R.text(v) for k,v in R.fields(f.read(R.ui(head[4:8]))) if k==b'MAST']
        yield R.Source(name,path,tuple(prefix[m.lower()] for m in (*needs,name)))

def remembered(name,make):
    """Preserve the winning order and invalidate on same-length replacements and reader changes."""
    path=CACHE/name
    inputs=[(s.path.name,s.path) for s in sources()]
    inputs.extend((p.name,p) for p in [Path(R.__file__),Path(__file__),Path(make.__code__.co_filename),Path(__file__).with_name('standins.py')])
    stamp=receipts.fingerprint(inputs)
    if path.is_file():
        try:
            kept=json.loads(path.read_text())
            if kept['from']==stamp:return kept['table']
        except (KeyError,TypeError,ValueError):pass
    receipts.atomic_json(path,{'from':stamp,'table':make()})
    return json.loads(path.read_text())['table']

def greeting():
    """The list of quests that greet people, as it stands before the worlds add theirs.

    The game adds up the lists of all plugins: every add-on repeats the first list and names only its own quests.
    """
    for source in sources():
        for i,row in source.named(b'DIAL'):
            if i==GREETING:last=[(k,R.u(source.form(v)) if k==b'QSTI' else v) for k,v in row]
    return last

@lru_cache(None)
def archives():
    """The archives that hold the pictures and models, the one that wins last. Other add-ons are left out on purpose."""
    names=(*ARCHIVES,'Update.bsa',*(f'{Path(m).stem} - Main.bsa' for m in ADDONS))
    return [DATA/n for n in names if (DATA/n).is_file()]
