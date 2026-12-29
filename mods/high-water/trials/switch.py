"""Can the player step into any trooper? Everybody is a face, clothes, a gun, a place and a state of health. To step into somebody is to trade all five.

python switch.py look|trade|fight [times]        while hold.py holds the game

``look`` tries only whether the player can take over a face. ``trade`` trades again and again and counts what arrived; ``fight`` does so among gators. The family from
the swamp lends its faces, because a face can only be copied from a record that nobody changes.
"""
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1])]
import company
from game import SCRATCH, said
from wild import UNIT, Wild

FACES = [company.SKINNERS + n for n in range(4)]                             # the player begins with the last one, the three mates with the others
PLACE = -10.5, 26.
MORNING, YOUNG = '000806', 0x940


def named(form, name): return f'let {name} := GetFormFromMod "HighWater.esp" "{form & 0xffffff:06X}"\n'


# One body takes over the look of a record. The order matters: another race throws away hair and eyes.
LOOK = '''let rPart := GetRace rFace
SetRace {base} rPart
let iFlags := GetActorBaseFlagsLow {base}
if eval ((GetActorBaseFlagsLow rFace) & 1)
    let iFlags := iFlags | 1
elseif eval (iFlags & 1)
    let iFlags := iFlags - 1
endif
SetActorBaseFlagsLow iFlags {base}
{body}.CopyFaceGenFrom rFace
let rPart := GetHair rFace
SetHair rPart {base}
let rPart := GetEyes rFace
SetEyes rPart {base}
let fLong := GetHairLength rFace
SetHairLength fLong {base}
'''
DECLARED = 'ref rFace\nref rBody\nref rBase\nref rMate\nref rChest\nref rPart\nint iFlags\nfloat fLong'


class Company:
    def __init__(self):
        self.c = Wild('switch')
        self.game = self.c.game
        self.c.arrive('HWMiami', PLACE[0] * UNIT, PLACE[1] * UNIT, 160)
        self.c.do('player.AuxVarSetFlt "*HWEyeLasts" 0\nplayer.AuxVarErase "*HWEyeAt"\n' + self.c.find(MORNING, 'rMod') + 'ForceWeather rMod 1')

    def do(self, body): return self.game.run(body, DECLARED)

    def wear(self, face, mate=None):
        """The player, or a mate, takes over a face."""
        body, start = ('player', 'let rBase := GetFormFromMod "FalloutNV.esm" "000007"\n') if mate is None else ('rMate', f'let rMate := player.AuxVarGetRef "*HWTrader" {mate}\nlet rBase := rMate.GetBaseObject\n')
        return self.do(start + named(face, 'rFace') + LOOK.format(base='rBase', body=body) + f'{body}.Update3D')

    def picture(self, name):
        path = SCRATCH / f'look/switch-{name}.jpg'
        self.game.picture(path)


def look(company_of):
    """The player from outside, as each of four people."""
    company_of.do('ToggleFirstPerson 0')
    time.sleep(1)
    company_of.picture('before')
    for n, face in enumerate(FACES):
        started = time.time()
        answer = company_of.wear(face)
        time.sleep(1.5)
        company_of.picture(f'face{n}')
        said(f'face {n}', f'{answer}, asked in {time.time() - started - 1.5:.2f} s, race {company_of.game.ask("GetRace player")}, alive {company_of.game.alive()}')
    company_of.do('ToggleFirstPerson 1')
    time.sleep(1)
    company_of.picture('own-eyes')


# The player and a mate trade what they wear and hold, in three steps with some pictures of the game between them. All in one picture,
# together with new bodies, and the game calls itself until it breaks.
def noted(owner, drawer):
    """Takes everything off and writes it down. A drawer takes things only one after the other, without a gap. The Pip-Boy and its glove
    stay with the player: the game breaks when they are gone."""
    return f'''let rPipBoy := GetFormFromMod "FalloutNV.esm" "015038"
let rGlove := GetFormFromMod "FalloutNV.esm" "025B83"
player.AuxVarErase "*HW{drawer}"
let iSlot := 0
let iThing := 0
while iSlot < 20
    let rThing := {owner}.GetEquippedObject iSlot
    if eval (IsFormValid rThing) && rThing != rPipBoy && rThing != rGlove
        player.AuxVarSetRef "*HW{drawer}" rThing iThing
        let iThing += 1
        {owner}.UnequipItem rThing 0 1
    endif
    let iSlot += 1
loop
'''


def through(drawer, line):
    """One line for each thing in a drawer. A thing that fills two slots is there twice, and the second time nobody has it."""
    return f'''let iSlot := 0
while iSlot < 20
    let rThing := player.AuxVarGetRef "*HW{drawer}" iSlot
    if eval (IsFormValid rThing)
        {line}
    endif
    let iSlot += 1
loop
'''


def given(giver, taker): return f'if eval ({giver}.GetItemCount rThing) > 0\n{giver}.RemoveItemTarget rThing {taker} 1 1\nendif'


