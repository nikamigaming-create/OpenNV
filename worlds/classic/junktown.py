"""Junktown's own business: who belongs to whom, Killian's shop, and what happens between the conversations.

The conversations come from ``speech``. This is what the old maps' scripts did around them, written anew for New Vegas:
the man who comes for Killian, the bug and the tape, the raid on the casino, and the price on Killian's head.
"""
from ..crosscountry.records import sub,rec,ref,P
from .speech import OWN
from .towns import Towns

TOWN='fallout-1'
MAPS=('junkkill','junkcsno','junkent')
CASINO={'gizmo','izo','gizguard','gengambl','hdealer','saul','boxguard','shark'}
SKULZ={'vinnie','sherry','genskulz','victor'}
STILL={'crashrm','hslots','brahmin'}
FOLLOW=0x119230
# What the shop always has besides what stood on the old shelves.
STOCK=(('Stimpak',8),('Ammo10mm',120),('Ammo12Ga',40),('Ammo44magnum',24),('Weap10mmPistol',2),('WeapKnife',2),('NukaCola',6),('ArmorLeather',1),('Ammo308',40))
SHOP=0x47f

class Junktown(Towns):
    STILL,SHOP,ROOMS,LOOPS=STILL,SHOP,False,(('Junk',20,1),)
    def __init__(self,speech,folk,own):
        super().__init__(speech);self.folk,self.own=folk,own;self.k=speech.key;self.people=[];self.chest=own|0x380060;self.box=own|0x380061;self.quest=own|0x380062;self.where={}
        self.sides={n:own|0x380050+i for i,n in enumerate(('Town','Casino','Skulz'))};self.stock=[];self.shop=None;self.voices={'kenji':[(0x2d,0,'any')]};self.next=own|0x380800;self.serials={}
    def side(self,script):return 'Casino' if script in CASINO else 'Skulz' if script in SKULZ else 'Town'
    def ranks(self,script):
        """The factions somebody with this script belongs to."""
        return [self.s.faction(script),self.sides[self.side(script)]]
    def stand(self,form,script,xyz,yaw,kind):
        """A reference that keeps its name, so that events can find it."""
        n=self.serials.get(script,0);self.serials[script]=n+1;name=f'{self.k}Who_{script}'+(str(n+1) if n else '');i=self.next;self.next+=1
        extra=sub('XMRC',self.chest) if script=='killian' else b''
        self.people.append(ref(i,form,xyz,yaw,name=name,persist=True,kind=kind,extra=extra));self.where[name]=(i,xyz,yaw,script);return name
    def names(self,script):return [n for n,w in self.where.items() if w[3]==script]
    def extra(self):
        """The assassin, the chest behind the counter and the places things happen."""
        k=self.k;(_,(x,y,z),_yaw,_s)=self.where[k+'Who_killian'];folk=self.folk
        thug=dict(art='art/critters/hmlthraa.frm',inventory=[dict(pid=10,quantity=1),dict(pid=40,quantity=1)],serial=0)
        form,_=folk.person(thug,'Kenji',k+'_kenji',False,folk.cast['fallout-1','kenji'],[self.s.faction('kenji')])
        door=self.where[k+'Who_jtgengrd4'][1] if k+'Who_jtgengrd4' in self.where else (x,y-700,z)
        self.people.append(ref(self.next,form,(door[0]+90,door[1]+60,door[2]),180,name=k+'Who_kenji',persist=True,kind='ACHR',flags=0x800));self.where[k+'Who_kenji']=(self.next,door,180,'kenji');self.next+=1
        goods=dict(self.stock)
        for name,n in STOCK:
            f=folk.items.get(name)
            if f:goods[f]=goods.get(f,0)+n
        goods[0xf]=2000
        box=rec('CONT',self.box,sub('EDID',k+'KillianStock')+sub('OBND',bytes(12))+sub('FULL','Killian\'s stock')+sub('MODL','Clutter\\Junk\\SuitCase01.NIF')+b''.join(sub('CNTO',P('<Ii',f,n)) for f,n in goods.items())+sub('DATA',P('<Bf',2,0)))
        self.people.append(ref(self.chest,self.box,(x,y,z-900),name=k+'KillianChest',persist=True))
        gx,gy,gz=self.where[k+'Who_gizguard'][1]
        for n,(a,b) in enumerate(((-150,-260),(0,-300),(150,-260),(300,-300))):
            self.people.append(ref(self.next,0x34,(gx+a,gy+b,gz+10),0,name=f'{k}Raid{n}',persist=True));self.next+=1
        return box
    def models(self):
        """The pictures of the stock things that the bug, the tape and the tags borrow."""
        from .target import sources
        want={'dogtag':0x123054,'bug':0x22109,'tape':0x6ca30};stock={i:dict(row)[b'MODL'].strip(b'\0').decode('cp1252') for i,row in next(sources()).named(b'MISC') if i in want.values()}
        return {name:stock[i] for name,i in want.items()}
    def story(self,save):
        """The scripts around the conversations, and the records they need: items, sides, the journal page and the shop's stock."""
        if self.shop is None:self.shop=self.extra()
        self.functions(save);k,s,model,misc=self.k,self.s,self.models(),b''
        for pid,(form,ed,title) in s.own_items.items():
            misc+=rec('MISC',form,sub('EDID',ed)+sub('OBND',P('<6h',-4,-4,-1,4,4,1))+sub('FULL',title)+sub('MODL',model[{56:'dogtag',57:'bug',104:'tape'}[pid]])+sub('DATA',P('<if',5,.2)))
        facts=b''
        for name,i in self.sides.items():
            facts+=rec('FACT',i,sub('EDID',f'{k}Side{name}')+sub('FULL','Junktown' if name=='Town' else 'Gizmo\'s casino' if name=='Casino' else 'The Skulz')+sub('XNAM',P('<IiI',i,0,2))+sub('DATA',bytes([1,1,0,0])))
        page=sub('EDID',k+'Junktown')+sub('FULL','Junktown')+sub('DATA',P('<BB2xf',1,60,0))+b''.join(sub('INDX',P('<H',n)) for n in (10,100))
        for n,words,who in GOALS:
            page+=sub('QOBJ',n)+sub('NNAM',words)
            if k+'Who_'+who in self.where:page+=sub('QSTA',P('<IB3x',self.where[k+'Who_'+who][0],0))
        return dict(MISC=misc,FACT=facts,QUST=rec('QUST',self.quest,page),CONT=self.shop)
    def functions(self,save):
        """The town's running script and what it calls."""
        k,s=self.k,self.s;v=lambda n,start=0:(s.var(n,start),k+n)[1];L=lambda script,n:v(f'L_{script}_{n}');M=lambda where,n:(s.place(where,n),f'{k}M_{where}_{n}')[1];G=lambda n:(s.world(n),f'{k}G{n}')[1];X=lambda n:v('X_'+n)
        say=lambda script,file,n:s.bark(script,file,n)
        kenji,killian,gizmo,izo,lars=(k+'Who_'+n for n in ('kenji','killian','gizmo','izo','lars'));gang=self.names('gizguard');guards=self.names('jtgengrd');stage,raid,seen=v('KenjiStage'),v('Raid'),v('Seen')
        fight=lambda rows,at,pad:'\n'.join(f'{pad}if eval !({n}.GetDead)\n{pad}    {n}.StartCombat {at}\n{pad}endif' for n in rows)
        save(k+'Junk',f'''
int fcTalk
int fcPay
ref fcFoe
begin function {{}}
    let fcTalk := MenuMode 1009
    if fcTalk
        return
    endif
    if eval {seen} == 0 && (player.GetDistance {killian}) < 9000
        set {seen} to 1
        StartQuest {k}Junktown
        SetObjectiveDisplayed {k}Junktown 10 1
    endif
    ; The man who comes for Killian, once the player has met him.
    if eval {stage} == 0 && {M('junkkill',5)} == 1 && {G(39)} == 0 && !({killian}.GetDead)
        set {M('junkkill',5)} to 2
        set {stage} to 1
        {kenji}.Enable
        {kenji}.RemoveFromFaction WastelanderFaction
        SetObjectiveCompleted {k}Junktown 10 1
        SetObjectiveDisplayed {k}Junktown 20 1
    elseif {stage} == 1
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
        elseif eval !({kenji}.IsInCombat)
            {kenji}.StartCombat {killian}
        endif
    endif
    Call (CompileScript "FCWorlds/{k}Proof.txt")
    Call (CompileScript "FCWorlds/{k}Raid.txt")
    Call (CompileScript "FCWorlds/{k}Law.txt")
end''')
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
    if {X('Gizmo_is_angry')}
        set {X('Gizmo_is_angry')} to 0
        set {G(347)} to 1
{fight([gizmo,izo,*gang],'player','        ')}
    endif
    set {X('show_to_door')} to 0
    if eval {G(38)} == 0 && ({gizmo}.GetDead)
        set {G(38)} to 1
        if {G(104)} == 1
            set {raid} to 4
        endif
    endif
