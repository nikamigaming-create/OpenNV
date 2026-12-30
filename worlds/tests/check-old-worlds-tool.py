"""The player's builder keeps its promises: python worlds/tests/check-old-worlds-tool.py

Never writes into a game, never replaces a folder it did not make, and is packed without anything made from a game.
Uses small made-up folders, so it needs no game and takes a second.
"""
import contextlib
import io
import json
import re
import runpy
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from worlds.classic import export,target,ways,worlds

def game_folders(room):
    """A game, a folder inside it and anything in Steam are refused. An ordinary folder is not."""
    game=room/'New Vegas';(game/'Data/deep').mkdir(parents=True);(game/'FalloutNV.exe').touch()
    old=room/'Old';(old/'data').mkdir(parents=True);(old/'MASTER.DAT').touch()
    steam=room/'steamapps/common/Anything';steam.mkdir(parents=True)
    for place in (game,game/'Data/deep',game/'not there yet',old/'data',steam,Path(room.anchor)):assert worlds.refuse(place),place
    assert not worlds.refuse(room/'mods')

def finished_mod(room):
    """Archives stay, what is in them goes, an older build is replaced and a stranger's folder is left alone."""
    built=room/'built/Data'
    for name in ('FCFallout1.esp','FCFallout1 - Main.bsa','NVSE/user_defined_functions/x.txt','meshes/a.nif','textures/a.dds'):
        path=built/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('x')
    output=room/'mods';output.mkdir();mod=output/'Fallout 1 World'
    for _ in range(2):
        with contextlib.redirect_stdout(io.StringIO()):worlds.finish('Fallout 1 World',built,output,'fallout-1','FCFallout1.esp')
        held={p.relative_to(mod).as_posix() for p in mod.rglob('*') if p.is_file()}
        assert held=={'FCFallout1.esp','FCFallout1 - Main.bsa','NVSE/user_defined_functions/x.txt','meta.ini',worlds.MARK},held
    (mod/worlds.MARK).unlink();(mod/'mine.txt').touch()
    try:worlds.finish('Fallout 1 World',built,output,'fallout-1','FCFallout1.esp')
    except worlds.Stop:pass
    else:raise AssertionError("replaced somebody else's folder")
    assert (mod/'mine.txt').is_file()

def right_level(room):
    """A town whose way leads to a level of its own is read there, also when another level is there already."""
    maps=room/'fallout-2/maps';maps.mkdir(parents=True)
    way=lambda name,level:dict(map=f'maps/{name}.map',elevation=level)
    places=[dict(name=n,under=False,ways=[way(n.lower(),level)]) for n,level in (('Raiders1',1),('Arbridge',-1))]
    known=[dict(map=f'maps/{name}.map',floors=[dict(elevation=n,name=name) for n in (0,1)],entering=dict(elevation=0),edges=[],climbs=[]) for name in ('raiders1','arbridge')]
    (maps.parent/export.WAYS).write_text(json.dumps(dict(schema='opennv-classic-ways-export/v1',maps=known,lifts=[])))
    for name in export.LAND:(maps.parent/name).write_text(json.dumps(dict(places=places)))
    for name in ('sites','raiders1-0','arbridge-0'):
        for kind in ('.json','.bin'):(maps/(name+kind)).touch()
    alone=lambda self,floor:set()                       # the player's own game is not asked where these maps lead
    with mock.patch.object(target,'EXPORT',room),mock.patch.object(ways,'EXPORT',room),mock.patch.object(ways.Ways,'near',alone),mock.patch.object(ways.Ways,'beyond',alone):
        assert export.left('fallout-2')==['maps/raiders1.map@1'],export.left('fallout-2')
        for kind in ('.json','.bin'):(maps/('raiders1-1'+kind)).touch()
        assert export.finished('fallout-2')

def packed():
    """Code and our own models only, and no path of this PC."""
    files=runpy.run_path(str(ROOT/'worlds/tools/package-old-worlds.py'))['contents']()
    assert {'Build Old Worlds.cmd','README.md','requirements.txt','worlds/classic/worlds.py','worlds/classic/thin.dll'}<=set(files)
    kinds={Path(n).suffix for n in files};assert not kinds&{'.esp','.esm','.bsa','.nif','.dds','.wav','.ogg','.lip','.frm','.msg','.acm','.dat'},kinds
    said=[n for n,data in files.items() if re.search(rb'(?i)c:.users.[a-z]',data)];assert not said,said
    assert b'"Shape"' not in files['core/runtime/config/classic-cast-v1.json']

def main():
    with tempfile.TemporaryDirectory() as folder:
        room=Path(folder)
        for name,check in (('games',game_folders),('mods',finished_mod),('levels',right_level)):
            (room/name).mkdir()
            check(room/name)
    packed()
    print('ok check-old-worlds-tool')

if __name__=='__main__':main()
