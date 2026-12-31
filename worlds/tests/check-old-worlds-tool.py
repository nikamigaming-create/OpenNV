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
from worlds.classic import archive,export,receipts,target,ways,worlds

def archive_limits(room):
    # Force boundaries in a tiny fixture. The folder and entry indexes
    # must fit even when every file is in a different folder.
    files = {f'meshes/room{i}/object.nif': bytes([i])*61 for i in range(6)}
    parts = list(archive.volumes(files, 275))
    assert len(parts) == 3
    assert list(archive.volumes(dict(reversed(list(files.items()))), 275)) == parts
    assert sum(map(len,parts)) == len(files) and {k:v for p in parts for k,v in p.items()} == files
    for n,part in enumerate(parts):
        path = room / f'Fixture - Main {n}.bsa'
        archive.write(path,part,3)
        assert path.stat().st_size <= 275
    try: list(archive.volumes(files, 100))
    except ValueError: pass
    else: raise AssertionError('An indivisible oversized file must be rejected')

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
    def write(name):
        (maps/(name+'.json')).write_text(json.dumps(dict(schema='opennv-classic-map-export/v1',pictures=[dict(file='wall.dds')])))
        (maps/(name+'.bin')).write_bytes(b'new')
        return 'maps/'+name+'.json'
    texture=maps.parent/'textures/wall.dds';texture.parent.mkdir();texture.write_bytes(b'tan')
    written=[write(name) for name in ('sites','growth','raiders1-0','arbridge-0')]
    alone=lambda self,floor:set()                       # the player's own game is not asked where these maps lead
    with mock.patch.object(target,'EXPORT',room),mock.patch.object(ways,'EXPORT',room),mock.patch.object(ways.Ways,'near',alone),mock.patch.object(ways.Ways,'beyond',alone),mock.patch.object(export,'identity',return_value='current') as identity:
        receipt=receipts.Receipt(maps.parent,'current')
        assert export.left('fallout-2')==['land']
        receipt.record([*export.LAND,export.WAYS,*written])
        assert export.left('fallout-2')==['maps/raiders1.map@1'],export.left('fallout-2')
        floor=write('raiders1-1')
        assert not export.finished('fallout-2')
        receipt.record([floor])
        assert export.finished('fallout-2')
        identity.return_value='other'
        assert export.left('fallout-2')==['land']
        identity.return_value='current'
        (maps/'arbridge-0.bin').write_bytes(b'old')
        assert export.left('fallout-2')==['maps/arbridge.map@0']
        texture.write_bytes(b'red')
        assert 'sites' in export.left('fallout-2')
        texture.write_bytes(b'tan')
        (maps.parent/'road.f32').write_bytes(b'bad')
        assert export.left('fallout-2')==['land']

def packed():
    """Code and our own models only, and no path of this PC."""
    files=runpy.run_path(str(ROOT/'worlds/tools/package-old-worlds.py'))['contents']()
    assert {'Build Old Worlds.cmd','README.md','requirements.txt','worlds/classic/worlds.py','worlds/classic/receipts.py','worlds/classic/thin.dll'}<=set(files)
    kinds={Path(n).suffix for n in files};assert not kinds&{'.esp','.esm','.bsa','.nif','.dds','.wav','.ogg','.lip','.frm','.msg','.acm','.dat'},kinds
    said=[n for n,data in files.items() if re.search(rb'(?i)c:.users.[a-z]',data)];assert not said,said
    assert b'"Shape"' not in files['core/runtime/config/classic-cast-v1.json']

def main():
    with tempfile.TemporaryDirectory() as folder:
        room=Path(folder)
        for name,check in (('games',game_folders),('mods',finished_mod),('levels',right_level),('archives',archive_limits)):
            (room/name).mkdir()
            check(room/name)
    packed()
    print('ok check-old-worlds-tool')

if __name__=='__main__':main()
