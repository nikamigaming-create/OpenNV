"""Tells the player in plain words when xNVSE or JIP LN NVSE is missing.

Without them none of a world's scripts run, so this one check is a quest of the plain game, written here as the game's
own compiled script. The world's running script sets a sign of life every moment. When none has come for a while, the
quest asks for xNVSE's version. In a game without xNVSE that question simply ends the script, so the answer stays 0.
"""
from ..crosscountry.records import sub,rec,P

WAIT=20                      # seconds of play without a sign of life
QUEST_SCRIPT=1
STARTS=0x01                  # the quest runs from the start
BOX=1                        # a message that waits for OK
SHOW_MESSAGE,SECONDS_PASSED,NVSE_VERSION=0x1059,0x100c,0x1400
SILENT,TOLD,EXTENDER=1,2,3   # the script's own numbers
VARIABLES=((SILENT,'silent','f'),(TOLD,'told','s'),(EXTENDER,'extender','s'))
SIGN,NO_JIP,NO_XNVSE=1,2,3   # the forms it names, in this order

def own(n):return next(kind for m,_,kind in VARIABLES if m==n).encode()+P('<H',n)
def shared(n):return b'G'+P('<H',n)
def number(v):return b' '+str(v).encode()
def asked(command):return b' X'+P('<2H',command,0)
def line(command,data):return P('<2H',command,len(data))+data
def let(place,*words):return line(0x15,place+P('<H',len(b''.join(words)))+b''.join(words))
def show(form):return line(SHOW_MESSAGE,P('<H',1)+b'r'+P('<H',form)+bytes(6))
def when(words,then,other=()):
    """if, else and endif. The game wants to know how many lines it may skip."""
    said=b''.join(words);out=[line(0x16,P('<2H',len(then),len(said))+said),*then]
    if other:out+=[line(0x17,P('<H',len(other))),*other]
    return [*out,line(0x19,b'')]
def compiled(rows):
    """The whole script: its name, and one block that runs while the game is played."""
    body=b''.join(rows)+line(0x11,b'')
    return line(0x1d,b'')+line(0x10,P('<HI',0,len(body)-4))+body

def script():
    # From the last step to the first, so that each step takes a turn of its own: the question may end the script.
    return compiled([
        *when((b' '+shared(SIGN),number(1),b' =='),
              [let(shared(SIGN),number(0)),let(own(SILENT),number(0)),let(own(TOLD),number(0))],
              [let(own(SILENT),b' '+own(SILENT),asked(SECONDS_PASSED),b' +')]),
        *when((b' '+own(TOLD),number(1),b' =='),
              [let(own(TOLD),number(2)),*when((b' '+own(EXTENDER),number(0),b' >'),[show(NO_JIP)],[show(NO_XNVSE)])]),
        *when((b' '+own(TOLD),number(0),b' ==',b' '+own(SILENT),number(WAIT),b' >',b' &&'),
              [let(own(TOLD),number(1)),let(own(EXTENDER),number(0)),let(own(EXTENDER),asked(NVSE_VERSION))])])

def source(key):
    """The same script as one reads it in the editor."""
    return f'''scn {key}AliveScript
float silent
short told
short extender
begin GameMode
    if {key}Alive == 1
        set {key}Alive to 0
        set silent to 0
        set told to 0
    else
        set silent to silent + GetSecondsPassed
    endif
    if told == 1
        set told to 2
        if extender > 0
            ShowMessage {key}NeedsJIP
        else
            ShowMessage {key}NeedsNVSE
        endif
    endif
    if told == 0 && silent > {WAIT}
        set told to 1
        set extender to 0
        set extender to GetNVSEVersion
    endif
end'''

def message(form,name,words):return rec('MESG',form,sub('EDID',name)+sub('DESC',words)+sub('INAM',0)+sub('DNAM',BOX))

def records(key,title,first):
    """The quest and all it needs, by kind of record. ``first``: five free forms in a row."""
    sign,no_jip,no_xnvse,run,quest=(first+n for n in range(5));code=script();still='Until then the radios of the road stay silent.'
    said=sub('EDID',key+'AliveScript')+sub('SCHR',P('<4IHH',0,3,len(code),len(VARIABLES),QUEST_SCRIPT,1))+sub('SCDA',code)+sub('SCTX',source(key).replace('\n','\r\n').encode('cp1252'))
    for n,name,kind in VARIABLES:said+=sub('SLSD',P('<I12xB7x',n,kind=='s'))+sub('SCVR',name)
    said+=b''.join(sub('SCRO',i) for i in (sign,no_jip,no_xnvse))
    return dict(GLOB=rec('GLOB',sign,sub('EDID',key+'Alive')+sub('FNAM',b's')+sub('FLTV',P('<f',0))),SCPT=rec('SCPT',run,said),
        MESG=message(no_jip,key+'NeedsJIP',f'{title} needs JIP LN NVSE Plugin, and it is missing or too old. Install it and start the game again. {still}')+
             message(no_xnvse,key+'NeedsNVSE',f'{title} needs xNVSE, and the game runs without it. Install xNVSE and start the game with nvse_loader.exe, or through your mod manager. {still}'),
        QUST=rec('QUST',quest,sub('EDID',key+'AliveQuest')+sub('SCRI',run)+sub('FULL',title+': requirements')+sub('DATA',P('<BB2xf',STARTS,0,1))))
