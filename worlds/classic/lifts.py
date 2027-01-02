"""The lifts of the old maps. A button on each floor asks where to, and takes the player there.

Open fault, 28 December 2026: in the flat test game the button sets the variable and the main loop answers, but the box
that asks where to never appears. A plain MessageBoxEx did not appear there either. The function behind the box works.
"""
from ..crosscountry.records import sub,rec,ref,glob
from ..crosscountry.dialogue import assign
from .gates import UDF,save
from .rooms import EYE,STEP,heading,place
import numpy as np
BUTTON=r'architecture\urban\hotelroof\hotelelevatorbutton01.nif'
BOX=b'\xf8\xff\xf8\xff\xf0\xff\x08\x00\x08\x00\x10\x00'
SPOT=0x50                                            # where in a floor's block of form numbers its buttons and landings begin
HIGH=80.                                             # a button hangs at this height

class Lifts:
    def __init__(self,key,own,ways,rooms):
        """``own``: the first of a few form numbers. Only lines with two floors that are built will run."""
        self.key,self.own=key,own;self.lines={n:[s for s in stops if s[0] in rooms.floors] for n,stops in ways.lines.items()};self.lines={n:s for n,s in self.lines.items() if len(s)>1};self.rooms=rooms
    def records(self):
        """The variable, the scripts and the buttons, and what stands on each floor."""
        there=self.key+'Lift';scripts=buttons=b'';held={}
        for n,(line,stops) in enumerate(sorted(self.lines.items())):
            name=f'{there}{line}Call';scripts+=rec('SCPT',self.own+0x10+n,sub('EDID',name)+assign(there,self.own,n+1,event=name))
            buttons+=rec('ACTI',self.own+0x40+n,sub('EDID',f'{there}{line}')+sub('OBND',BOX)+sub('FULL','Lift')+sub('MODL',BUTTON)+sub('SCRI',self.own+0x10+n))
            for floor,tile,arrival in stops:
                f=self.rooms.floors[floor];form=f.first+SPOT+2*n;out=place(arrival)-place(tile);yaw=heading(out) if np.linalg.norm(out)>.1 else 0.
                # A lift may stop in a house, which is a cell of its own.
                button, exit_ = f.contents.get(tile, f), f.contents.get(arrival, f)
                held.setdefault(button.name, b'')
                held.setdefault(exit_.name, b'')
                held[button.name] += ref(form, self.own+0x40+n, tuple(button.spot(place(tile)) + [0, 0, HIGH]), yaw, persist=True, name=f'{there}{line}{floor[0]}{floor[1]}')
                held[exit_.name] += ref(form+1, 0x34, tuple(exit_.spot(place(arrival)) + [0, 0, EYE]), yaw, persist=True, name=self.landing(line, floor))
        return glob(there,self.own),scripts,buttons,held
    def landing(self,line,floor):return f'{self.key}Lift{line}{floor[0]}{floor[1]}Out'
    def functions(self,data,names):
        """What happens when a button is pushed, and when a floor is chosen. ``names``: what each floor is called."""
        there=self.key+'Lift';said=''
        for n,(line,stops) in enumerate(sorted(self.lines.items())):
            choices='|'.join(names[floor] for floor,_,_ in stops)
            said+=f'''    {'if' if n==0 else 'elseif'} {there} == {n+1}
        MessageBoxExAlt (CompileScript "FCWorlds/{there}{line}.txt") "Lift|{choices}|Stay here"
'''
            goes=''.join(f"    {'if' if m==0 else 'elseif'} fcButton == {m}\n        player.MoveTo {self.landing(line,floor)}\n" for m,(floor,_,_) in enumerate(stops))
            save(data,UDF,f'{there}{line}','int fcButton\nbegin function {fcButton}\n'+goes+'    endif\nend')
        save(data,UDF,there,'begin function {}\n'+said+('    endif\n' if said else '')+f'    set {there} to 0\nend')
