"""One Mod Organizer profile, flat and in VR, with the same saves both ways.

    python worlds/tests/check-one-profile.py OpenNV

Works on a copy of that profile with a save folder of its own. The game starts three times:
flat, where it saves in the Mojave, on the road and in both old worlds; with the VR mod in the headset simulator, where
it loads each of those saves and saves it again; and flat once more, where it loads what VR saved. Each time it writes down
where the player is and what they own, and the three accounts have to agree.
A script can neither name a save nor load one. So the game saves by itself, this test puts each save aside, and whoever
is to load one dies: the game then goes on from the save that lies there.
Start it from a terminal of its own: inside a packaged app the game does not find Steam.
"""
import argparse
import os
import re
import shutil
import sys
import time
from pathlib import Path
import flat_game as flat
from flat_game import HERE,HOME,REAL,REPORT,home
import usvfs_launch
from worlds.classic import by_number
from worlds.names import ROAD_PLUGIN

VR='TTWVR 1.3.1'
ROADS=(('Road','FCWR1',''),('South','FCF1','FCFallout1.esp'),('New','FCF2','FCFallout2.esp'))
PLACES=('Mojave',*(name for name,*_ in ROADS));WORLDS=('WastelandNV',*(world for _,world,_ in ROADS))
SETTLE,WRITE,SWAP=30,8,12               # steps of half a second: a new place, a save, the test putting saves aside
SAVED='saved'                           # said once the save is written, with the number of the place
OVER=60                                 # units above somebody's feet, to come down beside them
KEPT=('TTWVR.state','NVVR-crosshairs.txt','FilthyCasualHolsterLayouts.dat','TTWVR.log','TTWVR-prev.log')
NAMES=('place','inside','x','y','z','health','caps','stimpaks','things','quest','day','hour')
FREE=dict(x=40,y=40,z=40,hour=.6,day=.05,health=6,things=3)       # what may differ: a step aside, a few minutes, a little healing, what a mod hands out

# What is asked for each name after the first two. The format takes variables only.
ASKED=('player.GetPos X','player.GetPos Y','player.GetPos Z','player.GetAV Health','player.GetItemCount Caps001','player.GetItemCount Stimpak','player.GetNumItems','GetStage VMQ01','GameDaysPassed','GameHour')
SAY='\n'.join(['int fcPlace','int fcIn',*(f'float fcV{n}' for n in range(len(ASKED))),'begin function {fcPlace,fcIn}',*(f'    let fcV{n} := {asked}' for n,asked in enumerate(ASKED)),
    f'    WriteStringToFile "{REPORT}" 1 "%.0f in %.0f'+' %.2f'*len(ASKED)+'" fcPlace fcIn '+' '.join(f'fcV{n}' for n in range(len(ASKED))),'end',''])

def tell(number):return [f'let fcIn := player.GetInWorldspace {WORLDS[number]}',f'Call (CompileScript "{HERE}/Say.txt") {number} fcIn']
def saved(number):return f'WriteStringToFile "{REPORT}" 1 "{SAVED} {number}"'

def first(profile,known,road):
    """Out in the Mojave, and a save in every place."""
    steps=[(2,['player.AddItem Caps001 777 1','player.AddItem Stimpak 3 1','player.DamageAV Health 15','SetStage VMQ01 10'])];at=6
    for n in range(len(PLACES)):
        if n:
            _,world,plugin=ROADS[n-1];_,_,(x,y,z)=flat.towns(where(profile,plugin or road),world,1)[0]
            steps.append((at,[flat.travel(world,x,y,z+OVER)]));at+=SETTLE
        steps+=[(at,[*tell(n),'Autosave']),(at+WRITE,[saved(n)])];at+=WRITE+SWAP
    steps.append((at,[flat.stop('First'),f'WriteStringToFile "{REPORT}" 1 "{flat.DONE}"']))
    begin,starts=flat.beginning('First',flat.TICKS)
    return {'First':by_number.numbered(flat.timed('First',[(at,*lines) for at,lines in steps],0),known),'Say':by_number.numbered(SAY,known),**begin},starts

def again(known):
    """Every save loaded, looked at, and saved again. After each one the player dies once more, for the next."""
    look=[row for n in range(len(PLACES)) for row in (f'if fcPlace == {n}',*('    '+l for l in tell(n)),'endif')]
    wrote=[row for n in range(len(PLACES)) for row in (f'if fcPlace == {n}','    '+saved(n),'endif')]
    # Each place lies in a world of its own, so the world tells which save this is.
    place=['let fcPlace := -1',*(row for n,world in enumerate(WORLDS) for row in (f'if eval player.GetInWorldspace {world}',f'    let fcPlace := {n}','endif'))];last=len(PLACES)-1
    steps=((SETTLE,[*place,*look,'Autosave']),(SETTLE+WRITE,[*place,*wrote]),
           (SETTLE+WRITE+SWAP,[flat.stop('Loaded'),*place,f'if fcPlace == {last}',f'    WriteStringToFile "{REPORT}" 1 "{flat.DONE}"','else','    player.Kill','endif']))
    press,starts=flat.resuming('Loaded',flat.TICKS)
    return {'Loaded':flat.timed('Loaded',[(at,*lines) for at,lines in steps],0),'Say':by_number.numbered(SAY,known),**press},starts

def where(profile,plugin):
    """The file that wins: the mod highest in the profile's list."""
    for row in (profile/'modlist.txt').read_text(encoding='utf-8-sig').splitlines():
        if row.startswith('+') and (path:=HOME/'mods'/row[1:]/plugin).is_file():return path
    raise SystemExit(f'{plugin} is in no mod of the profile')

