"""One flat New Vegas for tests, apart from everything the owner plays.

Makes a Mod Organizer folder of its own out of links, with copies of the test profile's settings and a save folder of its
own, starts the game in a window that needs not be in front, and never leaves it open. A script inside the game does
what is wanted and writes one line at a time into a report. No key is pressed and no focus is taken. Start tests that
use this from a terminal: inside a packaged app the game does not find Steam.
"""
import ctypes as c
import os
import re
import shutil
import subprocess
import sys
import time
from ctypes import wintypes as w
from dataclasses import dataclass
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from wastes.classic import worlds as builder
from wastes.crosscountry import records as R

REAL=Path('D:/TTWVR/Filthy Flashlight')
GAME=Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas')
QA=REAL/'profiles/FC Private Playtest'
HOME=ROOT/'work/flat-game'
STEAM='C:/Program Files (x86)/Steam'      # without it on the PATH the game hands itself back to Steam
PLAIN=('JIP LN Settings','JIP LN NVSE')  # all that the worlds ask for
FIXES=('Stewie Settings','Stewie Tweaks','ShowOff Settings','ShowOff NVSE','JohnnyGuitar Settings','JohnnyGuitar NVSE')  # what most players have as well
TTW=('UIO','kNVSE',*FIXES,*PLAIN,'TTW NVSE','YUPTTW 13.9.1','Tale of Two Wastelands 3.4')
ADDONS=('HonestHearts.esm','OldWorldBlues.esm','LonesomeRoad.esm')
MASTERS={'ttw':R.MASTERS,'new-vegas':('FalloutNV.esm',*ADDONS)}
SETTINGS=('Fallout.ini','FalloutPrefs.ini','FalloutCustom.ini','settings.ini')
REPORT='FCTestSeen.txt'
HERE='FCTest'            # the folder of the test's own functions
TICKS=30                 # 60ths of a second between two steps of a slow script
PACE='Pace'              # the function that calls another one by the clock
BOX=1001                 # the game's number for a message with buttons
DONE='done'
SWAP='swap'
DIED='*FCDied'           # a mark of this start only. The way out of the main menu can count as a load too
CELL=4096                # units
APART=5                  # squares between two towns
GOODSPRINGS=('WastelandNV',-70000,-2000,9000)
MAIN=1013                # the main menu
BEGUN='FCTestBegun'      # the mark that a game got past its beginning
MENU=20                  # the step at which the main menu is there
READ=90                  # the step at which all the messages of the add-ons have been read
CLOSING=300              # seconds that the game of another run may take to close
SETTLED=15               # seconds after which a start counts as one
STARTS=4
LEAVING=5                # seconds a game gets to end by itself. The plain one does not know how

@dataclass(frozen=True)
class World:
    title:str
    plugin:str
    key:str

WORLDS=tuple(World(title,stem+'.esp',key) for (title,stem),key in zip(builder.WORLDS.values(),('FCF1','FCF2')))

def link(path,to):
    subprocess.run(['cmd','/c','mklink','/J',str(path),str(to)],check=True,capture_output=True)

def organizer(target,mods,plugins,functions,starts,size=(1280,720),wishes=()):
    """The folder of the test. ``mods``: name and folder, the one that wins first. ``functions``: the scripts.
    ``starts``: what the game runs by itself, at the main menu (gr_...) or after a load (ln_...). ``wishes``: settings of
    the copied INI files to change, as name and value."""
    if HOME.exists():raise SystemExit(f'{HOME} is left over from another run')
    folder=HOME/'mods';profile=HOME/'profiles'/target
    for path in (folder,profile/'saves',HOME/'overwrite'):path.mkdir(parents=True)
    for name in ('usvfs_x64.dll','usvfs_x86.dll','usvfs_proxy_x64.exe','usvfs_proxy_x86.exe'):shutil.copyfile(REAL/name,HOME/name)
    mods={**mods,**{n:REAL/'mods'/n for n in (TTW if target=='ttw' else PLAIN)}}
    for name,path in mods.items():
        if not Path(path).is_dir():raise SystemExit(f'{path} is missing')
        link(folder/name,path)
    scripts(functions,starts)
    (profile/'modlist.txt').write_text('\n'.join('+'+n for n in ('Test',*mods))+'\n')
    for name in ('plugins.txt','loadorder.txt'):(profile/name).write_text('\n'.join((*MASTERS[target],*plugins))+'\n')
    settings(QA,profile,size,wishes);return profile

