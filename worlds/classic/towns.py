"""What all towns of the old games share: who talks where, their voices, and the loop that keeps their memories true.

The conversations come from ``speech``. A town whose old scripts have been written anew for New Vegas adds its own part,
as ``junktown`` does. In all others people talk, trade insults and remember, and the quest list follows.
"""
import json,pickle,re,struct,textwrap
import time
from types import SimpleNamespace
from ..crosscountry.records import body,fields,records
from . import intcode,owned,quests
from .deaths import Deaths
from .handling import MACHINE,Handling
from .happening import Happening
from .speech import TITLES

class Towns:
    """The towns in which nothing but talk and the quest list has been carried over. ``STILL`` are scripts without anybody to talk to, ``SHOP`` what
    a shopkeeper deals in, and ``LOOPS`` its running scripts with the frames
    between two runs and what they run in."""
    STILL, SHOP, LOOPS = (), 0, (('Quests', 60, 1),)
    def __init__(self,speech):
        self.s=speech;self.map='';self.maps={};self.voices={}
    def ranks(self,script):
        """The factions somebody with this script belongs to. Conversations find their owner by the first."""
        program=intcode.program(self.s.campaign,script);return [self.s.faction(script)] if program and any(intcode.way_in(program,p) for p in ('talk_p_proc','destroy_p_proc')) else []
    def heard(self,script,voice):
        """Somebody with this script stands here and has this voice."""
        here=self.maps.setdefault(self.map,[]);self.voices.setdefault(script,[])
        if script not in here:here.append(script)
        if voice not in self.voices[script]:self.voices[script].append(voice)
    def stand(self, form, script, xyz, yaw, kind, flags=0, home=None):
        """The name events know somebody by, or nothing when they are placed like everybody else."""
    def story(self,save):
        """What happens around the conversations, as scripts, and the records that needs."""
        return quests.write(self.s,save)

