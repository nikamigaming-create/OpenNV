"""Junktown's own business: who belongs to whom, Killian's shop, and what happens between the conversations.

The conversations come from ``speech``. This is what the old maps' scripts did around them, written anew for New Vegas:
the man who comes for Killian, the bug and the tape, the raid on the casino, and the price on Killian's head.
"""
from collections import defaultdict
from dataclasses import dataclass

from ..crosscountry.records import sub,rec,ref,P
from . import cast, houses
from .source import place
from .towns import Towns

TOWN='fallout-1'
MAPS=('junkkill','junkcsno','junkent')
CASINO={'gizmo','izo','gizguard','gengambl','hdealer','saul','boxguard','shark'}
SKULZ={'vinnie','sherry','genskulz','victor'}
# Whom the scripts below move, and the maps that only the old raid needs. Everybody else does what the old scripts say.
MOVED={'kenji','killian','gizmo','izo','lars','gizguard','jtgengrd','junkent','junkkill','junkcas'}
STILL={'crashrm','hslots','brahmin'}
FOLLOW=0x119230
# What the shop always has besides what stood on the old shelves.
STOCK=(('Stimpak',8),('Ammo10mm',120),('Ammo12Ga',40),('Ammo44magnum',24),('Weap10mmPistol',2),('WeapKnife',2),('NukaCola',6),('ArmorLeather',1),('Ammo308',40))
SHOP=0x47f

@dataclass
class Resident:
    """A named reference and its starting place, kept for dialogue rebuilds."""
    number: int
    xyz: tuple
    script: str
    home: tuple | None


def entrance(rooms, home):
    """The two landings of the first ordinary street door."""
    for way in home.exits:
        if way.door not in rooms.leads:
            continue
        other, street, _ = rooms.leads[way.door]
        if other in rooms.street_doors:
            return street, rooms.leads[other][1], way.to.tile
    raise ValueError((home.name, 'no street door'))


def gathering(rooms, casino, gizmo):
    """Four street markers on walkable ground at the casino entrance."""
    if casino is None:
        x, y, z = gizmo.xyz
        return [(x + dx, y - 300, z) for dx in (-150, 0, 150, 300)]
    street, _, start = entrance(rooms, casino)
    land = casino.parent
    free = set(land.x.walkable) - land.homes.keys()
    tiles = [start]
    for tile in tiles:
        for other in houses.neighbours(tile):
            if other in free and other not in tiles:
                tiles.append(other)
        if len(tiles) >= 4:
            break
    return [(*land.spot(place(tiles[i % len(tiles)]))[:2], street[2]) for i in range(4)]