def scripts(functions,starts):
    """The test's own mod. It is written anew for each start of the game."""
    test=HOME/'mods/Test/NVSE';shutil.rmtree(test,ignore_errors=True)
    functions={**functions,**{name+PACE:pace(name) for name,text in functions.items() if 'begin function {}' in text}}
    for folder,rows in ((test/'user_defined_functions'/HERE,functions),(test/'plugins/scripts',starts)):
        folder.mkdir(parents=True)
        for name,text in rows.items():(folder/f'{name}.txt').write_text(text)

def settings(source,profile,size,wishes=()):
    """Copies of the settings of a real profile, with a window and private saves."""
    for name in SETTINGS:
        said=(source/name).read_text(encoding='cp1252')
        for key,value in (('bFull Screen',0),('iSize W',size[0]),('iSize H',size[1]),('iPresentInterval',1),*wishes):said=re.sub(rf'(?im)^{key}\s*=.*$',f'{key}={value}',said)
        if name=='Fallout.ini':said=re.sub(r'(?im)^\[General\]\s*$','[General]\nbAlwaysActive=1',said,count=1)      # goes on without being in front
        (profile/name).write_text(said,encoding='cp1252')
    kept=re.findall(r'(?im)^\s*SLocalSavePath\s*=\s*(.*?)[\\/\s]*$',(profile/'Fallout.ini').read_text(encoding='cp1252'))
    if kept!=['__MO_Saves'] or 'LocalSaves=true' not in (profile/'settings.ini').read_text(encoding='cp1252'):raise SystemExit('the test profile does not keep its saves apart')

def clock(name,every,only=''):
    """What sets a function going, again and again: each time as many 60ths of a second have gone by as ``every`` says,
    and with 1 at every frame. ``only``: a mark that the player must carry."""
    lines=[f'let fcScript := CompileScript "{HERE}/{name}{PACE}.txt"',f'player.AuxiliaryVariableSetFloat "*FC{name}" 0',
           f'player.AuxiliaryVariableSetFloat "*FC{name}Every" {(every-1)/60:.3f}','SetGameMainLoopCallback fcScript 1 1 3']
    if only:lines=[f'if eval (player.AuxiliaryVariableGetFloat "{only}") == 1',*lines,'endif']
    return '\n'.join(['ref fcScript',*lines,''])

def pace(name):
    """Calls a function by the clock. Frames cannot be counted: while the screen sleeps, hundreds of them pass in a second."""
    return f'''float fcPassed
begin function {{}}
    let fcPassed := (player.AuxiliaryVariableGetFloat "*FC{name}Passed") + GetSecondsPassed
    if eval fcPassed < (player.AuxiliaryVariableGetFloat "*FC{name}Every")
        player.AuxiliaryVariableSetFloat "*FC{name}Passed" fcPassed
        return
    endif
    player.AuxiliaryVariableSetFloat "*FC{name}Passed" 0
    Call (CompileScript "{HERE}/{name}.txt")
end
'''

def travel(world,x,y,z):
    """The one way to a place that also works from the main menu of the plain game, where coc and cow do nothing."""
    return f'player.MoveToCell {world} {x:.0f} {y:.0f} {z:.0f}'

