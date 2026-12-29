"""Film a flight over each finished old world in the running flat game: high over the land, then down over its towns.

    python worlds/tests/film-old-worlds.py new-vegas D:/Mods D:/some/folder
    python worlds/tests/film-old-worlds.py new-vegas D:/Mods D:/some/folder --world FCF1

One film for each world and no other files. The player is the camera: a script inside the game turns collision and the
display off and moves the player along the curve every frame, by the clock.

The game shows the full things only a few squares around the player and rough ones beyond, however slowly one flies, and
it needs time to fetch them. So more squares are kept here than people play with, and the game's own clock runs slower
while the camera is on. The film is played that much faster: in it everything moves as fast as it should.
Start it from a terminal of its own: inside a packaged app the game does not find Steam.
"""
import argparse
import ctypes as c
import subprocess
import sys
import time
from ctypes import wintypes as w
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import flat_game as flat
from flat_game import HERE,REPORT,WORLDS

SIZE=(1920,1080)
FPS=30
MENU=8000        # milliseconds the loaded game gets
ARRIVE=20000     # and a world, to load and settle
READ=700         # between closing one message and the next
HOLD=15000       # and the full land, once the camera hangs at the start. By the slow clock
AWAKE=99999      # seconds without a key before the game shows the player from outside
SLOW=4           # how many times slower the game's clock runs than the film
NEAR=9           # squares along each side of the full land around the player. People play with 5
FAR=(('fBlockLoadDistance','500000.0'),('uGridsToLoad',NEAR),('uExterior Cell Buffer',(NEAR+1)**2))
CUT=2            # seconds before the end at which a film stops: a game that stands still gives no more pictures
HOUR=10

@dataclass(frozen=True)
class Point:
    """A place the camera passes: when, where, and how far it looks down."""
    at:float
    x:float
    y:float
    z:float
    down:float

FLIGHTS={
    # Low over Shady Sands and its garden, across the mountains to Junktown, on to the Hub, and over the hills to the Boneyard.
    'FCF1':(Point(0,112000,147000,4200,16),Point(9,84000,141500,2700,20),Point(15,66000,124500,3700,18),Point(24,57000,96000,8300,17),Point(34,44000,66000,2900,20),Point(39.5,37500,46000,2700,20),
            Point(46,38000,22000,2700,17),Point(52,37500,3000,2800,20),Point(57,34000,-12000,3000,18),Point(63,25000,-24000,6800,17),Point(69,14000,-40000,4400,20)),
    # Low over NCR, across the hills to New Reno and the Sierra depot, and on to Redding.
    'FCF2':(Point(0,122000,-147000,7000,16),Point(9,91000,-141000,4700,20),Point(18,78000,-116000,7600,16),Point(30,60000,-72000,7700,16),Point(40,49000,-40000,3800,20),Point(45,46000,-26000,4300,18),
            Point(50,42000,-12000,6700,17),Point(58,22000,10000,7600,16),Point(67,3000,36000,6900,18),Point(72,-6500,50000,5400,20)),
}

def curve(points):
    """For each stretch between two points the numbers a,b,c,d of a*u^3+b*u^2+c*u+d, u in seconds, for x, y, z, looking
    down and turning. The turn follows the way ahead."""
    t=np.array([p.at for p in points],'f8');way=np.array([(p.x,p.y,p.z,p.down) for p in points],'f8')
    # The speed at a point is that between its neighbours, weighed so that a short stretch counts for more.
    step=np.diff(t)[:,None];slope=np.diff(way,axis=0)/step;speed=np.vstack((slope[:1],(slope[:-1]*step[1:]+slope[1:]*step[:-1])/(step[:-1]+step[1:]),slope[-1:]))
    turn=np.degrees(np.unwrap(np.arctan2(speed[:,0],speed[:,1])))[:,None];spin=np.gradient(turn[:,0],t)[:,None]
    way=np.hstack((way,turn));speed=np.hstack((speed,spin));rise=np.diff(way,axis=0)/step
    a=(speed[:-1]+speed[1:]-2*rise)/step**2;b=(3*rise-2*speed[:-1]-speed[1:])/step
    return t,np.stack((a,b,speed[:-1],way[:-1]),axis=2)