OFF = noted('player', 'Mine') + noted('rMate', 'Theirs')
OVER = through('Mine', given('player', 'rMate')) + through('Theirs', given('rMate', 'player'))
ON = through('Theirs', 'player.EquipItem rThing 0 1') + through('Mine', 'rMate.EquipItem rThing 0 1')
BREATH = .12                                                                 # seconds between two steps
PLACES = '''let fX := player.GetPos X
let fY := player.GetPos Y
let fZ := player.GetPos Z
let fWay := player.GetAngle Z
let fToX := rMate.GetPos X
let fToY := rMate.GetPos Y
let fToZ := rMate.GetPos Z
let fToWay := rMate.GetAngle Z
player.SetPosEx fToX fToY fToZ
player.SetAngle Z fToWay
rMate.SetPosEx fX fY fZ
rMate.SetAngleEx 0 0 fWay
'''
HEALTH = '''let fMine := player.GetHealthPercentage
let fTheirs := rMate.GetHealthPercentage
let fMost := (player.GetAV Health) / fMine
player.RestoreAV Health 10000
let fMost := fMost * (1 - fTheirs)
player.DamageAV Health fMost
let fMost := (rMate.GetAV Health) / fTheirs
rMate.RestoreAV Health 10000
let fMost := fMost * (1 - fMine)
rMate.DamageAV Health fMost
'''
DECLARED += '''
ref rThing
ref rPipBoy
ref rGlove
int iSlot
int iThing
float fX
float fY
float fZ
float fWay
float fToX
float fToY
float fToZ
float fToWay
float fMine
float fTheirs
float fMost'''


def mate(n): return f'let rMate := player.AuxVarGetRef "*HWTrader" {n}\n'


class Trade:
    """The player and three mates, and who is who at the moment."""
    def __init__(self, company_of):
        self.its, self.game = company_of, company_of.game
        for n in range(3):
            self.its.do(named(company.SQUAD + n, 'rFace') + f'let rMate := player.PlaceAtMe rFace 1 {150 + 60 * n}\nplayer.AuxVarSetRef "*HWTrader" rMate {n}')
            time.sleep(1.5)
        self.who = [FACES[3], *FACES[:3]]
        said('dressed', [self.its.wear(self.who[0]), *(self.its.wear(self.who[n + 1], n) for n in range(3))])
        time.sleep(2)

    def know(self, body):
        """What can be seen of somebody: place in units, race, hair, health and gun."""
        start, name = ('', 'player') if body == 0 else (mate(body - 1), 'rMate')
        ask = lambda value: self.game.answer(f'{start}{value}', DECLARED)
        base = f'let rBase := GetFormFromMod "FalloutNV.esm" "000007"\n' if body == 0 else 'let rBase := rMate.GetBaseObject\n'
        return {'at': tuple(float(ask(f'SetFunctionValue ({name}.GetPos {axis})')) for axis in 'XYZ'), 'hair': ask(base + 'let rPart := GetHair rBase\nSetFunctionValue rPart'),
                'race': ask(base + 'let rPart := GetRace rBase\nSetFunctionValue rPart'), 'health': round(float(ask(f'SetFunctionValue ({name}.GetHealthPercentage)')), 2),
                'gun': ask(f'let rPart := {name}.GetEquippedObject 5\nSetFunctionValue rPart'), 'dress': ask(f'let rPart := {name}.GetEquippedObject 2\nSetFunctionValue rPart')}

    def step(self, n):
        """The player steps into mate n."""
        self.who[0], self.who[n + 1] = self.who[n + 1], self.who[0]
        both = (named(self.who[0], 'rFace') + 'let rBase := GetFormFromMod "FalloutNV.esm" "000007"\n' + LOOK.format(base='rBase', body='player')
                + named(self.who[n + 1], 'rFace') + 'let rBase := rMate.GetBaseObject\n' + LOOK.format(base='rBase', body='rMate'))
        answers = []
        for part in (HEALTH + OFF, OVER, both + PLACES + 'player.Update3D\nrMate.Update3D', ON):
            answers.append(self.its.do(mate(n) + part))
            time.sleep(BREATH)
        return answers


def compared(before, after, health):
    """What each of the two was against what the other is afterwards: what is the same, and how far the places are apart."""
    near = max(max(abs(a - b) for a, b in zip(old['at'], new['at'])) for old, new in zip(before, after))
    same = {key: all(old[key] == new[key] for old, new in zip(before, after)) for key in ('race', 'hair', 'gun', 'dress')}
    # In a fight people run, and are bitten between the two looks.
    if health: same |= {'place': near < 60, 'health': all(abs(old['health'] - new['health']) < .04 for old, new in zip(before, after))}
    return same, near


def trade(company_of, times, fight=False):
    """Steps from one to the next, and compares. ``fight``: with four young gators on the terrace."""
    trial, right = Trade(company_of), {}
    trial.game.console('tgm')                                                # the camera cannot be hurt, a trooper can
    if fight:
        for n in range(4): trial.its.do(named(YOUNG, 'rFace') + f'let rMate := player.PlaceAtMe rFace 1 {500 + 80 * n} {n}\nrMate.StartCombat player')
        trial.its.do('player.SetWeaponOut 1')
        time.sleep(3)
    else: trial.its.do(mate(0) + 'rMate.DamageAV Health 30')
    for turn in range(times):
        n = turn * 2 % 3
        company_of.game.awake()
        before = trial.know(0), trial.know(n + 1)
        if fight and min(one['health'] for one in before) <= 0:
            said(f'trade {turn + 1} with {n}', 'one of the two is down')
            continue
        answers = trial.step(n)
        if fight: company_of.picture(f'fight{turn}')
        time.sleep(1.2)
        same, near = compared(before, (trial.know(n + 1), trial.know(0)), not fight)
        for key, good in same.items(): right.setdefault(key, []).append(good)
        said(f'trade {turn + 1} with {n}', f'{answers} wrong: {[key for key, good in same.items() if not good]} {near:.0f} units off, health {[one["health"] for one in before]}')
        if turn < 4 and not fight: company_of.picture(f'trade{turn}')
    said('right', {key: f'{sum(good)} of {len(good)}' for key, good in right.items()})
    said('pictures a second', company_of.game.state().get('fps'))


if __name__ == '__main__':
    trial = Company()
    look(trial) if sys.argv[1] == 'look' else trade(trial, int(sys.argv[2]), sys.argv[1] == 'fight')
