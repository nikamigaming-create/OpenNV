"""The rusted plates on the doors of the working houses. The door itself is the game's own; see notices.py for the plates."""
import math
from .notices import MARKS

# Outward yaw relative to the door, then across, up and out from its pivot, width and height that are free there. The faces lie 0.3
# to 0.55 units off a real plane. The blank hotel door has no other number plate to contradict ours.
PLANE={
    'clinic':(90,0,112,.16,76,39),
    'pump':(-90,-65,118,6.34,67,34),
    'motel':(-90,0,121,3.34,28,32),
    'court':(90,21,121,1.34,32,21),
    'station':(-89.83,88,15,-4.54,66,34),
    'intake':(180,-131,30,17.5,54,33),
}
# District, main room or side street, shell, what the plate says.
LABELS=(
 (1,-1,'pump','D & V','electric'),
 (1,0,'station','crew','bunks'),
 (1,1,'clinic','blood','donors'),
 (1,2,'clinic','high','voltage'),
 (2,-1,'motel','6'),
 (2,0,'motel','3'),
 (2,1,'motel','8'),
 (2,2,'pump','9 mile','towing'),
 (3,-1,'station','night','office'),
 (3,1,'intake','no','drinking'),
 (3,2,'station','Mesa','signal'),
 (4,0,'clinic','seed','exchange'),
 (4,1,'intake','sump','04'),
 (5,0,'pump','parcel','inspection'),
 (5,2,'pump','dead','letters'),
 (6,-1,'intake','relief','station'),
 (6,0,'clinic','infirmary','24 hours'),
 (6,1,'pump','ship','stores'),
 (7,-1,'clinic','mine','rescue'),
 (8,-1,'court','motor','records'),
 (8,0,'pump','wrecker','bay'),
 (8,2,'pump','triage','walk in'),
)

def marks():
    for j,(n,idx,shell,*words) in enumerate(LABELS):
        yield MARKS+j,f'ink{n}{idx+1}',n,idx,shell,words

def stamp(scene):
    for i,_,n,idx,shell,_ in marks():
        if n!=scene.r.number:continue
        x,y,z,yaw=scene.entry[1] if idx<0 else scene.shops[idx]['door']
        turn,u,h,d,w,height=PLANE[shell]
        outside=yaw+turn
        s,c=math.sin(math.radians(outside)),math.cos(math.radians(outside))
        # The game's plate is 50 units by 30, and thin: its little arrow and word stand half a unit in front of it.
        scene.stat(i,x-c*u+s*d,y+s*u+c*d,z+h,(outside+180)%360,scale=min(w/50,height/30))