class Junktown(Towns):
    STILL, MOVED, SHOP, LOOPS = STILL, MOVED, SHOP, (('Junk', 20, 1),)

    def __init__(self, speech, folk, own):
        super().__init__(speech)
        self.folk, self.own = folk, own
        self.k = speech.key
        self.fixed = defaultdict(bytearray)
        self.chest = own | 0x380060
        self.box = own | 0x380061
        self.quest = own | 0x380062
        self.where = {}
        self.sides = {n: own | (0x380050 + i) for i, n in enumerate(('Town', 'Casino', 'Skulz'))}
        self.stock = []
        self.shop = None
        self.voices = {'kenji': [(0x2d, 0, 'any')]}
        self.next = own | 0x380800
        self.serials = {}

    def side(self, script):
        if script in CASINO:
            return 'Casino'
        return 'Skulz' if script in SKULZ else 'Town'

    def ranks(self,script):
        """The factions somebody with this script belongs to."""
        return [self.s.faction(script),self.sides[self.side(script)]]

    def put(self, home, record):
        """Keep persistent references with their house, or on the land."""
        self.fixed[home.name if home else None] += record

    def stand(self, form, script, xyz, yaw, kind, flags=0, home=None):
        """Give people their old numbers in map order, wherever they live."""
        n = self.serials.get(script, 0) + 1
        self.serials[script] = n
        name = f'{self.k}Who_{script}' + (str(n) if n > 1 else '')
        number = self.next
        self.next += 1
        extra = sub('XMRC', self.chest) if script == 'killian' else b''
        self.put(home, ref(number, form, xyz, yaw, name=name, persist=True,
                           kind=kind, extra=extra, flags=flags))
        self.where[name] = Resident(number, xyz, script, home.name if home else None)
        return number

    def names(self, script):
        return [name for name, who in self.where.items() if who.script == script]

    def prepare(self, rooms, held):
        """Place the last references before the cell records are written."""
        homes = {room.name: room for room in rooms.rooms}
        killian = self.where[self.k + 'Who_killian']
        gizmo = self.where[self.k + 'Who_gizmo']
        shop = homes[killian.home] if killian.home else None
        casino = homes[gizmo.home] if gizmo.home else None
        x, y, z = killian.xyz
        door = entrance(rooms, shop)[1] if shop else (x, y - 700, z)
        self.assassin(shop, door)
        self.shop = self.stock_box()
        self.put(shop, ref(self.chest, self.box, (x, y, z - 900),
                           name=self.k + 'KillianChest', persist=True))
        for n, at in enumerate(gathering(rooms, casino, gizmo)):
            self.put(None, ref(self.next, 0x34, at, name=f'{self.k}Raid{n}', persist=True))
            self.next += 1
        for floor, raw in self.fixed.items():
            held[floor] = held.get(floor, b'') + raw
        self.fixed.clear()

    def assassin(self, shop, door):
        """Kenji waits disabled on the shop's inside landing."""
        k, folk = self.k, self.folk
        thug = dict(art='art/critters/hmlthraa.frm', serial=0,
                    inventory=[dict(pid=10, quantity=1), dict(pid=40, quantity=1)])
        star = cast.everybody()[TOWN, 'kenji'][0]
        form, _ = folk.person(thug, 'Kenji', k + '_kenji', False, star, [self.s.faction('kenji')])
        self.stand(form, 'kenji', door, 180, 'ACHR', 0x800, shop)

    def stock_box(self):
        """The merchant container linked to Killian by XMRC."""
        k, folk = self.k, self.folk
        goods = dict(self.stock)
        for name, n in STOCK:
            form = folk.items.get(name)
            if form:
                goods[form] = goods.get(form, 0) + n
        goods[0xf] = 2000
        stock = sub('EDID', k + 'KillianStock') + sub('OBND', bytes(12))
        stock += sub('FULL', "Killian's stock") + sub('MODL', 'Clutter\\Junk\\SuitCase01.NIF')
        stock += b''.join(sub('CNTO', P('<Ii', form, n)) for form, n in goods.items())
        return rec('CONT', self.box, stock + sub('DATA', P('<Bf', 2, 0)))

    def story(self,save):
        """The scripts around the conversations, and the records they need: items, sides, the journal page and the shop's stock."""
        self.functions(save);k,s=self.k,self.s
        facts=b''
        for name,i in self.sides.items():
            facts+=rec('FACT',i,sub('EDID',f'{k}Side{name}')+sub('FULL','Junktown' if name=='Town' else 'Gizmo\'s casino' if name=='Casino' else 'The Skulz')+sub('XNAM',P('<IiI',i,0,2))+sub('DATA',bytes([1,1,0,0])))
        page=sub('EDID',k+'Junktown')+sub('FULL','Junktown')+sub('DATA',P('<BB2xf',1,60,0))+b''.join(sub('INDX',P('<H',n)) for n in (10,100))
        for n,words,who in GOALS:
            page+=sub('QOBJ',n)+sub('NNAM',words)
            if k + 'Who_' + who in self.where:
                page += sub('QSTA', P('<IB3x', self.where[k + 'Who_' + who].number, 0))
        return dict(FACT=facts,QUST=rec('QUST',self.quest,page),CONT=self.shop)
    def variable(self, name):
        self.s.var(name)
        return self.k + name

    def world(self, n):
        self.s.world(n)
        return f'{self.k}G{n}'

    def local(self, where, n):
        self.s.place(where, n)
        return f'{self.k}M_{where}_{n}'

    def together(self, one, other):
        return f'(Call (CompileScript "FCWorlds/{self.k}SameSpace.txt") {one} {other})'

    def distance(self, who):
        return f'(Call (CompileScript "FCWorlds/{self.k}Distance.txt") player {who})'

    def fight(self, rows, target):
        return '\n'.join(f'        if eval !({who}.GetDead) && {self.together(who, target)}\n'
                         f'            {who}.StartCombat {target}\n'
                         '        endif' for who in rows)

    def functions(self, save):
        """The town's running script and what it calls."""
        killian, gizmo, lars = (self.names(script)[0] for script in ('killian', 'gizmo', 'lars'))
        casino = [gizmo, *self.names('izo'), *self.names('gizguard')]
        guards = self.names('jtgengrd')
        stage, raid, seen = map(self.variable, ('KenjiStage', 'Raid', 'Seen'))
        self.meeting(save, self.names('kenji')[0], killian, stage, seen)
        self.proof(save, killian, casino, raid)
        self.raid(save, killian, casino, lars, guards, raid)
        self.law(save, killian, lars, guards, raid)

    def meeting(self, save, kenji, killian, stage, seen):
        """Run the ambush where Killian is, including when he is indoors."""
        k, say = self.k, self.s.bark
        M, G = self.local, self.world
        together, distance = self.together, self.distance
        save(k+'Junk',f'''
int fcTalk
int fcHere
begin function {{}}
    let fcTalk := MenuMode 1009
    if fcTalk
        return
    endif
    let fcHere := {together('player', killian)}
    if eval fcHere && !(player.IsInInterior)
        let fcHere := {distance(killian)} < 9000
    endif
    if eval {seen} == 0 && fcHere
        set {seen} to 1
        StartQuest {k}Junktown
        SetObjectiveDisplayed {k}Junktown 10 1
    endif
    ; The man who comes for Killian, once the player has met him.
    if eval {stage} == 0 && fcHere && {M('junkkill',5)} == 1 && {G(39)} == 0 && !({killian}.GetDead)
        set {M('junkkill',5)} to 2
        set {stage} to 1
        {kenji}.Enable
        {kenji}.RemoveFromFaction WastelanderFaction
        SetObjectiveCompleted {k}Junktown 10 1
        SetObjectiveDisplayed {k}Junktown 20 1
    elseif eval {stage} == 1 && fcHere && {together(kenji, killian)}
        {kenji}.SayTo {killian} {say('kenji',510,103)}
        {kenji}.StartCombat {killian}
        {killian}.StartCombat {kenji}
        set {stage} to 2
    elseif {stage} == 2
        if eval {killian}.GetDead
            set {stage} to 4
        elseif eval {kenji}.GetDead
            set {stage} to 3
            set {M('junkkill',2)} to 1
            player.RewardXP 160
            SetObjectiveCompleted {k}Junktown 20 1
            SetObjectiveDisplayed {k}Junktown 30 1
        elseif eval !({kenji}.IsInCombat) && {together(kenji, killian)}
            {kenji}.StartCombat {killian}
        endif
    endif
    Call (CompileScript "FCWorlds/{k}Proof.txt")
    Call (CompileScript "FCWorlds/{k}Raid.txt")
    Call (CompileScript "FCWorlds/{k}Law.txt")
end''')

    def proof(self, save, killian, casino, raid):
        """Evidence, the bounty and the outcome of the fight survive a change of cell."""
        k, G = self.k, self.world
        gizmo = casino[0]

        def X(name):
            return self.variable('X_' + name)

        save(k+'Proof',f'''
int fcPay
begin function {{}}
    if eval {G(36)} == 1 && !(GetObjectiveDisplayed {k}Junktown 40)
        SetObjectiveCompleted {k}Junktown 30 1
        SetObjectiveDisplayed {k}Junktown 40 1
    endif
    if eval {G(41)} == 0 && !({gizmo}.GetDead) && ({gizmo}.GetItemCount {k}Bug) > 0
        set {G(41)} to 1
        MessageEx "The bug is in Gizmo's pocket."
    endif
    if eval ({G(41)} || {G(42)}) && !(GetObjectiveDisplayed {k}Junktown 50)
        SetObjectiveCompleted {k}Junktown 40 1
        SetObjectiveDisplayed {k}Junktown 50 1
    endif
    if eval {G(104)} == 1 && !(GetObjectiveDisplayed {k}Junktown 60)
        SetObjectiveCompleted {k}Junktown 50 1
        SetObjectiveDisplayed {k}Junktown 60 1
    endif
    if eval {G(39)} == 1 && !(GetObjectiveDisplayed {k}Junktown 80) && !({killian}.GetDead)
        SetObjectiveDisplayed {k}Junktown 80 1
    endif
    if eval {G(37)} == 0 && ({killian}.GetDead)
        set {G(37)} to 1
        set {G(247)} to 1
        set {G(155)} to {G(155)} - 5
        {killian}.AddItem {k}DogTags 1
        if {G(39)} == 1
            SetObjectiveCompleted {k}Junktown 80 1
            SetObjectiveDisplayed {k}Junktown 90 1
        endif
    endif
    let fcPay := {X('payment')}
    if fcPay > 0
        set {X('payment')} to 0
        player.AddItem Caps001 fcPay
        player.RewardXP 240
        SetObjectiveCompleted {k}Junktown 90 1
        CompleteQuest {k}Junktown
        MessageEx "Izo counts out %g caps." fcPay
    endif
    if eval {X('Gizmo_is_angry')} && {self.together(gizmo, 'player')}
        set {X('Gizmo_is_angry')} to 0
        set {G(347)} to 1
{self.fight(casino, 'player')}
    endif
    set {X('show_to_door')} to 0
    if eval {G(38)} == 0 && ({gizmo}.GetDead)
        set {G(38)} to 1
        if {G(104)} == 1
            set {raid} to 4
        endif
    endif
end''')

    def raid(self, save, killian, casino, lars, guards, raid):
        """Meet outside, follow through the door, then confront Gizmo."""
        k, say = self.k, self.s.bark
        M, G, v = self.local, self.world, self.variable
        together, distance = self.together, self.distance
        gizmo = casino[0]
        squad = [lars, *guards[-3:]]
        gather = '\n'.join(f'        {n}.MoveTo {k}Raid{i}' for i, n in enumerate(squad))

        def each(rows, order):
            return '\n'.join(f'        {n}.{order}' for n in rows)

        save(k+'Raid',f'''
begin function {{}}
    if eval {raid} == 0 && {v('S_lars_5')} && {G(104)} == 1 && !({gizmo}.GetDead)
        set {raid} to 1
        SetObjectiveCompleted {k}Junktown 60 1
        SetObjectiveDisplayed {k}Junktown 70 1
        MessageEx "Lars and his men head for Gizmo's casino. Meet them at the door and lead them in."
{gather}
    elseif eval {raid} == 1 && {distance(k+'Raid1')} < 1400
        set {raid} to 2
{each(squad,'AddScriptPackage DefaultFollowPlayerClose')}
    elseif eval {raid} == 2 && {together('player', gizmo)} && {distance(gizmo)} < 3000
        if eval !({lars}.GetDead) && !{together(lars, gizmo)}
            return
        endif
        set {raid} to 3
        {gizmo}.SayTo player {say('gizmo',44,220)}
        ; Everybody shares one faction that never fights its own, so the casino leaves it first.
{each(casino,'RemoveFromFaction WastelanderFaction')}
        SetEnemy {k}SideTown {k}SideCasino 0 0
{each(casino+squad,'SetAV Aggression 1')}
{self.fight(squad, gizmo)}
{self.fight(casino, lars)}
    elseif {raid} == 4
        set {raid} to 5
        set {G(104)} to 2
        set {M('junkent',0)} to 2
        player.AddItem Caps001 500
        player.RewardXP 320
        SetObjectiveCompleted {k}Junktown 70 1
        CompleteQuest {k}Junktown
        if eval !({lars}.GetDead) && {together(lars, 'player')}
            {lars}.SayTo player {say('lars',518,162)}
        endif
        ; Whoever is left on either side puts his gun away.
        SetAlly {k}SideTown {k}SideCasino 0 0
{each(squad,'RemoveScriptPackage')}
{each(squad+casino[1:],'SetAV Aggression 0')}
{each(list(dict.fromkeys([lars,killian,*guards,*casino[1:]])),'StopCombat')}
    endif
end''')

    def law(self, save, killian, lars, guards, raid):
        """Only local witnesses can see a theft or confront the player."""
        k, G, v = self.k, self.world, self.variable
        together = self.together
        folk = [n for n, who in self.where.items()
                if self.side(who.script) == 'Town' and who.script not in ('brahmin', 'kenji', 'junkdog')]
        save(k + 'Witness', f'''
ref rEye
begin function {{rEye}}
    SetFunctionValue 0
    if eval {together('player', 'rEye')} && !(rEye.GetDead)
        if eval (rEye.GetDistance player) < 1500 && (player.GetDetected rEye)
            SetFunctionValue 1
        endif
    endif
end''')
        witnesses = '\n'.join(f'        if eval !(IsFormValid fcEye) && (Call (CompileScript "FCWorlds/{k}Witness.txt") {n})\n'
                              f'            let fcEye := {n}\n'
                              '        endif' for n in folk)
        patrol = '\n'.join(f'        if eval !({n}.GetDead) && !({n}.IsInCombat) && {together(n, "player")}\n'
                           f'            if eval ({n}.GetDistance player) < 1000 && ({n}.GetLOS player)\n'
                           f'                {n}.StartCombat player\n'
                           '            endif\n'
                           '        endif' for n in guards + [killian, lars])
        attacked = '\n'.join(f'        let fcFoe := {n}.GetCombatTarget\n'
                             f'        if eval fcFoe == player && {together(n, "player")}\n'
                             f'            set {G(247)} to 1\n'
                             '        endif' for n in guards + [killian, lars])
        save(k+'Law',f'''
ref fcFoe
ref fcEye
int fcNight
int fcKarma
begin function {{}}
    ; Taking what is the town's costs karma. The first time somebody sees it he says so, after that they fight.
    let fcKarma := player.GetAV Karma
    if eval {v('Watched')} && fcKarma < {v('Karma')} && !(player.IsInCombat) && ({raid} == 0 || {raid} == 5) && {G(247)} == 0
{witnesses}
        if eval IsFormValid fcEye
            set {v('Thefts')} to {k}Thefts + 1
            if {k}Thefts < 2
                MessageEx "%n saw that. Do it again and the whole town is against you." fcEye
            else
                set {G(247)} to 1
                MessageEx "%n saw that. Junktown has had enough of you." fcEye
            endif
        endif
    endif
    set {k}Karma to fcKarma
    set {k}Watched to 1
    ; Whoever attacks one of them has the whole town against him, as it always was.
    if {raid} > 0 && {raid} < 5
        ; A stray shot in the fight at Gizmo's is no crime.
    elseif {G(247)} == 0
{attacked}
    else
{patrol}
    endif
    if {v('S_killian_10')}
        set {k}S_killian_10 to 0
        let fcNight := 1
    endif
    if fcNight
        Call (CompileScript "FCVault/ClockTo.txt") (GameHour + 12)
        MessageEx "You spend the night in Junktown's cell. Killian's men let you out in the morning."
    endif
end''')
GOALS=((10,'Look for Killian Darkwater in his store at the north end of Junktown.','killian'),(20,'Stop the man who came to kill Killian.','kenji'),(30,'Talk to Killian.','killian'),
 (40,'Get proof against Gizmo. Carry the recorder and make him talk, or slip the bug into his pocket.','gizmo'),(50,'Take the proof to Killian.','killian'),(60,'Find Lars at the guards\' post.','lars'),
 (70,'Help Lars and his men take Gizmo\'s casino.','gizmo'),(80,'Gizmo wants Killian dead. Bring his dog tags as proof.','killian'),(90,'Take the dog tags to Gizmo.','gizmo'))
