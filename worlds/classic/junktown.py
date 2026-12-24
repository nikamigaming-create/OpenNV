"""Junktown's own business: who belongs to whom, Killian's shop, and what happens between the conversations.

The conversations come from ``speech``. This is what the old maps' scripts did around them, written anew for New Vegas:
the man who comes for Killian, the bug and the tape, the raid on the casino, and the price on Killian's head.
"""
import re,textwrap
from . import owned
from ..crosscountry.records import sub,rec,ref,P,u
from .speech import OWN

TOWN='fallout-1'
MAPS=('junkkill','junkcsno','junkent')
CASINO={'gizmo','izo','gizguard','gengambl','hdealer','saul','boxguard','shark'}
SKULZ={'vinnie','sherry','genskulz','victor'}
STILL={'crashrm','hslots','brahmin'}
FOLLOW=0x119230
# What the shop always has besides what stood on the old shelves.
STOCK=(('Stimpak',8),('Ammo10mm',120),('Ammo12Ga',40),('Ammo44magnum',24),('Weap10mmPistol',2),('WeapKnife',2),('NukaCola',6),('ArmorLeather',1),('Ammo308',40))
SHOP=0x47f

class Junktown:
    STILL,SHOP=STILL,SHOP
    def __init__(self,speech,folk,own):
        self.s,self.folk,self.own=speech,folk,own;self.k=speech.key;self.people=[];self.chest=own|0x380060;self.box=own|0x380061;self.quest=own|0x380062;self.where={}
        self.sides={n:own|0x380050+i for i,n in enumerate(('Town','Casino','Skulz'))};self.stock=[];self.map='';self.s_maps={};self.voices={'kenji':[(0x2d,0,'any')]};self.next=own|0x380800;self.serials={}
    def heard(self,script,voice):self.voices.setdefault(script,[]).append(voice)
    def side(self,script):return 'Casino' if script in CASINO else 'Skulz' if script in SKULZ else 'Town'
    def ranks(self,script):
        """The factions somebody with this script belongs to."""
        return [self.s.faction(script),self.sides[self.side(script)]]
    def stand(self,form,script,xyz,yaw,kind):
        """A reference that keeps its name, so that events can find it."""
        self.s_maps.setdefault(self.map,[]).append(script);n=self.serials.get(script,0);self.serials[script]=n+1;name=f'{self.k}Who_{script}'+(str(n+1) if n else '');i=self.next;self.next+=1
        extra=sub('XMRC',self.chest) if script=='killian' else b''
        self.people.append(ref(i,form,xyz,yaw,name=name,persist=True,kind=kind,extra=extra));self.where[name]=(i,xyz,yaw,script);return name
    def names(self,script):return [n for n,w in self.where.items() if w[3]==script]
    def extra(self):
        """The assassin, the chest behind the counter and the places things happen."""
        k=self.k;(_,(x,y,z),_yaw,_s)=self.where[k+'Who_killian'];folk=self.folk
        thug=dict(art='art/critters/hmlthraa.frm',inventory=[dict(pid=10,quantity=1),dict(pid=40,quantity=1)],serial=0)
        form,_=folk.person(thug,'Kenji',k+'_kenji',False,dict(face='whitem',seed=21,hair=0x2a185,tint=(30,22,18),suit=0x20423),[self.s.faction('kenji')])
        door=self.where[k+'Who_jtgengrd4'][1] if k+'Who_jtgengrd4' in self.where else (x,y-700,z)
        self.people.append(ref(self.next,form,(door[0]+90,door[1]+60,door[2]),180,name=k+'Who_kenji',persist=True,kind='ACHR',flags=0x800));self.where[k+'Who_kenji']=(self.next,door,180,'kenji');self.next+=1
        goods=dict(self.stock)
        for name,n in STOCK:
            f=folk.items.get(name)
            if f:goods[f]=goods.get(f,0)+n
        goods[0xf]=2000
        box=rec('CONT',self.box,sub('EDID',k+'KillianStock')+sub('OBND',bytes(12))+sub('FULL','Killian\'s stock')+sub('MODL','Clutter\\Junk\\MilkCrate.NIF')+b''.join(sub('CNTO',P('<Ii',f,n)) for f,n in goods.items())+sub('DATA',P('<Bf',2,0)))
        self.people.append(ref(self.chest,self.box,(x,y,z-900),name=k+'KillianChest',persist=True))
        gx,gy,gz=self.where[k+'Who_gizguard'][1]
        for n,(a,b) in enumerate(((-150,-260),(0,-300),(150,-260),(300,-300))):
            self.people.append(ref(self.next,0x34,(gx+a,gy+b,gz+10),0,name=f'{k}Raid{n}',persist=True));self.next+=1
        return box
    def records(self,model):
        """Items, sides and the journal page. ``model`` finds a stock record's picture by its name."""
        k,s=self.k,self.s;misc=b''
        for pid,(form,ed,title) in s.own_items.items():
            misc+=rec('MISC',form,sub('EDID',ed)+sub('OBND',P('<6h',-4,-4,-1,4,4,1))+sub('FULL',title)+sub('MODL',model[{56:'dogtag',57:'bug',104:'tape'}[pid]])+sub('DATA',P('<if',5,.2)))
        facts=b''
        for name,i in self.sides.items():
            facts+=rec('FACT',i,sub('EDID',f'{k}Side{name}')+sub('FULL','Junktown' if name=='Town' else 'Gizmo\'s casino' if name=='Casino' else 'The Skulz')+sub('XNAM',P('<IiI',i,0,2))+sub('DATA',bytes([1,1,0,0])))
        page=sub('EDID',k+'Junktown')+sub('FULL','Junktown')+sub('DATA',P('<BB2xf',1,60,0))+b''.join(sub('INDX',P('<H',n)) for n in (10,100))
        for n,words,who in GOALS:
            page+=sub('QOBJ',n)+sub('NNAM',words)
            if k+'Who_'+who in self.where:page+=sub('QSTA',P('<IB3x',self.where[k+'Who_'+who][0],0))
        return misc,facts,rec('QUST',self.quest,page)
    def functions(self,save):
        """The town's running script and the one that keeps what conversations ask about up to date."""
        k,s=self.k,self.s;v=lambda n,start=0:(s.var(n,start),k+n)[1];L=lambda script,n:v(f'L_{script}_{n}');M=lambda where,n:v(f'M_{where}_{n}');G=lambda n:v(f'G{n}');X=lambda n:v('X_'+n)
        say=lambda script,file,n:s.bark(script,file,n)
        kenji,killian,gizmo,izo,lars=(k+'Who_'+n for n in ('kenji','killian','gizmo','izo','lars'));gang=self.names('gizguard');guards=self.names('jtgengrd');stage,raid,seen=v('KenjiStage'),v('Raid'),v('Seen')
        shifts='\n'.join(f'    set {k}{n} to {k}{"Dice" if kind=="Dice" else "Ten"} - ({-by})' if by<0 else f'    set {k}{n} to {k}{"Dice" if kind=="Dice" else "Ten"} + {by}' for n,(kind,by) in s.shifts.items())
        save(k+'Mind',f'''
float fcShare
int fcRoll
begin function {{}}
    set {v('Armed')} to player.IsWeaponOut
    set {v('Sneaking')} to player.IsSneaking
    set {v('Dice')} to 1 + GetRandomPercent
    let fcRoll := GetRandomPercent
    let fcRoll := fcRoll / 10
    set {v('Ten')} to 1 + fcRoll
{shifts}
    let fcShare := player.GetHealthPercentage
    set {v('Health',100)} to 100 * fcShare
    set {v('Hurt')} to (1 - fcShare) * 40
    if {k}Hurt < 1
        set {k}Hurt to 0
    endif
    set {v('Purse')} to player.GetItemCount Caps001
    let fcRoll := GameDaysPassed
    set {v('Third')} to fcRoll % 3
    set {v('Charm',50)} to 25 + 5 * (player.GetAV Charisma) + {G(155)}
    if {v('Due')} > 0
        let fcRoll := {k}Due
        player.AddItem Caps001 fcRoll
        set {k}Due to 0
    elseif {k}Due < 0
        let fcRoll := 0 - {k}Due
        player.RemoveItem Caps001 fcRoll
        set {k}Due to 0
    endif
    if {v('Heal')} == 1
        player.RestoreAV Health 2000
        player.RestoreAV PerceptionCondition 100
        player.RestoreAV EnduranceCondition 100
        player.RestoreAV LeftAttackCondition 100
        player.RestoreAV RightAttackCondition 100
        player.RestoreAV LeftMobilityCondition 100
        player.RestoreAV RightMobilityCondition 100
        set {k}Heal to 0
    elseif {k}Heal == 2
        player.RestoreAV RadiationRads 1000
        set {k}Heal to 0
    endif
end''')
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
def register(k,save,title):
    """Start both loops with the game. What conversations ask about has to be right while one is open."""
    save('NVSE/Plugins/Scripts','ln_FCFallout1Town',f'''
if IsModLoaded "FCFallout1.esp"
    ref mind = CompileScript "FCWorlds/{k}Mind.txt"
    ref town = CompileScript "FCWorlds/{k}Junk.txt"
    if eval IsFormValid mind
        SetGameMainLoopCallback mind 1 15 3
    else
        PrintToConsole "{k} mind did not compile"
    endif
    if eval IsFormValid town
        SetGameMainLoopCallback town 1 20 1
    else
        PrintToConsole "{k} town did not compile"
    endif
endif''')
GOALS=((10,'Look for Killian Darkwater in his store at the north end of Junktown.','killian'),(20,'Stop the man who came to kill Killian.','kenji'),(30,'Talk to Killian.','killian'),
 (40,'Get proof against Gizmo. Carry the recorder and make him talk, or slip the bug into his pocket.','gizmo'),(50,'Take the proof to Killian.','killian'),(60,'Go to Lars, by the gate.','lars'),
 (70,'Help Lars and his men take Gizmo\'s casino.','gizmo'),(80,'Gizmo wants Killian dead. Bring his dog tags as proof.','killian'),(90,'Take the dog tags to Gizmo.','gizmo'))

