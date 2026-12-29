"""The second run, filmed: python second.py [fight] [blows] [specials] [endings] [bell] [save]. Without a name it does all of them, in this order."""
import sys, time
from ring_room import *
from wire import stop
def mark(): return len(LOG.read_text(errors='replace'))
def said(since): return LOG.read_text(errors='replace')[since:]
def fights(): return number('player.AuxVarGetFlt "*FCRing"') == 1
def begin(a=0, b=1, rivals=(0, 0), introduced=False):
    ask(f'fight {a} {b}')
    time.sleep(.4)
    if not introduced:
        ask('skip')
    [ask(f'rival {k} {on}') for k, on in enumerate(rivals)]
def type_(who, run, then):
    ask(f'type {who} {run}')
    time.sleep(then)
def spoken(since): return [line for line in said(since).splitlines() if 'says' in line or 'breaks off' in line or 'not said' in line or 'missing' in line]
def over():
    ask('stop')
    time.sleep(.8)

def fight():
    """Two rivals at it for a while, then one of them is nearly beaten, and the other one finds the keys."""
    begin(0, 1, (1, 1), introduced=True)
    with Film('fight'):
        time.sleep(55)
        ask('rival 1 0')
        ask('end 0')
        since = mark()
        began = time.time()
        while time.time() - began < 25 and 'conclude' not in said(since): time.sleep(.1)
        ask('rival 0 0')
        time.sleep(3)
        type_(0, 'fdp', 11)
    print('fight', spoken(0), flush=True)
    over()

def blows():
    """Each blow from its own distance, then the same one against a guard, a duck and a jump."""
    since = mark()
    begin()
    time.sleep(2.2)
    with Film('blows'):
        ask('hold 0 f .5')
        time.sleep(.9)
        for run in ('p', 'pp', 'h', 'dh', 'ffh', 'dbh', 'bfp'):
            ask('health 1 100')
            type_(0, run, 3.4 if run in ('ffh', 'dbh') else 2.2)
            ask('hold 0 f .45')
            time.sleep(.7)
        for held in 'gd':
            ask(f'hold 1 {held} 1.8')
            time.sleep(.3)
            type_(0, 'h', 2.2)
        ask('hold 1 u .1')
        time.sleep(.12)
        type_(0, 'dh', 1.6)
    print('blows', said(since), flush=True)
    over()

def specials():
    """What only one of the four can do: free, ducked, guarded, and from both sides."""
    for name, who, run in (('behind', 0, 'dbp'), ('cold', 1, 'dfp'), ('steam', 2, 'bfh'), ('shot', 3, 'dfp')):
        since = mark()
        begin(who, (who + 1) % 4)
        time.sleep(2.2)
        with Film(name):
            type_(0, run, 3.2)
            ask('health 1 100')
            ask('hold 1 d 1.6')
            type_(0, run, 3.0)
            ask('hold 1 g 1.6')
            type_(0, run, 2.8)
        print(name, said(since), flush=True)
        over()

ENDINGS = {'verdict': (0, 1, 'fdp', 10), 'butchery': (1, 2, 'ddh', 13), 'hotwater': (2, 0, 'dfp', 12), 'claim': (3, 1, 'bfh', 14), 'childhood': (2, 3, 'dug', 13), 'apology': (3, 0, 'bbg', 20)}
def endings():
    for name, (a, b, run, seconds) in ENDINGS.items():
        since = mark()
        begin(a, b)
        time.sleep(2.2)
        ask('hold 0 f .5')
        time.sleep(.8)
        for blow in ('p', 'p', 'h'):
            type_(0, blow, 1.6)
            ask('hold 0 f .35')
            time.sleep(.5)
        ask('end 0')
        with Film(name):
            type_(0, 'p', 3.6)
            type_(0, run, seconds)
        print(name, [line for line in said(since).splitlines() if 'ending' in line or 'missing' in line or 'instead' in line], 'still fights' if fights() else 'over', spoken(since), flush=True)
        over()