def towns(plugin,world,most):
    """The squares of one world with the most people in them, far enough apart to be different towns: x, y, and somebody there."""
    raw=Path(plugin).read_bytes();count={};there={};own=None
    for tag,i,flags,at,size,where in R.records(raw,tops=(b'WRLD',)):
        if tag==b'WRLD' and R.text(dict(R.fields(R.body(raw,flags,at,size)))[b'EDID'])==world:own=i
        if tag==b'ACHR' and R.ui(where[1][1])==own:
            place=R.struct.unpack_from('<3f',dict(R.fields(R.body(raw,flags,at,size)))[b'DATA'])
            square=(int(place[0]//CELL),int(place[1]//CELL));there[square]=place;count[square]=count.get(square,0)+1
    chosen=[]
    for x,y in sorted(count,key=count.get,reverse=True):
        if all(max(abs(a-x),abs(b-y))>APART for a,b in chosen):chosen.append((x,y))
        if len(chosen)==most:break
    return [(x,y,there[x,y]) for x,y in chosen]

# A game that did not go through the doctor's house still has its rule that nobody may save.
SAVING=('SetInCharGen 0','EnablePlayerControls')

def beginning(name,every,mods=()):
    """A beginning without a save, as functions and what starts them: into the Mojave, every message read, then ``name``.
    Only a load sets the scripts of the mods going, and the console of the plain game neither saves nor loads. So the
    scripts called ``mods`` are started here."""
    steps=((MENU,travel(*GOODSPRINGS)),(READ,*(f'RunBatchScript "Data/NVSE/plugins/scripts/ln_{mod}.txt"' for mod in mods)),(READ+4,stop('Begin'),*SAVING,f'player.AuxiliaryVariableSetFloat "{BEGUN}" 1',*clock(name,every).splitlines()[1:]))
    return {'Begin':timed('Begin',steps)},{'gr_begin':clock('Begin',TICKS)}

def resuming(name,every):
    """A second start that goes on from a save of the first. ``name`` begins after the load.
    The plain game takes no load from a script, and its main menu no click from one. But whoever dies wakes up in the last
    save of this start. So the game saves once, says SWAP, the test puts the other save in its place, and the player dies."""
    steps=((MENU,travel(*GOODSPRINGS)),(READ,'Autosave'),(READ+8,f'WriteStringToFile "{REPORT}" 1 "{SWAP}"'),(READ+20,f'player.AuxiliaryVariableSetFloat "{DIED}" 1','player.Kill'))
    return {'Die':timed('Die',steps)},{'gr_resume':clock('Die',TICKS),'ln_resume':clock(name,every,DIED)}

class Shelf:
    """Saves put aside, by start and number. The game only ever sees one, under the name it gives its own."""
    def __init__(self,saves):self.saves,self.kept=saves,saves.parent/'kept'
    def keep(self,title,number):
        for kind in ('fos','nvse'):
            (self.kept/title).mkdir(parents=True,exist_ok=True);shutil.copyfile(self.saves/f'autosave.{kind}',self.kept/title/f'{number}.{kind}')
    def lay(self,title,number):
        for old in self.saves.glob('*'):old.unlink()
        for kind in ('fos','nvse'):shutil.copyfile(self.kept/title/f'{number}.{kind}',self.saves/f'autosave.{kind}')

def timed(name,steps,quiet=None):
    """A function that takes each step at its own moment, and says OK to whatever the game explains after
    ``quiet`` steps. Without ``quiet`` it is a beginning: no box comes before the main menu is there, and once the way into
    the world is taken nothing counts until that menu is gone."""
    count=f'*FC{name}'
    rows=['float fcStep','int fcIn','int fcPlace','ref fcScript','begin function {}',
          *((f'    if eval (player.AuxiliaryVariableGetFloat "{count}") >= {MENU} && (MenuMode {MAIN})','        return','    endif') if quiet is None else ()),
          f'    let fcStep := 1 + player.AuxiliaryVariableGetFloat "{count}"',f'    player.AuxiliaryVariableSetFloat "{count}" fcStep',
          f'    if fcStep > {MENU if quiet is None else quiet}',*('        '+l for l in ANSWERED),'    endif']
    for at,*lines in steps:rows+=[f'    if fcStep == {at}',*('        '+l for l in lines),'    endif']
    return '\n'.join([*rows,'end',''])

def stop(name):return f'SetGameMainLoopCallback (CompileScript "{HERE}/{name}{PACE}.txt") 0'

# The game explains itself in boxes that stop everything until somebody says OK.
ANSWERED=(f'if eval MenuMode {BOX}','    CloseActiveMenu','endif')

def picture(path):
    """What the game's window shows, even when something lies in front of it."""
    from PIL import Image
    ui=c.WinDLL('user32');gdi=c.WinDLL('gdi32')
    ui.SetProcessDPIAware()                     # or the picture is cut off on a screen with large letters
    for f in (ui.GetWindowDC,gdi.CreateCompatibleDC,gdi.CreateCompatibleBitmap,gdi.SelectObject):f.restype=c.c_void_p
    ui.GetWindowDC.argtypes=[w.HWND];gdi.CreateCompatibleDC.argtypes=[c.c_void_p];gdi.CreateCompatibleBitmap.argtypes=[c.c_void_p,c.c_int,c.c_int];gdi.SelectObject.argtypes=[c.c_void_p]*2
    ui.PrintWindow.argtypes=[w.HWND,c.c_void_p,w.UINT];gdi.GetDIBits.argtypes=[c.c_void_p,c.c_void_p,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT];gdi.DeleteObject.argtypes=gdi.DeleteDC.argtypes=[c.c_void_p];ui.ReleaseDC.argtypes=[w.HWND,c.c_void_p]
    found=[h for h,name in windows() if name.lower().startswith('fallout: new vegas')]
    if not found or ui.IsHungAppWindow(w.HWND(found[0])):return False
    box=w.RECT();ui.GetWindowRect(w.HWND(found[0]),c.byref(box));size=(box.right-box.left,box.bottom-box.top)
    if min(size)<100:return False
    screen=ui.GetWindowDC(found[0]);held=gdi.CreateCompatibleDC(screen);bitmap=gdi.CreateCompatibleBitmap(screen,*size);gdi.SelectObject(held,bitmap);ui.PrintWindow(found[0],held,2)
    head=c.create_string_buffer(R.struct.pack('<IiiHHIIiiII',40,size[0],-size[1],1,32,0,0,0,0,0,0));data=c.create_string_buffer(size[0]*size[1]*4);gdi.GetDIBits(held,bitmap,0,size[1],data,head,0)
    gdi.DeleteDC(held);gdi.DeleteObject(bitmap);ui.ReleaseDC(found[0],screen)
    Image.frombuffer('RGB',size,data.raw,'raw','BGRX',0,1).save(path);return True

def windows():
    """The game's own windows, with the words inside: a message there explains a game that waits."""
    ui=c.WinDLL('user32');own=games();said=[];kind=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def words(h):
        name=c.create_unicode_buffer(300);ui.GetWindowTextW(w.HWND(h),name,300);return name.value
    @kind
    def child(h,_):
        if words(h):said.append((h,'   '+words(h)))
        return True
    @kind
    def each(h,_):
        number=w.DWORD();ui.GetWindowThreadProcessId(w.HWND(h),c.byref(number))
        if number.value in own and ui.IsWindowVisible(w.HWND(h)):said.append((h,words(h) or '(no title)'));ui.EnumChildWindows(w.HWND(h),child,0)
        return True
    ui.EnumWindows(each,0);return said

class Process(c.Structure):
    _fields_=[('size',w.DWORD),('uses',w.DWORD),('number',w.DWORD),('heap',c.c_void_p),('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('name',w.WCHAR*260)]

def processes():
    """Number, parent and name of everything that runs."""
    kernel=c.WinDLL('kernel32');kernel.CreateToolhelp32Snapshot.restype=c.c_void_p;kernel.CloseHandle.argtypes=[c.c_void_p]
    kernel.Process32FirstW.argtypes=kernel.Process32NextW.argtypes=[c.c_void_p,c.POINTER(Process)]
    row=Process(size=c.sizeof(Process));held=kernel.CreateToolhelp32Snapshot(2,0);said=[];more=kernel.Process32FirstW(held,c.byref(row))
    while more:said.append((row.number,row.parent,row.name));more=kernel.Process32NextW(held,c.byref(row))
    kernel.CloseHandle(held);return said

FAMILY=set()             # every process this test has started, itself or through another

def games(anyone=False):
    """The process numbers of the New Vegas this test has started, or of every one that runs. Somebody may want to play."""
    running=processes()
    while fresh:={number for number,parent,_ in running if parent in FAMILY}-FAMILY:FAMILY.update(fresh)
    return {number for number,_,name in running if name=='FalloutNV.exe' and (anyone or number in FAMILY)}

def launch(target,environment):
    """The game's launcher, once it holds. Right after another game was ended Steam turns the first start away."""
    for _ in range(STARTS):
        for _ in range(CLOSING):
            if not games(anyone=True):break
            time.sleep(1)
        else:raise SystemExit('New Vegas is already open')
        game=subprocess.Popen([sys.executable,'-B','-u',str(ROOT/'tests/usvfs_launch.py'),str(HOME),str(GAME),target],env=environment,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);FAMILY.clear();FAMILY.add(game.pid)
        end=time.time()+SETTLED
        while game.poll() is None and time.time()<end:games();time.sleep(.1)     # looks often, to know the game by its parents
        if game.poll() is None:return game
        print('  turned away:',game.stdout.read()[-200:].strip(),flush=True)
    raise SystemExit('New Vegas does not start')

def play(target,minutes,told,**environment):
    """Start the game, pass on every line of its report as it comes, and never leave the game open."""
    report=GAME/REPORT;report.unlink(missing_ok=True);said=[];open_=[];looks=0
    around=dict(os.environ,PATH=STEAM+';'+os.environ['PATH'],**environment)
    game=launch(target,around)
    end=time.time()+minutes*60
    try:
        while time.time()<end and game.poll() is None and (not said or said[-1]!=DONE):
            time.sleep(.1);looks+=1
            if looks%3==0 and (now:=windows())!=open_:open_=now;print(f'  {time.strftime("%H:%M:%S")} windows: {[n for _,n in now]}',flush=True)
            fresh=report.read_text(errors='replace').splitlines()[len(said):] if report.is_file() else []
            for line in fresh:
                said.append(line)
                if line!=DONE:told(line,len(said))
        for _ in range(LEAVING):
            if game.poll() is not None:break
            time.sleep(1)
    finally:
        if games():print('  still open:',[n for _,n in windows()])
        for number in (*games(),*([game.pid] if game.poll() is None else [])):subprocess.run(['taskkill','/F','/PID',str(number)],capture_output=True)
        report.unlink(missing_ok=True)
    print('launcher:',game.stdout.read()[-600:].strip());return said

JUNCTION=0x400

def unlink(folder):
    """Takes away every link in a folder, and never looks behind one."""
    for entry in os.scandir(folder):
        if entry.stat(follow_symlinks=False).st_file_attributes&JUNCTION:os.rmdir(entry.path)
        elif entry.is_dir(follow_symlinks=False):unlink(entry.path)

def clean(home=HOME):
    """The links first, so that nothing behind them is ever deleted."""
    if (home/'mods').is_dir():unlink(home/'mods')
    for _ in range(20):                         # the game lets go of its files a moment after it has gone
        shutil.rmtree(home,ignore_errors=True)
        if not home.exists():return
        time.sleep(1)
    raise SystemExit(f'{home} could not be removed')