def mind(s,save,charm=None):
    """The loop that keeps what conversations ask about up to date. ``charm`` is the variable for what people have heard of the player."""
    k=s.key;v=lambda n,start=0:(s.var(n,start),k+n)[1]
    shifts='\n'.join(f'    set {k}{n} to {k}{"Dice" if kind=="Dice" else "Ten"} - ({-by})' if by<0 else f'    set {k}{n} to {k}{"Dice" if kind=="Dice" else "Ten"} + {by}' for n,(kind,by) in s.shifts.items())
    # Every title holds from its own mark up to the next higher one.
    karma=v('G0') if s.campaign=='fallout-2' else None;marks=[*TITLES.items()] if karma else [];titles='\n'.join(f'    let {v(f"G{n}")} := '+' && '.join(([f'{karma} >= {low}' if low>=0 else f'{karma} >= (0 - {-low})'] if low is not None else [])+([f'{karma} < {above}' if above>=0 else f'{karma} < (0 - {-above})'] if above is not None else [])) for (n,low),above in zip(marks,[None]+[m for _,m in marks]))
    stats='\n'.join(f'    set {k}Stat{n} to player.GetAV {name}' for n,name in enumerate(('Strength','Perception','Endurance','Charisma','Intelligence','Agility','Luck')) if f'{k}Stat{n}' in s.vars)
    if k + 'NegativeIntelligence' in s.vars:
        stats += f'\n    let {k}NegativeIntelligence := 0 - (player.GetAV Intelligence)'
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
    set {v('Charm',50)} to 25 + 5 * (player.GetAV Charisma){' + '+v(charm) if charm else ''}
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
{titles}
{stats}
end''')

def recordings(talk,script):
    """Lines of one script that the old game has spoken words for: {(message file, number): the recording}."""
    sounds={n.replace('/','\\').rsplit('\\',1)[-1][:-4]:n for a in owned.archives(talk.campaign) for n in a.files if 'speech' in n and n.endswith('.acm')};raw=owned.read(talk.campaign,f'text\\english\\dialog\\{script}.msg')
    rows=re.findall(r'\{(\d+)\}\s*\{([^}]*)\}\s*\{[^}]*\}',raw.decode('cp1252')) if raw else [];return {(talk.files.index(script)+1,int(n)):sounds[s.strip().lower()] for n,s in rows if s.strip().lower() in sounds}

def register(k,esp,loops,listens,save):
    """Start the loops with the game, and listen for deaths and for what the player handles."""
    starts='\n'.join(f'''
    ref fc{name} = CompileScript "FCWorlds/{k}{name}.txt"
    if eval IsFormValid fc{name}
        SetGameMainLoopCallback fc{name} 1 {frames} {when}
    else
        PrintToConsole "{k} {name} did not compile"
    endif''' for name,frames,when in loops)
    save(f'ln_{esp[:-4]}Town',f'if IsModLoaded "{esp}"{starts}\n    ref fcDead = CompileScript "FCWorlds/{k}Dead.txt"\n    SetEventHandler "OnDeath" fcDead\n    ref fcHit = CompileScript "FCWorlds/{k}Hit.txt"\n    SetEventHandler "OnHit" fcHit "second"::PlayerRef\n{listens}\nendif')

def speak(talk,places,data,esp,handling,stage):
    """Run every conversation of all ``places`` and write the scripts around them. Answers the records to add to the plugin."""
    from .target import greeting
    voices={};things=handling.speakers();talk.speakers={script:forms for script,(_,forms) in things.items() if forms}
    for script in talk.speakers:places[-1].map=things[script][0];places[-1].heard(script,MACHINE)
    started=last=time.monotonic()
    for place in places:
        for where,scripts in place.maps.items():
            for script in scripts:
                if script in voices:continue
                before=time.monotonic()
                talk.talk(script,where,recorded=recordings(talk,script))
                voices[script]=[]
                now=time.monotonic()
                if now-last>20 or now-before>5:
                    print(f'  dialogue: {len(voices)} scripts, {len(talk.lines)} lines in {now-started:.1f}s, last {where}/{script} {now-before:.1f}s', flush=True)
                    last=now
        for script,heard in place.voices.items():voices[script]=list(dict.fromkeys(voices.get(script,[])+heard))
    def save(folder,name,text):
        path=data/folder/(name+'.txt');path.parent.mkdir(parents=True,exist_ok=True);made=textwrap.dedent(text).strip()
        width = max(map(len, made.splitlines()), default=0)
        if len(made) > 24000 or width > 440:
            raise ValueError(f'{name} exceeds native limits ({len(made)} characters, longest line {width})')
        path.write_bytes((made+'\n').replace('\n','\r\n').encode('cp1252'))
    from . import timers
    timed = {}

    def function(name, text):
        save('NVSE/user_defined_functions/FCWorlds', name, text)
        if name.startswith(talk.key + 'On_') and name.endswith('_timed_event'):
            script = name.removeprefix(talk.key + 'On_').removesuffix('_timed_event')
            timed[talk.files.index(script) + 1] = name
    stories=[place.story(function) for place in places];first={}
    for place in places:
        for where,scripts in place.maps.items():
            for script in scripts:
                if script not in talk.speakers:first.setdefault(script,where)
    listens=handling.write(function,esp,stage);loops=Happening(talk,stage,{script for place in places for script in getattr(place,'MOVED',())}).write(function);Deaths(talk).write(first.items(),function);mind(talk,function,'G155' if talk.campaign=='fallout-1' else None)
    timers.write(talk, function, timed)
    register(talk.key,esp,[('Mind',15,3),*loops,*(l for place in places for l in place.LOOPS)],listens,lambda name,text:save('NVSE/Plugins/Scripts',name,text))
    out=talk.records(greeting())
    for story in stories:
        for tag,raw in story.items():out[tag]=out.get(tag,b'')+raw
    (data.parent/'voices.json').write_text(json.dumps(dict(esp=esp,campaign=talk.campaign,lines=talk.lines,voices=voices,files=talk.files,spoken=[[*k,v] for s in voices for k,v in recordings(talk,s).items()]),indent=0),encoding='utf8')
    print('  talk:',dict(talk.count),len(talk.vars),'remembered,',len({(a[1],a[2]) for a in talk.lines}),'different lines; not carried over:',dict(talk.lost.most_common(14)),flush=True)
    return out

def keep(talk,places,handling,stage,folder,items,before):
    """Remember who stands where, so that the words can be changed without building the country again."""
    state=[(type(place),{n:v for n,v in vars(place).items() if n not in ('s','folk')}) for place in places]
    (folder/'talk.pickle').write_bytes(pickle.dumps(dict(places=state,ranks=dict(talk.factions),items=items,before=before,own=talk.own,handled=(handling.known,handling.forms),stage=stage)))

def numbered(talk,plugin):
    """Every variable of a finished plugin keeps its number: scripts and saved games know it by that."""
    for tag,number,flags,at,size,_ in records(plugin,tops=(b'GLOB',)):
        if tag!=b'GLOB' or not 0x381000<=number&0xffffff<0x3a0000:continue
        row=dict(fields(body(plugin,flags,at,size)));name=row[b'EDID'].rstrip(b'\0').decode('cp1252')
        talk.vars[name]=number,struct.unpack('<f',row[b'FLTV'])[0];talk.var_names[number]=name

def again(campaign):
    """Only the conversations and the towns' scripts, put into the world that is already built."""
    from . import by_number,waiting
    from .build import BASE,BOOKS,GAME,described,output,plugin
    from ..crosscountry.records import group
    from .people import THINGS
    from .speech import Speech
    from .target import notes
    esp,key=BOOKS[campaign][:2];data=output(campaign)
    was=pickle.loads((notes(campaign)/'talk.pickle').read_bytes())
    if not hasattr(was['stage'], 'brought'):
        raise ValueError(f'{campaign} predates actor creation. Rebuild the land before refreshing quest scripts.')
    talk=Speech(campaign,key,was['own'],was['items'],THINGS);talk.factions.update(was['ranks']);places=[]
    numbered(talk,(data/esp).read_bytes());waiting.wake(data)
    for kind,state in was['places']:
        place=kind.__new__(kind);place.__dict__.update(state,s=talk,folk=SimpleNamespace(items=was['items']));places.append(place)
    handling=Handling(talk,None);handling.known,handling.forms=was['handled'];out=speak(talk,places,data,esp,handling,was['stage']);raw=(data/esp).read_bytes();p=24+struct.unpack_from('<I',raw,4)[0];head=raw[:p];parts=[];seen=set()
    while p<len(raw):
        size,=struct.unpack_from('<I',raw,p+4);tag=raw[p+8:p+12].decode();body=raw[p+24:p+size];p+=size;seen.add(tag)
        if tag in out:body=was['before'].get(tag,b'')+out[tag]
        parts.append(group(tag,0,body))
    assert set(out)<=seen,set(out)-seen
    last,=struct.unpack_from('<I',head,24+6+8);(data/esp).write_bytes(plugin(b''.join(parts),max(last,(talk.info&0xffffff)+1),described(BOOKS[campaign][2])))
    by_number.rewrite(data,((esp,(data/esp).read_bytes()),),(BASE,(GAME/'Data'/BASE).read_bytes()))
    waiting.wait(data)
if __name__=='__main__':
    import sys
    again(sys.argv[1])
