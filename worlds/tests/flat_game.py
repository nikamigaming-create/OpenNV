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
from wastes.crosscountry import records as R

REAL=Path('D:/TTWVR/Filthy Flashlight')
GAME=Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas')
QA=REAL/'profiles/FC Private Playtest'
HOME=ROOT/'work/flat-game'
STEAM='C:/Program Files (x86)/Steam'      # without it on the PATH the game hands itself back to Steam
PLAIN=('JIP LN Settings','JIP LN NVSE')  # all that the worlds ask for
TTW=('UIO','kNVSE','Stewie Settings','Stewie Tweaks','ShowOff Settings','ShowOff NVSE','JohnnyGuitar Settings','JohnnyGuitar NVSE',*PLAIN,'TTW NVSE','YUPTTW 13.9.1','Tale of Two Wastelands 3.4')
ADDONS=('HonestHearts.esm','OldWorldBlues.esm','LonesomeRoad.esm')
MASTERS={'ttw':R.MASTERS,'new-vegas':('FalloutNV.esm',*ADDONS)}
SETTINGS=('Fallout.ini','FalloutPrefs.ini','FalloutCustom.ini','settings.ini')
REPORT='FCTestSeen.txt'
HERE='FCTest'            # the folder of the test's own functions
TICKS=30                 # frames between two steps of a slow script: half a second at 60 frames
BOX=1001                 # the game's number for a message with buttons
DONE='done'

@dataclass(frozen=True)
class World:
    title:str
    plugin:str
    key:str

WORLDS=(World('Fallout 1 World','FCFallout1.esp','FCF1'),World('Fallout 2 World','FCFallout2.esp','FCF2'))

def link(path,to):
    subprocess.run(['cmd','/c','mklink','/J',str(path),str(to)],check=True,capture_output=True)

def organizer(target,mods,plugins,functions,starts,size=(1280,720),wishes=()):
    """The folder of the test. ``mods``: name and folder, the one that wins first. ``functions``: the scripts.
    ``starts``: what the game runs by itself, at the main menu (gr_...) or after a load (ln_...). ``wishes``: settings of
    the copied INI files to change, as name and value."""
    if HOME.exists():raise SystemExit(f'{HOME} is left over from another run')
    folder=HOME/'mods';profile=HOME/'profiles'/target;test=folder/'Test';runs=test/'NVSE/plugins/scripts';ours=test/'NVSE/user_defined_functions'/HERE
    for path in (runs,ours,profile/'saves',HOME/'overwrite'):path.mkdir(parents=True)
    for name in ('usvfs_x64.dll','usvfs_x86.dll','usvfs_proxy_x64.exe','usvfs_proxy_x86.exe'):shutil.copyfile(REAL/name,HOME/name)
    mods={**mods,**{n:REAL/'mods'/n for n in (TTW if target=='ttw' else PLAIN)}}
    for name,path in mods.items():
        if not Path(path).is_dir():raise SystemExit(f'{path} is missing')
        link(folder/name,path)
    for name,text in functions.items():(ours/f'{name}.txt').write_text(text)
    for name,text in starts.items():(runs/f'{name}.txt').write_text(text)
    (profile/'modlist.txt').write_text('\n'.join('+'+n for n in ('Test',*mods))+'\n')
    for name in ('plugins.txt','loadorder.txt'):(profile/name).write_text('\n'.join((*MASTERS[target],*plugins))+'\n')
    for name in SETTINGS:
        said=(QA/name).read_text(encoding='cp1252')
        for key,value in (('bFull Screen',0),('iSize W',size[0]),('iSize H',size[1]),('iPresentInterval',1),*wishes):said=re.sub(rf'(?im)^{key}\s*=.*$',f'{key}={value}',said)
        if name=='Fallout.ini':said=re.sub(r'(?im)^\[General\]\s*$','[General]\nbAlwaysActive=1',said,count=1)      # goes on without being in front
        (profile/name).write_text(said,encoding='cp1252')
    kept=re.findall(r'(?im)^\s*SLocalSavePath\s*=\s*(.*?)[\\/\s]*$',(profile/'Fallout.ini').read_text(encoding='cp1252'))
    if kept!=['__MO_Saves'] or 'LocalSaves=true' not in (profile/'settings.ini').read_text(encoding='cp1252'):raise SystemExit('the test profile does not keep its saves apart')
    return profile

def clock(name,every,only=''):
    """What sets a function going, again and again. ``only``: a mark that the player must carry."""
    lines=[f'let fcScript := CompileScript "{HERE}/{name}.txt"',f'player.AuxiliaryVariableSetFloat "*FC{name}" 0',f'SetGameMainLoopCallback fcScript 1 {every} 3']
    if only:lines=[f'if eval (player.AuxiliaryVariableGetFloat "{only}") == 1',*lines,'endif']
    return '\n'.join(['ref fcScript',*lines,''])

def stop(name):return f'SetGameMainLoopCallback (CompileScript "{HERE}/{name}.txt") 0'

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

def games():
    """The process numbers of every New Vegas that runs."""
    said=subprocess.run(['tasklist','/fi','imagename eq FalloutNV.exe','/fo','csv','/nh'],capture_output=True,text=True).stdout
    return {int(row.split('","')[1]) for row in said.splitlines() if row.startswith('"')}

def play(target,minutes,told):
    """Start the game, pass on every line of its report as it comes, and never leave the game open."""
    if games():raise SystemExit('New Vegas is already open')
    report=GAME/REPORT;report.unlink(missing_ok=True);said=[];open_=[];looks=0
    around=dict(os.environ,PATH=STEAM+';'+os.environ['PATH'])
    game=subprocess.Popen([sys.executable,'-B','-u',str(ROOT/'tests/usvfs_launch.py'),str(HOME),str(GAME),target],env=around,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    end=time.time()+minutes*60
    try:
        while time.time()<end and game.poll() is None and (not said or said[-1]!=DONE):
            time.sleep(.1);looks+=1
            if looks%10==0 and (now:=windows())!=open_:open_=now;print(f'  {time.strftime("%H:%M:%S")} windows: {[n for _,n in now]}',flush=True)
            fresh=report.read_text(errors='replace').splitlines()[len(said):] if report.is_file() else []
            for line in fresh:
                said.append(line)
                if line!=DONE:told(line,len(said))
        for _ in range(20):
            if game.poll() is not None:break
            time.sleep(1)
    finally:
        # None was open before, so every game that runs now is this test's own.
        if games():print('  still open:',[n for _,n in windows()])
        for number in (*games(),*([game.pid] if game.poll() is None else [])):subprocess.run(['taskkill','/F','/PID',str(number)],capture_output=True)
        report.unlink(missing_ok=True)
    print('launcher:',game.stdout.read()[-600:].strip());return said

def clean(home=HOME):
    """The links first, so that nothing behind them is ever deleted."""
    for path in (home/'mods').glob('*'):
        if os.path.isjunction(path) if hasattr(os.path,'isjunction') else bool(path.lstat().st_file_attributes&0x400):os.rmdir(path)
    for _ in range(20):                         # the game lets go of its files a moment after it has gone
        shutil.rmtree(home,ignore_errors=True)
        if not home.exists():return
        time.sleep(1)
    raise SystemExit(f'{home} could not be removed')
