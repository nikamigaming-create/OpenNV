"""Build Fallout 1 and Fallout 2 as worlds for New Vegas, on the player's own PC: python -m worlds.classic.worlds

Without --output a small window asks for the folders. With it everything comes from the command line:

    python -m worlds.classic.worlds --output "D:/Mods"

The result is one ordinary Mod Organizer 2 mod for each world, for New Vegas and for Tale of Two Wastelands alike. With
--long-haul each world also gets a small extra that joins it to The Long Haul. The mods hold words, maps and voices from the
player's own games, so they are for that PC only. This file needs nothing but Python itself, so it can say what else is missing.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from ..home import HOME,ROOT
from ..names import MAKER,NEW,ROAD,ROAD_PLUGIN,SOUTH,mod

WORLDS={'fallout-1':(mod(SOUTH),'FCFallout1'),'fallout-2':(mod(NEW),'FCFallout2')}
EXTRA=f' to {ROAD}'                                # what the name of the extra ends with
GAMES=('falloutnv.exe','fallout3.exe','master.dat','falloutw.exe','fallout2.exe','falloutnv.esm','fallout3.esm')
MARK='old-world.json'                               # says that this builder made a folder, so it may replace it
PACKED=('meshes','textures')                        # lies in the archives of the finished mod
PACKAGES={'numpy':'numpy','PIL':'Pillow','pyffi':'PyFFI==2.2.3'}
# Which environment variable tells the other modules of each choice.
CHOICES={'fallout1':'FC_FALLOUT_1','fallout2':'FC_FALLOUT_2','new_vegas':'FC_NEW_VEGAS','long_haul':'FC_ROAD','opennv':'OPENNV_HOME',
         'godot':'FC_GODOT','work':'FC_WORKROOM'}

class Stop(Exception):
    """Something the player has to put right."""

def refuse(folder):
    """Why nothing may be written to ``folder``, or nothing."""
    folder=Path(folder).resolve()
    for place in (folder,*folder.parents):
        if place.name.lower()=='steamapps':return f'{folder} is inside Steam. Choose a folder of your own'
        try:held={p.name.lower() for p in place.iterdir()}
        except OSError:continue
        game=next((n for n in GAMES if n in held),None)
        if game:return f'{place} is a game folder: it holds {game}. Choose another one'
    if folder.anchor==str(folder):return f'{folder} is a whole drive. Choose a folder on it'
    return ''

def environment(choices):
    """What every step is told."""
    said=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')
    said.update({CHOICES[k]:str(v) for k,v in choices.items() if v and k in CHOICES})
    return said

def step(title,said,module,*words):
    print(f'\n{title}',flush=True)
    done=subprocess.run([sys.executable,'-u','-m',module,*words],cwd=ROOT,env=said)
    if done.returncode:raise Stop(f'{title} did not finish. What went wrong is written just above')

def finish(title,built,output,world,plugin):
    """Turn a build into a mod: archives, the plugin and its scripts, and nothing loose that is in an archive."""
    mod=output/title
    if mod.exists() and not (mod/MARK).is_file():raise Stop(f'{mod} exists and this builder did not make it. Move it away first')
    fresh=output/(title+'.new')
    if fresh.exists():shutil.rmtree(fresh)
    shutil.copytree(built,fresh,ignore=lambda folder,names:PACKED if Path(folder)==built else ())
    (fresh/'meta.ini').write_text(f'[General]\nmodid=0\nversion=1.0.0\ncomments={MAKER}. Made on this PC from your own games. Do not share it.\n',encoding='utf8')
    (fresh/MARK).write_text(json.dumps(dict(world=world,plugin=plugin),indent=1)+'\n',encoding='utf8')
    if mod.exists():shutil.rmtree(mod)
    fresh.rename(mod)
    size=sum(p.stat().st_size for p in mod.rglob('*') if p.is_file())
    print(f'  {mod}: {size/1e9:.1f} GB',flush=True)

def build(choices,campaigns,output,workers=4,voices=True,only_look=False):
    """Every step for every world. Whatever is missing is told before anything is made."""
    why=refuse(output)
    if why:raise Stop(why)
    lost=[name for module,name in PACKAGES.items() if not importlib.util.find_spec(module)]
    if lost:raise Stop(f"Python packages are missing. Run: \"{sys.executable}\" -m pip install {' '.join(lost)}")
    said=environment(choices);room=Path(choices['work'])/'built'
    step('Looking for what the build needs',said,'worlds.classic.needs',*campaigns)
    if only_look:return
    from . import studio                                 # only now is it known that the packages are there
    output.mkdir(parents=True,exist_ok=True)
    for campaign in campaigns:
        title,stem=WORLDS[campaign];built=room/campaign;joined=room/(campaign+'-waste')
        if built.exists():shutil.rmtree(built)
        step(f'{title}: reading the old maps',said,'worlds.classic.export',campaign)
        step(f'{title}: building',said,'worlds.classic.build',campaign,'--workers',str(workers))
        if voices and studio.able():step(f'{title}: recording',said,'worlds.classic.studio',campaign)
        if voices:step(f'{title}: voices',said,'worlds.classic.voices',campaign,'--workers',str(workers))
        step(f'{title}: skin',said,'worlds.classic.skin',campaign)
        step(f'{title}: checking',said,'worlds.classic.check',campaign)
        if 'long_haul' in choices:step(f'{title}: the way to {ROAD}',said,'worlds.classic.waste_link',campaign)
        print(f'\n{title}: finishing',flush=True)
        finish(title,built/'Data',output,campaign,stem+'.esp')
        if 'long_haul' in choices:finish(title+EXTRA,joined/'Data',output,campaign,stem+'LongHaul.esp')
        for folder in (built,joined):shutil.rmtree(folder,ignore_errors=True)
    print(f"\nDone. Switch the new mods on in Mod Organizer 2, and tick {' and '.join(WORLDS[c][1]+'.esp' for c in campaigns)}.",flush=True)

def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument('--output',type=Path,help='where the mods go, for example the "mods" folder of Mod Organizer 2')
    a.add_argument('--world',choices=WORLDS,action='append',help='only this world')
    a.add_argument('--fallout1',help='folder of Fallout, when no shop knows of it')
    a.add_argument('--fallout2',help='folder of Fallout 2, when no shop knows of it')
    a.add_argument('--new-vegas',help='the folder that holds FalloutNV.exe')
    a.add_argument('--long-haul',help=f'optional: the folder of {ROAD} that holds {ROAD_PLUGIN}, to join the worlds to it')
    a.add_argument('--opennv',help='the folder of OpenNV')
    a.add_argument('--godot',help='the Godot program, when it is not where OpenNV puts it')
    a.add_argument('--work',type=Path,default=HOME,help='where the builder keeps what it makes on the way')
    a.add_argument('--workers',type=int,default=4,help='how many parts to build at once')
    a.add_argument('--no-voices',action='store_true')
    a.add_argument('--look',action='store_true',help='only say what is missing')
    a=a.parse_args()
    if not a.output:
        from .window import ask
        return ask()
    choices={k:v for k,v in vars(a).items() if k in CHOICES and v}
    build(choices,a.world or list(WORLDS),a.output,a.workers,not a.no_voices,a.look)
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Stop as fault:sys.exit(f'\n{fault}')
