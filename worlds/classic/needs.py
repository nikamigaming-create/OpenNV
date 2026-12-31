"""Is everything here that a build needs? python -m worlds.classic.needs

Says for every program and folder whether it was found and, where it was not, what to do about it. Nothing is
downloaded, installed or changed.
"""
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from . import core,export,owned,target,thin
from ..names import ROAD,ROAD_PLUGIN

GB=1<<30
ROOM_NEEDED=9*GB

@dataclass(frozen=True)
class Need:
    what:str
    found:str=''        # where it is, or nothing when it is missing
    fix:str=''
    must:bool=True      # without it no world can be built
    def __str__(self):
        if self.found:return f'  ok        {self.what}: {self.found}'
        return f"  {'MISSING ' if self.must else 'optional'}  {self.what}. {self.fix}"

def old_game(campaign):
    title=campaign.replace('-',' ').title()
    try:return Need(title,str(owned.home(campaign)))
    except FileNotFoundError as fault:return Need(title,'',str(fault))

def new_vegas():
    """The game itself, its archives and the add-ons the worlds need."""
    if not (target.GAME/'FalloutNV.exe').is_file():
        yield Need('Fallout: New Vegas','','Choose the folder that holds FalloutNV.exe')
        return
    yield Need('Fallout: New Vegas',str(target.GAME))
    lost=[n for n in target.ARCHIVES if not (target.DATA/n).is_file()]
    yield Need('New Vegas archives','' if lost else 'models and pictures',f"{', '.join(lost)} should be in {target.DATA}. Repair the game in its shop")

def masters():
    lost=[target.ADDONS.get(m,m) for m in target.missing()]
    if not lost:return Need('New Vegas and its add-ons',', '.join(target.ADDONS.values()))
    return Need('New Vegas add-ons','',f"These worlds also need {' and '.join(lost)}. They are part of the Ultimate Edition")

def the_road():
    """Only whoever named its folder wants to be joined to it."""
    said=os.environ.get('FC_ROAD')
    if not said:return
    yield Need(ROAD,said if (Path(said)/ROAD_PLUGIN).is_file() else '',f'{said} does not hold {ROAD_PLUGIN}. Choose the folder of that mod, or leave it empty')

def shared_core():
    if not core.PACKED.is_dir() and not (core.HOME/'runtime/config').is_dir():
        return Need('Shared people and clothes','',f'{core.HOME} is not a copy of OpenNV. Choose the folder that holds "runtime" and "scripts"')
    try:
        for name in core.FILES:core.read(name)
        for name in core.ASSETS:core.asset(name)
    except (SystemExit,OSError) as fault:return Need('Shared people and clothes','',str(fault))
    return Need('Shared people and clothes',', '.join(core.FILES))

def exporter(campaigns):
    waiting=[c for c in campaigns if not export.finished(c)]
    if not waiting:return Need('Export of the old maps',f'already made in {target.EXPORT}')
    godot,why=export.program()
    return Need("OpenNV's exporter",str(godot or ''),why)

def shape_library():
    if thin.LIB.is_file():return Need('Shape library',str(thin.LIB))
    ready=Path(thin.VSWHERE).is_file()
    return Need('Shape library','built when needed' if ready else '','thin.dll belongs beside thin.cpp. Unpack the whole builder again, or install the Visual Studio C++ tools')

def speech(campaigns):
    """What gives the people of the old towns their voices. Everything else works without it."""
    from .studio import able
    program=shutil.which('ffmpeg')
    said=subprocess.run([program,'-v','error','-demuxers'],capture_output=True,text=True).stdout if program else ''
    yield Need('ffmpeg',program if ' acm ' in said else '','Without it nobody has a voice. Install a full build of ffmpeg and put it on the PATH',must=False)
    yield Need('Voice studio','ready' if able() else '','People without an old recording stay silent. See the guide',must=False)

def space():
    room=target.EXPORT
    while not room.exists():room=room.parent
    free=shutil.disk_usage(room).free
    return Need('Disk space',f'{free//GB} GB free on {room.anchor}' if free>ROOM_NEEDED else '',f'The builder needs {ROOM_NEEDED//GB} GB on {room.anchor} while it works')

def look(campaigns):
    """Every need, in the order a player would deal with them."""
    for campaign in campaigns:yield old_game(campaign)
    yield from new_vegas()
    if (target.GAME/'FalloutNV.exe').is_file():yield masters()
    yield from the_road()
    yield shared_core()
    yield exporter(campaigns)
    yield shape_library()
    yield from speech(campaigns)
    yield space()

def main(campaigns):
    """Print it all. True when a build can start."""
    ready=True
    for need in look(campaigns):
        print(need,flush=True)
        ready=ready and bool(need.found or not need.must)
    return ready

if __name__=='__main__':sys.exit(0 if main(sys.argv[1:] or ['fallout-1','fallout-2']) else 1)