def recordings(talk,script):
    """Lines of one script that the old game has spoken words for: {(message file, number): the recording}."""
    sounds={n.replace('/','\\').rsplit('\\',1)[-1][:-4]:n for a in owned.archives(talk.campaign) for n in a.files if 'speech' in n and n.endswith('.acm')};raw=owned.read(talk.campaign,f'text\\english\\dialog\\{script}.msg')
    rows=re.findall(r'\{(\d+)\}\s*\{([^}]*)\}\s*\{[^}]*\}',raw.decode('cp1252')) if raw else [];return {(talk.files.index(script)+1,int(n)):sounds[s.strip().lower()] for n,s in rows if s.strip().lower() in sounds}

def speak(talk,junk,data,esp,box=None):
    """Run every conversation in town and write the scripts around them. Answers the records to add to the plugin."""
    import json
    from ..crosscountry import records as R
    models={}
    for src in R.sources():
        for i,row in src.named(b'MISC'):
            for name,form in (('dogtag',0x123054),('bug',0x22109),('tape',0x6ca30)):
                if i==form and name not in models:models[name]=dict(row)[b'MODL'].strip(b'\0').decode('cp1252')
        break
    box=box or junk.extra();done=[]
    for stem in MAPS:
        for script in dict.fromkeys(s for s in junk.voices if s!='kenji'):
            if script not in done and script in junk.s_maps.get(stem,()):done.append(script);talk.talk(script,stem,recorded=recordings(talk,script))
    def save(folder,name,text):
        path=data/folder/(name+'.txt');path.parent.mkdir(parents=True,exist_ok=True);made=textwrap.dedent(text).strip()
        if len(made)>24000 or any(len(l)>440 for l in made.splitlines()):raise ValueError(name)
        path.write_bytes((made+'\n').replace('\n','\r\n').encode('cp1252'))
    junk.functions(lambda name,text:save('NVSE/user_defined_functions/FCWorlds',name,text));register(talk.key,save,'')
    misc,facts,page=junk.records(models);raw=(R.DATA/R.ESP).read_bytes();greeting=next(list(R.fields(R.body(raw,fl,p,n))) for t,i,fl,p,n,_ in R.records(raw,tops=(b'DIAL',)) if t==b'DIAL' and i==0xc8)
    out=talk.records(greeting);out['FACT']+=facts;out['QUST']+=page;out['MISC']=misc;out['CONT']=box;junk.box_=box
    (data.parent/'voices.json').write_text(json.dumps(dict(esp=esp,campaign=talk.campaign,lines=talk.lines,voices=junk.voices,files=talk.files,spoken=[[*k,v] for s in junk.voices for k,v in recordings(talk,s).items()]),indent=0),encoding='utf8')
    print('  Junktown:',dict(talk.count),len(talk.vars),'remembered,',len({(a[1],a[2]) for a in talk.lines}),'different lines; not carried over:',dict(talk.lost.most_common(14)),flush=True)
    return out

