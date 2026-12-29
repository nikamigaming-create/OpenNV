"""How each kind of door in the old games opens, and what New Vegas needs to know about it."""
import re
from dataclasses import dataclass
from ..crosscountry.records import sub,rec,P
from .nif import Swing
SLIDES=0x10                                          # what the game calls a sliding door
SHUT_OF=.94                                          # how much of its own width or height a sliding door moves

@dataclass(frozen=True)
class Kind:
    """One kind: its name, which way it goes, how long it takes, and the sounds it opens and closes with."""
    title:str
    way:str                                          # turn, aside or up, or empty for what only leads somewhere
    seconds:float
    opening:int
    closing:int
    def swing(self,across,height):
        """The movement, for a door that reaches ``across`` from its hinge and ``height`` up."""
        if self.way=='turn':return Swing(turn=90,seconds=self.seconds)
        return Swing(slide=(0,0,height*SHUT_OF) if self.way=='up' else tuple(float(a)*SHUT_OF for a in across),seconds=self.seconds)

WOOD=Kind('Door','turn',.9,0x7865a,0x7865b)
METAL=Kind('Metal Door','turn',1.2,0x1e840,0x1e841)
VAULT=Kind('Door','up',1.1,0x200a6,0x200a5)
CLIMB=Kind('Way','',0,0x77b3e,0x205f6)
PASSAGE=Kind('Passage','',0,0x178877,0)
KINDS=((r'curtain',Kind('Curtain','aside',.8,0,0)),(r'secret',Kind('Door','aside',1.6,0x2ec4d,0x2ec4e)),(r'trapdr',Kind('Trapdoor','aside',1.,0x7865a,0x7865b)),(r'cover',Kind('Manhole','aside',1.2,0x205f8,0x205f6)),
       (r'gate|fenc|bars|bar2',Kind('Gate','turn',1.2,0x95d30,0x95d31)),(r'v13sec',Kind('Vault Door','aside',2.8,0x200a6,0x200a5)),(r'velev',Kind('Lift','aside',1.2,0x6c090,0x6c091)),(r'vdoor|v13door|acave|brndor',VAULT),(r'wareh|necdoor|ncrdoor|vcdoor|cathdor|flcdoor|door0|door10',METAL))

def kind_of(art):
    """The kind for a picture of the old game."""
    name=art.replace('\\','/').rsplit('/',1)[-1].lower()
    return next((kind for words,kind in KINDS if re.search(words,name)),WOOD)

def record(form,name,kind,mesh,box,title=''):
    """The door itself. ``title`` says what it is called when it leads somewhere."""
    said=sub('EDID',name)+sub('OBND',P('<6h',*box))+sub('FULL',title or kind.title)+sub('MODL',mesh)
    if kind.opening:said+=sub('SNAM',kind.opening)
    if kind.closing:said+=sub('ANAM',kind.closing)
    return rec('DOOR',form,said+sub('FNAM',bytes([0 if kind.way in ('turn','') else SLIDES])))