def flight(points):
    """The script lines that put the camera where it has to be at the second fcAt."""
    t,rows=curve(points);said=[]
    for n,row in enumerate(rows):
        said+=[f'{"else" if n else ""}if fcAt < {t[n+1]:g}' if n<len(rows)-1 else 'else',f'    let fcU := fcAt - {t[n]:g}']
        said+=[f'    let {name} := (({a:.6f} * fcU + {b:.6f}) * fcU + {v:.6f}) * fcU + {d:.4f}' for name,(a,b,v,d) in zip(('fcX','fcY','fcZ','fcDown','fcTurn'),row)]
    return ['set fcEnd to '+format(t[-1],'g'),*said,'endif',
            'if fcTurn < 0','    let fcTurn := fcTurn + 360','elseif fcTurn >= 360','    let fcTurn := fcTurn - 360','endif',
            'player.SetPos X fcX','player.SetPos Y fcY','player.SetPos Z fcZ','player.SetAngle X fcDown','player.SetAngle Z fcTurn']

def number(name):return f'player.AuxiliaryVariableGetFloat "*FCFly{name}"'
def keep(name,value):return f'player.AuxiliaryVariableSetFloat "*FCFly{name}" {value}'
def say(words):return f'WriteStringToFile "{REPORT}" 1 "{words}"'

def script(worlds):
    """One function the game calls every frame. A stage goes on when its time is over."""
    stages=[]
    def stage(wait,*lines):stages.append((wait,lines))
    for n,world in enumerate(worlds):
        first=FLIGHTS[world.key][0]
        if n==0:stage(MENU,'Console "tcl"','Console "tm"','Console "tgm"',f'SetNumericGameSetting "fVanityModeAutoDelay" {AWAKE}','SetNumericINISetting "bDisableAutoVanityMode:General" 1')
        stage(1000,flat.travel(world.key,first.x,first.y,first.z))
        stage(ARRIVE,f'set GameHour to {HOUR}',f'Console "sgtm {1/SLOW:g}"')
        stages.append((world,HOLD))
    stage(1500,flat.stop('Fly'),say(flat.DONE),'Console "qqq"')
    rows=['int fcStage','float fcNow','float fcSince','float fcAt','float fcU','float fcEnd','float fcX','float fcY','float fcZ','float fcDown','float fcTurn','float fcFrames','begin function {}',
          f'    let fcStage := {number("Stage")}',f'    let fcNow := (1000 * GetSecondsPassed) + {number("Now")}','    '+keep('Now','fcNow'),f'    let fcSince := fcNow - {number("Start")}',
          f'    if eval (MenuMode {flat.BOX}) && fcNow > {number("Read")}','        '+keep('Read',f'(fcNow + {READ})'),'        CloseActiveMenu','    endif']
    on=[keep('Stage','(fcStage + 1)'),keep('Start','fcNow')]
    for n,(what,lines) in enumerate(stages):
        rows.append(f'    {"else" if n else ""}if fcStage == {n}')
        if isinstance(what,int):rows+=[f'        if fcSince > {what}',*('            '+l for l in (*on,*lines)),'        endif']
        else:
            title=what.key;hold=lines
            rows+=[f'        let fcAt := (fcSince - {hold}) / 1000','        if fcAt < 0','            let fcAt := 0',
                   f'        elseif eval ({number("Frames")}) == 0','            '+say(f'fly {title}'),'        endif',
                   '        if fcAt > 0',f'            let fcFrames := 1 + {number("Frames")}','            '+keep('Frames','fcFrames'),'        endif',
                   *('        '+l for l in flight(FLIGHTS[title])),
                   '        if fcAt > fcEnd',f'            let fcFrames := {number("Frames")}',f'            WriteStringToFile "{REPORT}" 1 "over {title} frames %.0f" fcFrames',
                   '            Console "sgtm 1"','            '+keep('Frames','0'),*('            '+l for l in on),'        endif']
    return '\n'.join([*rows,'    endif','end',''])

