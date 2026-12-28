"""The compiled script that asks for xNVSE and JIP LN NVSE, held against New Vegas's own compiled scripts."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wastes.classic import alive as A
from wastes.crosscountry import records as R

VERONICA=0x1673db        # a timer with an if, an else and a message: every kind of line that ours has
GAME=Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm')

def compiled(form):
    raw=GAME.read_bytes()
    return next(dict(R.fields(R.body(raw,flags,at,size)))[b'SCDA'] for tag,i,flags,at,size,_ in R.records(raw,tops=(b'SCPT',)) if tag==b'SCPT' and i==form)

def veronica():
    """The game's script, said in our own words."""
    timer,event=(kind+R.P('<H',n) for n,kind in ((1,b'f'),(2,b's')))
    told=A.when((b' '+event,A.number(0),b' =='),[A.show(3)])[:-1]
    # Our own scripts have no elseif and no order to somebody else, so these two are written out.
    other=b' '+event+A.number(1)+b' =='
    told+=[A.line(0x18,R.P('<2H',1,len(other))+other),b'\x1c\0'+R.P('<H',2)+R.P('<2H',0x105e,0),A.line(0x19,b'')]
    return A.compiled(A.when((b' '+timer,A.number(0),b' >'),[A.let(timer,b' '+timer,A.asked(A.SECONDS_PASSED),b' -')],
        [*told,A.line(0x1037,R.P('<H',1)+b'r'+R.P('<H',4))]))

def main():
    theirs=compiled(VERONICA);ours=veronica()
    # The game calls its message on the player, with four bytes more in front.
    theirs=theirs.replace(b'\x1c\0\x01\0'+R.P('<H',A.SHOW_MESSAGE),R.P('<H',A.SHOW_MESSAGE))
    if (at:=theirs.find(b'\x10\0'))>=0:theirs=theirs[:at+6]+R.P('<I',len(theirs)-at-14)+theirs[at+10:]
    assert ours==theirs,('\n'+ours.hex(' ')+'\n'+theirs.hex(' '))
    print('ok check-start-check')

if __name__=='__main__':main()
