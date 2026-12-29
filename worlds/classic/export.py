"""Ask OpenNV for the land, the roadside places, the towns and the floors under the ground: python -m worlds.classic.export fallout-1

OpenNV reads the old maps straight from the player's game and writes them down in a neutral form. That takes a while,
so whatever is already there is kept, and a run that was stopped goes on where it was.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from . import core,owned,target
from .source import QUARTERS,page,stem
from .ways import FILE as WAYS,Ways,belonging

IMPORTED='runtime/.godot/imported'
COMPILED='runtime/.godot/mono/temp/bin/Debug/OpenNV.dll'
SCENE='res://tools/ClassicLandExport/ClassicLandExport.tscn'
LAND=('land.json','heights.f32','road.f32','water.u8','colours.rgba8')
DONE='OPENNV_CLASSIC_EXPORT'
# The floors of the towns are drawn on the graphics card. Without a window they come out empty, so there is one, out of sight.
WINDOW=('--position','-3000,-3000','--resolution','320x200')
NO_CAPITAL='-'                                      # the exporter's word for "without Fallout 3"

def task(way):
    """How the exporter is asked for the level that a way leads to."""
    return way['map']+(f"@{way['elevation']}" if way['elevation']>=0 else '')

def places(campaign):return json.loads((target.EXPORT/campaign/'land.json').read_text(encoding='utf8'))['places']

def towns(campaign):
    """The ways into the old maps that a world shows."""
    for place in places(campaign):
        if place['under'] or not place['ways']:continue
        yield place['ways'][0]
        yield from (w for w in place['ways'] if stem(w['map']) in QUARTERS[campaign].get(place['name'],()))

def floors(campaign):
    """The floors under the ground that a world shows, as the exporter and the disk call them."""
    ways=Ways(campaign)
    for name,level in dict.fromkeys(f for home in belonging(campaign,places(campaign),ways).values() for f in home):yield f'{ways.paths[name]}@{level}',f'{name}-{level}.json'

def written(campaign,pattern):
    """Whether one map is there, whole. The shapes are written before the page that tells of them."""
    maps=target.EXPORT/campaign/'maps'
    return any(p.with_suffix('.bin').is_file() for p in maps.glob(pattern))

def left(campaign):
    """What still has to be exported."""
    if not all((target.EXPORT/campaign/n).is_file() for n in LAND):return ['land']
    if not (target.EXPORT/campaign/WAYS).is_file():return ['ways']
    tasks=[] if written(campaign,'sites.json') else ['sites']
    tasks+=[task(w) for w in towns(campaign) if not written(campaign,page(w))]+[asked for asked,file in floors(campaign) if not written(campaign,file)]
    return list(dict.fromkeys(tasks))

def finished(campaign):
    return not left(campaign)

def program():
    """The program that runs the exporter, or why there is none."""
    if not (core.HOME/'runtime/tools/ClassicLandExport/ClassicLandExport.tscn').is_file():
        return None,f'{core.HOME} is not a copy of OpenNV that has the exporter. Choose the folder that holds "runtime" and "scripts"'
    if not (core.HOME/COMPILED).is_file():
        return None,f'OpenNV has not been built yet. In {core.HOME} run: dotnet build runtime/OpenNV.sln -c Debug'
    if not (core.HOME/IMPORTED).exists():
        return None,f'OpenNV has not read its own models yet. In {core.HOME} run: godot --headless --path runtime --import'
    said=os.environ.get('FC_GODOT')
    if said and Path(said).is_file():return Path(said),''
    wanted=json.loads((core.HOME/'runtime/godot-toolchain.json').read_text(encoding='utf-8-sig'))
    for folder in (core.HOME.parent/'gd'/wanted['windowsDirectory'],core.HOME/'local/bench/gd'):
        if (folder/wanted['windowsConsole']).is_file():return folder/wanted['windowsConsole'],''
    return None,f"Godot {wanted['release']} is missing. In OpenNV's folder run: powershell -File scripts/Install-GodotToolchain.ps1"

def surroundings():
    """Godot finds .NET by a variable. OpenNV keeps its own copy beside itself, where there is one."""
    beside=core.HOME.parent/'gd/dotnet'
    said=dict(os.environ)
    if 'DOTNET_ROOT' not in said and (beside/'dotnet.exe').is_file():said['DOTNET_ROOT']=str(beside)
    return said

def run(campaign,tasks):
    """One run of the exporter, told of as it goes. Only its last fault matters: it goes on after the ones before."""
    godot,why=program()
    if not godot:raise SystemExit(why)
    order=[str(godot),*WINDOW,'--path',str(core.HOME/'runtime'),SCENE,'--',str(owned.home(campaign)),campaign,str(target.DATA),NO_CAPITAL,str(target.EXPORT),*tasks]
    faults=[]
    with subprocess.Popen(order,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',env=surroundings()) as game:
        for line in game.stdout:
            if DONE in line:print('  '+line.split(DONE,1)[1].strip(),flush=True)
            elif line.startswith('ERROR'):faults=[line.rstrip()]
            elif faults:faults.append(line.rstrip())
    if game.returncode:raise SystemExit("OpenNV's exporter stopped:\n"+'\n'.join(faults[:20]))

def make(campaign):
    """Everything that is not there yet. The land comes first, because it says which towns there are."""
    (target.EXPORT/campaign).mkdir(parents=True,exist_ok=True)
    while tasks:=left(campaign):
        print(f'{campaign}: {len(tasks)} maps to export',flush=True)
        run(campaign,tasks)
        if left(campaign)==tasks:raise SystemExit(f"OpenNV's exporter wrote nothing for {campaign}")
    print(f'{campaign}: export complete',flush=True)

if __name__=='__main__':make(sys.argv[1])