def bell():
    """As a player uses it: ring, choose, fight, be right and be wrong."""
    def answer(words, then=1.2):
        ask(f'answer {words}')
        time.sleep(then)
    def ring():
        print('rings', do('let rBell := BuildRef (GetModIndex "FCRing.esp") 2067', 'rBell.Activate player', refs='ref rBell\n'))
        time.sleep(3)
    def settled():
        for _ in range(60):
            if not fights():
                break
            time.sleep(.5)
        time.sleep(2.5)
    def purse(): return number('player.GetItemCount (BuildRef 0 15)'), number('player.AuxVarGetFlt "_FCRingSpeakers"')
    print('caps', do('let rCaps := BuildRef 0 15', 'player.AddItem rCaps 100', refs='ref rCaps\n'), do('player.SetPos X -20', 'player.SetPos Y -480', 'player.SetAngle Z 180', 'player.SetAngle X 25'))
    time.sleep(.8)
    before = {key: number(what) for key, what in HOW.items()}
    print('purse', purse())
    ring()
    answer('Not today')
    print('went away', before == {key: number(what) for key, what in HOW.items()}, before)
    ring()
    answer('Settle a matter')
    answer('Agnes')
    answer('Deacon', .3)
    ask('rival 1 0')
    ask('skip')
    time.sleep(3)
    print('fight', fights(), purse())
    ask('end 0')
    ask('hold 0 f .5')
    time.sleep(.8)
    type_(0, 'p', 3.6)
    type_(0, 'fdp', 6)
    settled()
    shot('right', 1280)
    print('right', purse(), flush=True)
    answer('Good')
    ring()
    answer('Settle a matter')
    answer('Deacon')
    answer('Wick', .3)
    ask('rival 1 0')
    ask('skip')
    time.sleep(3)
    print('fight', fights(), purse())
    ask('end 1')
    ask('hold 1 f 1')
    time.sleep(1.3)
    type_(1, 'p', 3.6)
    type_(1, 'fdp', 6)
    settled()
    shot('wrong', 1280)
    print('wrong', purse(), flush=True)
    answer('I accept')
    print('as before', before == {key: number(what) for key, what in HOW.items()})

HOW = {'x': 'player.GetPos X', 'y': 'player.GetPos Y', 'turn': 'player.GetAngle Z', 'first': 'IsPC1stPerson', 'idles': 'GetNumericINISetting "bDisableAutoVanityMode:General"', 'held': 'GetPlayerControlsDisabled 1 1 1 1 1 1 1', 'away': 'player.AuxVarGetFlt "_FCRingAway"', 'fights': 'player.AuxVarGetFlt "*FCRing"'}
def save():
    """A save made in the middle of a fight, and loaded: whoever dies wakes up in the last save."""
    def how(): return {key: number(what) for key, what in HOW.items()}
    do('SetGodMode 0', 'player.SetPos X 40', 'player.SetPos Y -330', 'player.SetAngle Z 31')
    time.sleep(.5)
    print('before', how())
    begin()
    time.sleep(1)
    print('saved', do('Autosave'))
    time.sleep(3)
    print('while', how(), flush=True)
    do('player.Kill')
    time.sleep(14)
    up(60)
    quiet()
    print('loaded', how())
    shot('loaded')

# the boxes for beginners come late
enter()
do('SetGodMode 1', 'player.SetPos X 40', 'player.SetPos Y -330')
time.sleep(20)
quiet()
for part in sys.argv[1:] or ('fight', 'blows', 'specials', 'endings', 'bell', 'save'):
    print('---', part, time.strftime('%H:%M:%S'), flush=True)
    globals()[part]()
print('the plugin says', [line for line in said(0).splitlines() if 'FAILED' in line or 'missing' in line or 'instead' in line or 'not said' in line])
stop()
(WIRE / 'end').touch()
