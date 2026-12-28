"""Pack the Old Worlds Builder for players: python worlds/tools/package-old-worlds.py

Only code of this repository and the parts of OpenNV that it wrote itself go in. Nothing that was made from a game is
ever added, and the zip is refused if something slips through.
"""
import ast
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from worlds import home
from worlds.classic import core,thin

OUT=home.OUT/'Old-Worlds-Builder.zip'
STARTS=('worlds','window','needs','export','build','check','voices','skin','waste_link')
LOOKED_IN=(ROOT,)
PLAYER=ROOT/'worlds/classic/player'
KINDS={'.py','.txt','.cpp','.dll','.json','.md','.cmd','.glb',''}
MADE_FROM_GAMES=('local/','built/','fcfallout','fcworlds')
LOCK='worlds/classic/core.lock.json'

def imported(path):
    """The files of ours that one file asks for anywhere in it, also in the middle of a function."""
    for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
        if isinstance(node,ast.Import):wanted=[(LOOKED_IN,n.name) for n in node.names]
        elif isinstance(node,ast.ImportFrom):
            homes=(path.parents[node.level-1],) if node.level else LOOKED_IN
            wanted=[(homes,'.'.join(filter(None,(node.module,*last)))) for last in ((),*((n.name,) for n in node.names))]
        else:continue
        for homes,name in wanted:
            for home in homes:
                file=home/name.replace('.','/')
                yield from (p for p in (file.with_suffix('.py'),file/'__init__.py') if name and p.is_file())

def modules():
    """Every file of ours that a build can come to, however deep."""
    found=set();waiting=[ROOT/f'worlds/classic/{n}.py' for n in STARTS]+[ROOT/'worlds/classic/__init__.py']
    while waiting:
        path=waiting.pop().resolve()
        if path in found:continue
        found.add(path)
        waiting+=imported(path)
    return sorted(found)

def shared():
    """OpenNV's own descriptions, without the faces that were fitted to a portrait: those are fitted again on the player's PC."""
    lock=json.loads((ROOT/LOCK).read_text(encoding='utf8'))
    for name,path in core.FILES.items():
        data=json.loads(json.dumps(core.read(name)))
        if name=='cast':
            for person in data['People']:person.pop('Shape',None)
        raw=(json.dumps(data,indent=1,ensure_ascii=False)+'\n').encode('utf8')
        lock['files'][name]['sha256']=core.mark(raw)
        yield 'core/'+path,raw
    for name,path in core.ASSETS.items():yield 'core/'+path,core.asset(name)
    yield LOCK,(json.dumps(lock,indent=1)+'\n').encode('utf8')

def contents():
    files={p.relative_to(ROOT).as_posix():p.read_bytes() for p in modules()}
    files.update(shared())
    files['worlds/classic/thin.cpp']=(ROOT/'worlds/classic/thin.cpp').read_bytes()
    thin.lib()                                      # makes the program where it is missing or old
    files['worlds/classic/thin.dll']=thin.LIB.read_bytes()
    files['worlds/crosscountry/scripts/Reinforce.txt']=(ROOT/'worlds/crosscountry/scripts/Reinforce.txt').read_bytes()
    files['README.md']=(home.SOURCE/'docs/OLD-WORLDS.md').read_bytes()
    files['LICENSE']=(home.SOURCE/'LICENSE').read_bytes()
    for name in ('Build Old Worlds.cmd','requirements.txt'):files[name]=(PLAYER/name).read_bytes()
    return files

def main():
    files=contents()
    wrong=[n for n in files if Path(n).suffix not in KINDS or n.lower().startswith(MADE_FROM_GAMES[:2]) or any(w in n.lower() for w in MADE_FROM_GAMES[2:])]
    if wrong:raise SystemExit(f'Not for players: {wrong}')
    held=io.BytesIO()
    with zipfile.ZipFile(held,'w',zipfile.ZIP_DEFLATED) as pack:
        for name in sorted(files):pack.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),files[name],zipfile.ZIP_DEFLATED)
    OUT.parent.mkdir(parents=True,exist_ok=True);OUT.write_bytes(held.getvalue())
    print(f'{OUT.name}: {len(files)} files, {OUT.stat().st_size/1e6:.1f} MB')

if __name__=='__main__':main()