end''')
        squad=[lars]+guards[-3:];casino=[gizmo,izo,*gang];each=lambda rows,order:'\n'.join(f'        {n}.{order}' for n in rows)
        save(k+'Raid',f'''
begin function {{}}
    if eval {raid} == 0 && {v('S_lars_5')} && {G(104)} == 1 && !({gizmo}.GetDead)
        set {raid} to 1
        SetObjectiveCompleted {k}Junktown 60 1
        SetObjectiveDisplayed {k}Junktown 70 1
        MessageEx "Lars and his men head for Gizmo's casino. Meet them at the door and lead them in."
''' +'\n'.join(f'        {n}.MoveTo {k}Raid{i}' for i,n in enumerate(squad))+f'''
    elseif eval {raid} == 1 && (player.GetDistance {k}Raid1) < 1400
        set {raid} to 2
        {gizmo}.SayTo player {say('gizmo',44,220)}
        ; Everybody shares one faction that never fights its own, so the casino leaves it first.
{each(casino,'RemoveFromFaction WastelanderFaction')}
        SetEnemy {k}SideTown {k}SideCasino 0 0
{each(casino+squad,'SetAV Aggression 1')}
{each(squad,'AddScriptPackage DefaultFollowPlayerClose')}
{fight(squad,gizmo,'        ')}
{fight([izo,*gang],lars,'        ')}
        {gizmo}.StartCombat {lars}
    elseif {raid} == 4
        set {raid} to 5
        set {G(104)} to 2
        set {M('junkent',0)} to 2
        player.AddItem Caps001 500
        player.RewardXP 320
        SetObjectiveCompleted {k}Junktown 70 1
        CompleteQuest {k}Junktown
        if eval !({lars}.GetDead)
            {lars}.SayTo player {say('lars',518,162)}
        endif
        ; Whoever is left on either side puts his gun away.
        SetAlly {k}SideTown {k}SideCasino 0 0
{each(squad,'RemoveScriptPackage')}
{each(squad+casino[1:],'SetAV Aggression 0')}
{each(list(dict.fromkeys([lars,killian,*guards,*casino[1:]])),'StopCombat')}
    endif
