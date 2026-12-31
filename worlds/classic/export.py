"""Ask OpenNV for the land, the roadside places, the towns and the floors under the ground: python -m worlds.classic.export fallout-1

OpenNV reads the old maps straight from the player's game and writes them down in a neutral form. That takes a while,
so a stopped run resumes only from outputs that match the current code and owned inputs.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from . import core,owned,receipts,target
from .ways import FILE as WAYS,Ways,belonging

IMPORTED='runtime/.godot/imported'
COMPILED='runtime/.godot/mono/temp/bin/Debug/OpenNV.dll'
SCENE='res://tools/ClassicLandExport/ClassicLandExport.tscn'
LAND=('land.json','heights.f32','road.f32','water.u8','colours.rgba8')
DONE='OPENNV_CLASSIC_EXPORT'
# The floors of the towns are drawn on the graphics card. Without a window they come out empty, so there is one, out of sight.
WINDOW=('--position','-3000,-3000','--resolution','320x200')
NO_CAPITAL='-'                                      # the exporter's word for "without Fallout 3"

def places(campaign):return json.loads((target.EXPORT/campaign/'land.json').read_text(encoding='utf8'))['places']

def towns(campaign):
    """The first way into each old town."""
    return [place['ways'][0] for place in places(campaign) if place['ways']]

def identity(campaign):
    return receipts.fingerprint(receipts.inputs(campaign,core.HOME,COMPILED,owned.home(campaign),target.DATA))

def pending(campaign,receipt):
    """Explicit output names prevent a stale floor from satisfying an unspecified entrance."""
    if not receipt.contains(LAND):return {'land':LAND}
    if not receipt.contains([WAYS]):return {'ways':[WAYS]}
    ways=Ways(campaign)
    floors=[ways.floor(w) for w in towns(campaign)]
    floors.extend(f for home in belonging(places(campaign),ways).values() for f in home)
    tasks={'sites':['maps/sites.json','maps/growth.json']}
    for name,level in floors:
        tasks[f'{ways.paths[name]}@{level}']=[f'maps/{name}-{level}.json']
    return {task:files for task,files in tasks.items() if not receipt.contains(files)}

def left(campaign):
    folder=target.EXPORT/campaign
    if not (folder/receipts.NAME).is_file():return ['land']
    try:stamp=identity(campaign)
    except FileNotFoundError:return ['land']
    return list(pending(campaign,receipts.Receipt(folder,stamp)))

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
    faults=[];completed=[]
    with subprocess.Popen(order,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',env=surroundings()) as game:
        for line in game.stdout:
            if line.startswith(f'{DONE} {campaign} '):
                completed.append(line[len(DONE)+len(campaign)+2:].rsplit(' ms=',1)[0])
                print('  '+line.split(DONE,1)[1].strip(),flush=True)
            elif line.startswith('ERROR'):faults=[line.rstrip()]
            elif faults:faults.append(line.rstrip())
    if game.returncode:raise SystemExit("OpenNV's exporter stopped:\n"+'\n'.join(faults[:20]))
    if completed!=tasks:raise SystemExit("OpenNV did not confirm every requested export")

def make(campaign,most=None):
    """Everything that is not there yet. The land comes first, because it says which towns there are. ``most``: stop after about so many maps."""
    if most is not None and most<=0:raise ValueError('The map limit must be positive')
    folder=target.EXPORT/campaign
    folder.mkdir(parents=True,exist_ok=True)
    if not (core.HOME/COMPILED).is_file():raise SystemExit(program()[1])
    receipt=receipts.Receipt(folder,identity(campaign))
    while tasks:=pending(campaign,receipt):
        print(f'{campaign}: {len(tasks)} maps to export',flush=True)
        # Bound the lifetime of engine meshes and texture handles on a whole-country build.
        selected=list(tasks)[:most or 8]
        run(campaign,selected)
        receipt.record(name for task in selected for name in tasks[task])
        if most and selected not in (['land'],['ways']):return
    print(f'{campaign}: export complete',flush=True)

if __name__=='__main__':make(sys.argv[1],*map(int,sys.argv[2:]))