def copied(name):
    """The real profile's mods, order and settings, with saves of its own."""
    if HOME.exists():raise SystemExit(f'{HOME} is left over from another run')
    real=REAL/'profiles'/name;profile=HOME/'profiles'/name;(HOME/'mods').mkdir(parents=True);profile.mkdir(parents=True)
    for file in real.iterdir():
        if file.is_file():shutil.copyfile(file,profile/file.name)
    (profile/'saves').mkdir();shutil.copytree(REAL/'overwrite',HOME/'overwrite')
    for name_ in ('usvfs_x64.dll','usvfs_x86.dll','usvfs_proxy_x64.exe','usvfs_proxy_x86.exe'):shutil.copyfile(REAL/name_,HOME/name_)
    flat.settings(real,profile,(1280,720))
    rows=(real/'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    for row in rows:
        if row.startswith('+') or row=='-'+VR:flat.link(HOME/'mods'/row[1:],REAL/'mods'/row[1:])
    for mod in HEADSET:
        if '+'+mod in rows:bare(REAL/'mods'/mod,HOME/'mods'/(mod+BARE))
    return profile,rows

HEADSET=('FC Headset Test 1.3','Filthy Casual Archery','Filthy Casual EZ-PZ');BARE=' without its headset part'

def bare(mod,to,inside=Path()):
    """The same mod without its programs, which need TTWVR. Everything else is only linked."""
    to.mkdir(parents=True)
    for path in mod.iterdir():
        if path.is_dir():(bare(path,to/path.name,inside/path.name) if str(inside/path.name).lower() in ('nvse','nvse\\plugins') else flat.link(to/path.name,path))
        elif path.suffix.lower()!='.dll':shutil.copy2(path,to/path.name)      # with its date: the game orders its plugins by that

def switched(profile,rows,vr,bared):
    """Ticks or unticks the VR mod. ``bared``: the flat game goes without the headset parts."""
    if bared and not vr:rows=[row+BARE if row[1:] in HEADSET else row for row in rows]
    (profile/'modlist.txt').write_text('\n'.join(['+Test',*(('+' if vr else '-')+VR if row[1:]==VR else row for row in rows)])+'\n',encoding='utf8')

def read(said):
    out={}
    for line in said:
        numbers=[float(v) for v in re.findall(r'-?\d+(?:\.\d+)?',line)]
        if len(numbers)==len(NAMES):out[int(numbers[0])]=dict(zip(NAMES,numbers))
    return out

def compare(before,after,step):
    faults=[]
    for n,name in enumerate(PLACES):
        if n not in before:continue
        if n not in after:faults.append(f'{step}: the save from {name} was not reached');continue
        faults+=[f'{step}, {name}: {k} was {before[n][k]:g} and is {after[n][k]:g}' for k in NAMES[1:] if abs(before[n][k]-after[n][k])>FREE.get(k,0)]
    return faults

def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('profile');a.add_argument('--road',default=ROAD_PLUGIN,help='the plugin of the cross-country land');a.add_argument('--minutes',type=float,default=5);a.add_argument('--without-headset-parts',action='store_true',help='leave our VR programs out of the flat starts');a.add_argument('--keep',action='store_true');a=a.parse_args()
    documents=usvfs_launch.my_documents_falloutnv();held={n:(documents/n).read_bytes() for n in KEPT if (documents/n).is_file()};there={p.name for p in documents.iterdir()}
    session=HOME/'simulator';simulator=dict(XR_RUNTIME_JSON=str(home.place('vr_simulator')),BVR_XRSIM_DIR=str(session),SEATED_TEST_DIR=str(session),XR_API_LAYER_PATH='',XR_ENABLE_API_LAYERS='',FC_XRSIM_DELIVERY='2')
    runs=(('flat',False,{}),('VR',True,simulator),('flat again',False,{}));seen=[];faults=[]
    try:
        profile,rows=copied(a.profile);session.mkdir();shots=HOME/'shots';shots.mkdir();shelf=flat.Shelf(profile/'saves')
        known=by_number.names([('FalloutNV.esm',(flat.GAME/'Data/FalloutNV.esm').read_bytes())],(*by_number.GAME,b'QUST'))
        for title,vr,environment in runs:
            print(title,flush=True);switched(profile,rows,vr,a.without_headset_parts);flat.scripts(*(again(known) if seen else first(profile,known,a.road)))
            before=runs[len(seen)-1][0]
            def told(line,number):
                print(f'  {time.strftime("%H:%M:%S")} {line}',flush=True)
                if line==flat.SWAP:shelf.lay(before,0);return
                if not line.startswith(SAVED):flat.picture(shots/f'{title}-{number}.png');return
                place=int(line.split()[1]);shelf.keep(title,place)
                if seen and place+1<len(PLACES):shelf.lay(before,place+1)
            said=flat.play(a.profile,a.minutes,told,**environment);seen.append(read(said))
            if flat.DONE not in said:faults.append(f'{title}: the game did not get to the end');break
            if len(seen)>1:faults+=compare(seen[-2],seen[-1],title)
        faults+=[f'flat: {PLACES[n]} was not reached' for n in range(len(PLACES)) if not seen or n not in seen[0] or not seen[0][n]['inside']]
    finally:
        for name,data in held.items():(documents/name).write_bytes(data)
        fresh=[p.name for p in documents.iterdir() if p.name not in there]
        if fresh:print('  new in the game\'s own folder:',fresh)
        if not a.keep:flat.clean()
    print('faults:',faults or 'none');return not faults

if __name__=='__main__':
    if sys.argv[1:2]==['clean']:sys.exit(flat.clean())
    sys.exit(0 if main() else 1)