end''')
        folk=[n for n,w in self.where.items() if self.side(w[3])=='Town' and w[3] not in ('brahmin','kenji','junkdog')]
        save(k+'Law',f'''
ref fcFoe
ref fcEye
int fcNight
int fcKarma
begin function {{}}
    ; Taking what is the town's costs karma. The first time somebody sees it he says so, after that they fight.
    let fcKarma := player.GetAV Karma
    if eval {v('Watched')} && fcKarma < {v('Karma')} && !(player.IsInCombat) && ({raid} == 0 || {raid} == 5) && {G(247)} == 0
''' +'\n'.join(f'        if eval !(IsFormValid fcEye) && !({n}.GetDead) && ({n}.GetDistance player) < 1500 && (player.GetDetected {n})\n            let fcEye := {n}\n        endif' for n in folk)+f'''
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
''' +'\n'.join(f'        let fcFoe := {n}.GetCombatTarget\n        if eval fcFoe == player\n            set {G(247)} to 1\n        endif' for n in guards+[killian,lars])+f'''
    else
''' +'\n'.join(f'        if eval !({n}.GetDead) && !({n}.IsInCombat) && ({n}.GetDistance player) < 1000 && ({n}.GetLOS player)\n            {n}.StartCombat player\n        endif' for n in guards+[killian,lars])+f'''
    endif
    if {v('S_killian_10')}
        set {k}S_killian_10 to 0
        let fcNight := 1
    endif
    if fcNight
        set GameHour to GameHour + 12
        MessageEx "You spend the night in Junktown's cell. Killian's men let you out in the morning."
    endif
    if {v('X_join_tycho')} == 1
        set {k}X_join_tycho to 3
        {k}Who_tycho.SetPlayerTeammate 1
        {k}Who_tycho.AddScriptPackage DefaultFollowPlayerClose
    elseif {k}X_join_tycho == 2
        set {k}X_join_tycho to 0
        {k}Who_tycho.SetPlayerTeammate 0
        {k}Who_tycho.RemoveScriptPackage
    endif
    if {v('X_join_junkdog')} == 1
        set {k}X_join_junkdog to 3
        {k}Who_junkdog.SetPlayerTeammate 1
        {k}Who_junkdog.AddScriptPackage DefaultFollowPlayerClose
    endif
end''')
GOALS=((10,'Look for Killian Darkwater in his store at the north end of Junktown.','killian'),(20,'Stop the man who came to kill Killian.','kenji'),(30,'Talk to Killian.','killian'),
 (40,'Get proof against Gizmo. Carry the recorder and make him talk, or slip the bug into his pocket.','gizmo'),(50,'Take the proof to Killian.','killian'),(60,'Find Lars at the guards\' post.','lars'),
 (70,'Help Lars and his men take Gizmo\'s casino.','gizmo'),(80,'Gizmo wants Killian dead. Bring his dog tags as proof.','killian'),(90,'Take the dog tags to Gizmo.','gizmo'))