def keep(junk,folder,before,own):
    """Remember who stands where, so that the words can be changed without building the country again."""
    import pickle
    names='people chest box quest where sides stock next voices map s_maps serials box_'.split()
    (folder/'junktown.pickle').write_bytes(pickle.dumps(dict(state={n:getattr(junk,n) for n in names},ranks=dict(junk.s.factions),items=junk.folk.items,before=before,own=own)))

def again(campaign=TOWN):
    """Only the conversations and the town's scripts, put into the world that is already built: a few seconds."""
    import pickle,struct
    from types import SimpleNamespace
    from .build import BOOKS,output,plugin
    from ..crosscountry.records import group
    from .people import THINGS
    from .speech import Speech
    from .source import EXPORT
    esp,key=BOOKS[campaign][:2];data=output(campaign);was=pickle.loads((EXPORT/campaign/'junktown.pickle').read_bytes());talk=Speech(campaign,key,was['own'],was['items'],THINGS);talk.factions.update(was['ranks'])
    junk=Junktown(talk,SimpleNamespace(items=was['items']),was['own']);junk.__dict__.update(was['state']);out=speak(talk,junk,data,esp,junk.box_);raw=(data/esp).read_bytes();p=24+struct.unpack_from('<I',raw,4)[0];head=raw[:p];parts=[];seen=set()
    while p<len(raw):
        size,=struct.unpack_from('<I',raw,p+4);tag=raw[p+8:p+12].decode();body=raw[p+24:p+size];p+=size;seen.add(tag)
        if tag in out:body=was['before'].get(tag,b'')+out[tag]
        parts.append(group(tag,0,body))
    assert set(out)<=seen,set(out)-seen
    last,=struct.unpack_from('<I',head,24+6+8);(data/esp).write_bytes(plugin(b''.join(parts),max(last,(talk.info&0xffffff)+1),f'{BOOKS[campaign][2]} | An optional road out of The Waste. Made from your own copy of the game.'))
    return talk,junk
if __name__=='__main__':again()