def client(window):
    """How much of the window is frame and title: left, top, right and bottom, in points of the screen."""
    ui=c.WinDLL('user32');ui.SetProcessDPIAware();h=w.HWND(window);whole,inside,corner=w.RECT(),w.RECT(),w.POINT(0,0)
    c.WinDLL('dwmapi').DwmGetWindowAttribute(h,9,c.byref(whole),c.sizeof(whole))       # without the shadow, as the camera sees it
    ui.GetClientRect(h,c.byref(inside));ui.ClientToScreen(h,c.byref(corner))
    left,top=corner.x-whole.left,corner.y-whole.top
    return [max(0,v) for v in (left,top,whole.right-whole.left-left-inside.right,whole.bottom-whole.top-top-inside.bottom)]

class Camera:
    """Films the game's window, also when something lies in front of it."""
    def __init__(self,folder):self.folder,self.running=folder,None
    def start(self,name,seconds):
        window=next(h for h,title in flat.windows() if title.lower().startswith('fallout: new vegas'));left,top,right,bottom=client(window)
        view=f'gfxcapture=hwnd={window}:capture_cursor=0:max_framerate={2*FPS}:crop_left={left}:crop_top={top}:crop_right={right}:crop_bottom={bottom},hwdownload,format=bgra,scale={SIZE[0]}:{SIZE[1]},setpts=PTS/{SLOW},fps={FPS},format=yuv420p'
        self.running=subprocess.Popen(['ffmpeg','-hide_banner','-nostdin','-v','error','-y','-filter_complex',view,'-t',f'{seconds:g}','-c:v','libx264','-preset','veryfast','-crf','18','-movflags','+faststart',str(self.folder/name)])
    def wait(self):
        if self.running is None:return
        try:failed=self.running.wait(timeout=60)
        except subprocess.TimeoutExpired:self.running.kill();failed=self.running.wait()      # the window has shown nothing new
        if failed:print('  the film failed')
        self.running=None

# A flight outruns the plain game: it waits for ever for its squares. With the fixes that most players have it does not.
def main():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('target',choices=flat.MASTERS);a.add_argument('mods',type=Path);a.add_argument('films',type=Path)
    a.add_argument('--world',choices=list(FLIGHTS));a.add_argument('--minutes',type=float,default=10);a=a.parse_args()
    mods=a.mods.resolve();worlds=[v for v in WORLDS if a.world in (None,v.key) and (mods/v.title/v.plugin).is_file()]
    if not worlds:raise SystemExit(f'{mods} holds no finished world')
    a.films.mkdir(parents=True,exist_ok=True);camera=Camera(a.films);titles={v.key:v.title for v in worlds}
    def told(line,_):
        print(f'  {time.strftime("%H:%M:%S")} {line}',flush=True)
        kind,key,*_=line.split()
        if kind=='fly':camera.start(f'{titles[key]}.mp4',FLIGHTS[key][-1].at-CUT)
        else:camera.wait()
    try:
        begin,starts=flat.beginning('Fly',1,[name for v in worlds for name in (Path(v.plugin).stem,Path(v.plugin).stem+'Town') if (mods/v.title/f'NVSE/plugins/scripts/ln_{name}.txt').is_file()])
        flat.organizer(a.target,{**{v.title:mods/v.title for v in worlds},**{n:flat.REAL/'mods'/n for n in flat.FIXES}},[v.plugin for v in worlds],{'Fly':script(worlds),**begin},starts,SIZE,FAR)
        said=flat.play(a.target,a.minutes,told)
    finally:
        camera.wait();flat.clean()
    return bool(said) and said[-1]==flat.DONE

if __name__=='__main__':sys.exit(0 if main() else 1)
