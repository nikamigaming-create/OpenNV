"""Turn the conversations in the player's own Fallout 1 and 2 into New Vegas dialogue.

Every step of an old conversation becomes a topic, every way through it one response with its conditions, and what it
changes a small compiled script. The words are read from the player's own message files while building: none are here.
"""
import re
from collections import Counter,defaultdict
from .archive import mark
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,group,P,u,ui,glob
from . import owned,wares,intcode as I
from .brought import is_somebody
from .sums import even_out

GREETING,PLAYER,CAPS,HOUR=0xc8,0x14,0xf,0x38
OPS={'==':0,'!=':1,'>':2,'>=':3,'<':4,'<=':5};FLIP={'==':'==','!=':'!=','>':'<','<':'>','>=':'<=','<=':'>='}
# Conditions by number: what somebody is, has and can do.
VALUE,SEX,CARRIES,GLOBAL,MEMBER,IS,CLOCK=14,70,47,74,71,72,18
# Old skills in New Vegas's own list.
SKILL={0:41,1:35,2:34,3:45,4:38,5:35,6:37,7:37,8:42,9:36,10:42,11:35,12:40,13:39,14:43,15:32,16:32,17:44}
# How somebody feels about the player is kept as the old games kept it: a score and three levels. The steps that move
# it are the same in every script, so they are written here once.
def level(s):return ('+',('+',1,('>',s,25)),('>',s,75))
def score(l):return ('+',('*',('-',l,1),37),13)
FEELING={'upreact':10,'downreact':-10,'bigupreact':25,'bigdownreact':-25,'topreact':100,'bottomreact':-100}
STEPS={*FEELING,'get_reaction','reacttolevel','leveltoreact','upreactlevel','downreactlevel'}
# What a result script cannot do. It waits until the talk is over.
PARTY_ADD=next(P('>H',op) for op,(name,*_) in I.OPS.items() if name=='party_add')
LATER={'load_map','move_to','attempt_placement','set_visibility','add_timer_event','rm_timer_event','kill_critter','kill_critter_type','destroy_object','lock','unlock','open','close','attack_setup','critter_dmg','party_add','party_remove','walk_to_tile','reg_walk_to_tile','reg_run_to_tile','reg_walk_to_obj'}
ASIDE={'get_stuff_from_safe','put_stuff_in_safe','sleeping'}

# The old games note how each answer is taken: 49 pleased, 50 even, 51 annoyed. New Vegas has faces and body language for
# the same: a kind of feeling and how strongly it shows.
MOOD={49:(5,35),50:(0,50),51:(1,45)}
# Its own gestures, for the lines that call for one. The rest it chooses by itself from the feeling.
NOD,SHAKE,SHRUG,WARN,LAUGH,SELF_=0x1e60c,0x1e60d,0x89446,0x89439,0x5943c,0x89444
def gesture(text,feeling):
    t=text.lower()
    if re.match(r"(ha[ ,!.]*){2,}|heh",t):return LAUGH
    if re.match(r"(no|nope|nah|never)\b",t):return SHAKE
    if re.match(r"(yes|yeah|yep|sure|right|okay|ok|good|fine|deal)\b",t):return NOD
    if feeling==1 and re.search(r"\b(don't|better|warn\w*|last time|get out|stay away)\b",t):return WARN
    if re.search(r"\b(don't know|no idea|who knows|not sure|dunno|can't say)\b",t):return SHRUG
BORN_WITH=[(('dude',),n) for n in range(7)]
# How much health is missing.
HURT=(('-',('get_critter_stat',('dude',),7),('get_critter_stat',('dude',),35)),)

class Code:
    """A compiled result script: assignments and a few commands, as New Vegas's own conversations store them."""
    def __init__(self):self.refs=[];self.code=b'';self.said=[]
    def ref(self,form):
        if form not in self.refs:self.refs.append(form)
        return self.refs.index(form)+1
    def value(self,e):
        if isinstance(e,int):return f' {e}'.encode() if e>=0 else f' 0 {-e} -'.encode()
        if isinstance(e,float):return f' {e:.4f}'.encode()
        if e[0]=='form':return b' G'+P('<H',self.ref(e[1]))
        return self.value(e[1])+self.value(e[2])+b' '+e[0].encode()
    def put(self,form,e):
        body=self.value(e);self.code+=P('<HHcHH',0x15,5+len(body),b'G',self.ref(form),len(body))+body;self.said.append(('set',form,e))
    def call(self,op,*args,by=None,tail=b''):
        body=P('<H',len(args))+b''.join(P('<cH',b'r',self.ref(a[1])) if isinstance(a,tuple) else P('<ci',b'n',a) for a in args)+tail
        self.code+=(P('<HH',0x1c,self.ref(by)) if by else b'')+P('<HH',op,len(body))+body;self.said.append(('call',op,args))
    def key(self):
        """What makes two of these the same."""
        return bytes(self.code),tuple(self.refs)
    def data(self):
        out=sub('SCHR',P('<4IHH',0,len(self.refs),len(self.code),0,0,1))
        return out+(sub('SCDA',self.code)+sub('SCTX',b'; '+' '.join(k for k,*_ in self.said).encode())+b''.join(sub('SCRO',r) for r in self.refs) if self.code else b'')
    def give(self,form,n):self.call(0x1002 if n>0 else 0x1052,('form',form),abs(n),by=PLAYER)

# Fallout 2 works out at every greeting which title the player's karma has earned: the variable, and from where on it holds.
# The memory loop does that here.
TITLES={37:1000,38:750,39:500,40:250,41:-249,42:-499,43:-749,44:-999,45:None}

MOST = 65536  # Guard runaway paths. The largest observed finite dialogue step has 36,347 endings.

CROWDED = 250  # From so many different outcomes of one step on, the answers ask for themselves whether they are offered.

def held(numbers,n):
    """One of the numbers a game or a map begins with. Those it does not name are 0."""
    return numbers[n] if 0<=n<len(numbers) else 0

FORGOTTEN='forgotten'                                # a value that ways brought together no longer agree on
SUM='$the sum'                                       # stands in a line for a number that only the running game knows

class Speech:
    def __init__(self,campaign,key,own,items,things):
        self.campaign,self.key,self.own=campaign,key,own;self.items,self.things=items,things
        self.vars, self.var_names, self.indexed_bits = {}, {}, set()
        self.dials={};self.moods={};self.queue=[];self.hello=bytearray();self.rest=bytearray();self.others=bytearray();self.lost=Counter();self.lines=[];self.count=Counter();self.notes={};self.sources=defaultdict(set)
        self.info=own|0x3b0000;self.topic=own|0x3a0000;self.quests={};self.name=key+'Talk01';assert len(self.name)==10;self.factions={};self.own_items=wares.own(campaign,key,own);self.barks={}
        self.later={};self.speakers={};self.files=owned.programs(campaign);self.dice=self.var('Dice',50);self.ten=self.var('Ten',5);self.shifts={}
        self.armed,self.sneaking=self.var('Armed'),self.var('Sneaking')
    # ---- what the old scripts remember
    def var(self,name,start=0):
        ed=self.key+name
        if ed not in self.vars:
            number = 0x381000 + len(self.vars)
            if number >= 0x3a0000:
                raise ValueError('Script variable range overlaps dialogue topics')
            self.vars[ed] = self.own | number, start
            self.var_names[self.own | number] = ed
        return self.vars[ed][0]

    def indexed_flags(self, bits):
        """Reserve the actual .gam index range for a mask written by computed index."""
        defaults = owned.beginnings(self.campaign)
        if not defaults or bits <= 0:
            raise ValueError('Unknown global flag table')
        if bits not in self.indexed_bits:
            for index, default in enumerate(defaults):
                self.var(f'G{index}_{bits}', int(bool(default & bits)))
            self.indexed_bits.add(bits)
        return len(defaults)
    def world(self,n):
        """The variable for something the whole old game knows by number."""
        return self.var(f'G{n}',held(owned.beginnings(self.campaign),n))
    def place(self,where,n):
        """The variable for something one map knows by number."""
        return self.var(f'M_{where}_{n}',held(owned.beginnings(self.campaign,'maps\\'+where),n))
    def memory(self,e):
        """The variable behind one of the old ones, or nothing."""
        k,v=e[0],e[1] if len(e)>1 else None
        if k=='global_var' and isinstance(v,int):return self.world(v)
        if k=='map_var' and isinstance(v,int):return self.place(self.map,v)
        if k=='local_var' and isinstance(v,int):return self.var(f'L_{self.script}_{v}',self.first.get(v,0))
        if k=='script_var':return self.var(f'S_{self.script}_{v}',self.program.globals[v])
        if k=='extern':return self.var('X_'+v,1 if v.lower().endswith('ptr') else 0)
    def joined(self):
        """The variable for whether whoever has this script goes with the player."""
        return self.var('X_join_'+self.script)
    def beginning(self):
        """What the script gives its own memory when the player first walks in, like the price a man starts at."""
        enter=I.way_in(self.program,'map_enter_p_proc');out={}
        if not enter:return out
        try:ways=list(I.paths(self.program,*enter,settled=self.settled))
        except (I.TooMany,ValueError,IndexError):ways=()                 # the script of a map: it does far more than remember
        for path in ways:
            unset={c[0][1][1] for c in path.when if c[1] and c[0][0]=='==' and c[0][2]==0 and isinstance(c[0][1],tuple) and c[0][1][0]=='local_var'}
            for t in path.then:
                if t[0]=='set_local_var' and t[1] in unset and isinstance(t[2],int) and t[2]:out[t[1]]=t[2]
        # Finding this out may already have asked for one of them, which then stands at nothing.
        for n,start in out.items():
            name=f'{self.key}L_{self.script}_{n}'
            if name in self.vars:self.vars[name]=(self.vars[name][0],start)
        return out
    def quest(self):
        """The quest that holds what this script says. The game looks through all lines of a quest for every line it reads
        and for everybody who greets the player, so 38,810 greetings in one quest kept it busy for minutes."""
        if self.script not in self.quests:
            number=0x380400+len(self.quests)
            if number>=0x380800:raise ValueError('Quest range overlaps the numbers of Junktown')
            self.quests[self.script]=self.own|number,self.speaker()
        return self.quests[self.script][0]
    def speaker(self):
        """The condition that somebody with this script is speaking: people by their faction, things by what they are."""
        forms=self.speakers.get(self.script)
        if not forms:return self.test(MEMBER,self.faction(self.script),'==',1.,0)
        return b''.join(self.test(IS,form,'==',1.,0,either=form!=forms[-1]) for form in forms)
    def faction(self,script):
        if script not in self.factions:self.factions[script]=self.own|0x380100+len(self.factions)
        return self.factions[script]
    def item(self,pid):
        if pid in self.own_items:return self.own_items[pid][0]
        return self.items.get(self.things.get(pid))
    def shifted(self,kind,by):
        """A dice global that is ``by`` lower, because a condition can only compare with a global as it is."""
        if not by:return self.dice if kind=='Dice' else self.ten
        self.shifts[f'{kind}{"m" if by<0 else "p"}{abs(by)}']=(kind,by);return self.var(f'{kind}{"m" if by<0 else "p"}{abs(by)}',50 if kind=='Dice' else 5)
    # ---- questions
    def measure(self,e):
        """A number, or (condition, argument, who, shift)."""
        if isinstance(e,(int,float)):return e
        k=e[0]
        if k in ('global_var','map_var','local_var','extern','script_var'):
            m=self.memory(e);return (GLOBAL,m,0,0) if m else None
        if e in HURT:return (GLOBAL,self.var('Hurt'),0,0)
        if k=='&' and isinstance(e[2],int):
            if e[1][0]=='global_var' and isinstance(e[1][1],int):return (GLOBAL,self.var(f'G{e[1][1]}_{e[2]}'),0,0)
            m=self.measure(e[1]);return m&e[2] if isinstance(m,int) else None
        if k=='%' and e[1]==('/',('game_time',),864000) and e[2]==3:return (GLOBAL,self.var('Third'),0,0)
        if k in ('+','-') and isinstance(e[2],(int,float)):
            m=self.measure(e[1])
            if isinstance(m,(int,float)):return m+(e[2] if k=='+' else -e[2])
            return m and (*m[:3],m[3]+(e[2] if k=='+' else -e[2]))
        if k=='get_critter_stat' and e[1]==('dude',):
            if e[2]==34:return (SEX,1,1,0)
            if e[2]==37:return (VALUE,54,1,0)
            if e[2]==36:return 0
            if isinstance(e[2],int) and e[2]<7:return (VALUE,5+e[2],1,0)
        if k=='get_critter_stat' and e[1]==('self',) and e[2] in range(7):return self.nature[e[2]]
        if k=='has_skill' and e[1]==('dude',) and e[2] in SKILL:return (VALUE,SKILL[e[2]],1,0)
        if k=='caps_total' and e[1]==('dude',):return (CARRIES,CAPS,1,0)
        if k=='carries' and e[1]==('dude',):
            i=self.item(e[2]);return (CARRIES,i,1,0) if i else 0
        if k=='carried_obj' and e[1]==('dude',):
            i=self.item(e[2]);return (CARRIES,i,1,0) if i else 0
        if k=='game_hour':return (CLOCK,0,0,0)
        if k=='/' and e[1]==('game_time',) and e[2]==864000:return (GLOBAL,self.var('Days'),0,0)
        if k=='party_member' and e[1]==('self',) and PARTY_ADD in self.program.raw:return (GLOBAL,self.joined(),0,0)
        if k in ('has_trait','metarule','metarule3','is_critical','in_combat','party_member','elevation','get_poison','burning_guy','days_since_visited','critter_state','fixed_param'):return 0
        if k=='using_skill':return (GLOBAL,self.sneaking,0,0) if e[-1]==8 else 0
        if k in ('difficulty','combat_difficulty','can_see','can_hear'):return 1
        if k=='map_index':return owned.maps(self.campaign).get(self.map,0)
        if k=='obj_distance':return 3
        return None
    def test(self,fn,arg,op,value,who,shared=False,either=False):
        return sub('CTDA',P('<I',(OPS[op]<<5)|(1 if either else 0)|(4 if shared else 0))+(u(value) if shared else P('<f',value))+P('<5I',fn,arg,0,who,0))
    def compare(self,op,a,b):
        """True, False, a condition as a function of whether it is one of several, or nothing."""
        if isinstance(a,tuple) and a[0]=='item_subtype':return self.held(op,b)
        now,whole=('get_critter_stat',('dude',),35),('get_critter_stat',('dude',),7)
        if b==now:a,b,op=b,a,FLIP[op]
        if a==now:
            # Health against all of it, a share of it, or all of it but a few points.
            if b==whole:a,b,op=HURT[0],0,FLIP[op]
            elif isinstance(b,tuple) and b[1:2]==(whole,) and isinstance(b[2],(int,float)):
                if b[0]=='*':return lambda more,v=b[2]*100:self.test(GLOBAL,self.var('Health',100),op,float(round(v)),0,False,more)
                if b[0]=='-':a,b,op=HURT[0],b[2],FLIP[op]
        if isinstance(a,tuple) and a[0]=='*' and a[1] in HURT and isinstance(a[2],int) and isinstance(b,int):a,b=a[1],b/a[2]
        if isinstance(a,tuple) and a[0] in ('do_check','roll_vs_skill') and b==0:return op in ('!=','>','>=')
        while isinstance(a,tuple) and a[0] in ('+','-') and isinstance(b,(int,float)) and isinstance(a[2],(int,float)):b,a=b-a[2] if a[0]=='+' else b+a[2],a[1]
        for x,y,o in ((a,b,op),(b,a,FLIP[op])):
            if isinstance(x,tuple) and x[0]=='random' and isinstance(y,(int,float)):return self.lucky(x,o,y)
        x,y=self.measure(a),self.measure(b)
        if x is None or y is None:return None
        if not isinstance(x,tuple) and not isinstance(y,tuple):return bool(I.DO[op](x,y))
        if not isinstance(x,tuple):x,y,op=y,x,FLIP[op]
        if isinstance(y,tuple) and x[:3]==y[:3]:return bool(I.DO[op](x[3],y[3]))
        if isinstance(y,tuple):
            if y[0]!=GLOBAL and x[0]==GLOBAL:x,y,op=y,x,FLIP[op]
            if y[0]!=GLOBAL or x[3]!=y[3]:return None
            return lambda more:self.test(x[0],x[1],op,y[1],x[2],True,more)
        v=y-x[3]
        if x[0]==CLOCK:v=v//100+v%100/60
        if x[0]==SEX:
            # A question about being a man or a woman has only two answers.
            yes=bool(I.DO[op](1,v)),bool(I.DO[op](0,v))
            if yes[0]==yes[1]:return yes[0]
            return lambda more:self.test(SEX,1,'==',1. if yes[0] else 0.,1,False,more)
        return lambda more:self.test(x[0],x[1],op,float(v),x[2],False,more)
    def held(self,op,b):
        if b!=3 or op not in ('==','!='):return None
        return lambda more:self.test(GLOBAL,self.armed,'==',float(op=='=='),0,False,more)
    def lucky(self,x,op,v):
        a,b=x[1:3]
        if not isinstance(a,int) or not isinstance(b,int):return None
        good=[n for n in range(a,b+1) if I.DO[op](n,v)];span=b-a+1
        if not good or len(good)==span:return bool(good)
        if good!=list(range(good[0],good[-1]+1)):
            bad=[n for n in range(a,b+1) if n not in good]
            return ('apart',(bad[0]-a)*100/span,(bad[-1]+1-a)*100/span) if bad==list(range(bad[0],bad[-1]+1)) else None
        return ('slice',(good[0]-a)*100/span,(good[-1]+1-a)*100/span)
    def success(self,e):
        """A roll of the dice against a skill or one of the seven."""
        if e[0]=='roll_vs_skill' and e[1]==('dude',) and e[2] in SKILL and isinstance(e[3],int):return lambda more,op='>=':self.test(VALUE,SKILL[e[2]],op,self.shifted('Dice',-e[3]),1,True,more)
        if e[0]=='do_check' and e[1]==('dude',) and isinstance(e[2],int) and e[2]<7 and isinstance(e[3],int):return lambda more,op='>=':self.test(VALUE,5+e[2],op,self.shifted('Ten',-e[3]),1,True,more)
        return None
    def clauses(self,e,yes):
        """Everything that has to hold, each a list of which one is enough. True and False when it is settled."""
        if isinstance(e,(int,float)):return bool(e)==yes
        if e[0]=='str' or e[0] in ('self','dude'):return yes
        if e[0]=='not':return self.clauses(e[1],not yes)
        if e[0] in ('and','or'):
            a,b=self.clauses(e[1],yes),self.clauses(e[2],yes)
            if (e[0]=='and')==yes:
                if a is False or b is False:return False
                return True if a is True and b is True else (a if a is not True else [])+(b if b is not True else [])
            if a is True or b is True:return True
            if a is False:return b
            if b is False:return a
            return [x+y for x in a for y in b]
        if e[0]=='is_success':
            # A completed roll may already have been reduced to a number.
            # Match ClassicIntCampaignCommands rather than rolling again.
            if isinstance(e[1], (int, float)):
                return (e[1] in (2, 3)) == yes
            got=self.success(e[1])
            if got is None:self.lost['roll '+e[1][0]]+=1;return not yes
            return [[lambda more,g=got:g(more,'>=' if yes else '<')]]
        if e[0] in OPS:op,a,b=e if yes else (I.OPPOSITE[e[0]],e[1],e[2])
        else:op,a,b='!=' if yes else '==',e,0
        got=self.compare(op,a,b)
        if got is None:self.lost['ask '+I.show((op,a,b))[:90]]+=1;return not yes
        if isinstance(got,tuple):
            low,high=got[1:];out=[]
            if got[0]=='apart':return [[lambda more:self.test(GLOBAL,self.dice,'<=',float(low),0,False,more),lambda more:self.test(GLOBAL,self.dice,'>',float(high),0,False,more)]]
            if low>0:out.append([lambda more,v=low:self.test(GLOBAL,self.dice,'>',float(v),0,False,more)])
            if high<100:out.append([lambda more,v=high:self.test(GLOBAL,self.dice,'<=',float(v),0,False,more)])
            return out
        return got if isinstance(got,bool) else [[got]]
    def settled(self,e):
        """Yes or no when nothing in New Vegas can change the answer, otherwise nothing."""
        if e not in self.sure:got=self.clauses(e,True);self.sure[e]=got if isinstance(got,bool) else None
        return self.sure[e]
    def when(self,rows):
        """Conditions for one way through, or nothing when it can never be taken."""
        out=[]
        for e,yes in rows:
            got=self.clauses(e,yes)
            if got is False:return None
            if got is not True:out+=got
        made=[]
        for c in out:
            c=b''.join(x(i<len(c)-1) for i,x in enumerate(c))
            if c not in made:made.append(c)
        return made
    # ---- words
    def words(self,e,inside=False):
        """[(conditions, text, message it came from)]"""
        if isinstance(e,int):return [([],str(e) if inside else '',None)]
        if e[0]=='str':return [([],e[1].strip(),None)]
        if e[0]=='name':return [([],self.program.text(self.program.words+e[1]).strip(),None)]
        if e[0]=='proto_data' or e[0]=='obj_name':return [([],'Stranger',None)]
        if e[0]=='+':return [(ca+cb,(a+' '+b).strip() if a and b and a[-1] not in '$( ' and (b[0].isalnum() or b[0] in '[("') else a+b,None) for ca,a,_ in self.words(e[1],True) for cb,b,_ in self.words(e[2],True)]
        if e[0]=='msg':
            varies,first=I.apart(e[2])
            if varies and isinstance(e[1],int):
                out=[]
                for n in self.outcomes(varies,e[1],first):
                    c=self.clauses(('==',varies,n),True);t=self.said(e[1],first+n)
                    if c is False or not t:continue
                    if inside:return [([],t,None)]
                    out.append(([x[0](False) for x in c] if c is not True else [],t,(e[1],first+n)))
                if out:return out
            if isinstance(e[1],int) and isinstance(e[2],int):return [([],self.said(e[1],e[2]),(e[1],e[2]))]
        if e[0]=='random':return [([],str(e[1]),None)]

        if e[0]=='caps_total':return [([],'some',None)]
        if inside and self.worth(e) is not None:return [([],SUM,None)]
        self.lost['say '+I.show(e)[:60]]+=1;return [([],'',None)]
    def outcomes(self,varies,file,first):
        """The numbers that an unsettled part of a line's number can stand for."""
        if varies[0]=='random':return range(varies[1],varies[2]+1) if all(isinstance(v,int) for v in varies[1:3]) else ()
        if varies[0] not in ('local_var','map_var','global_var','script_var'):return ()
        # A count kept by the script: as far as the lines go on without a gap.
        last=0
        while self.said(file,first+last+1):last+=1
        return range(last+1)
    def file(self,n):return self.files[n-1] if 0<n<=len(self.files) else ''
    def said(self,file,n):
        if file not in self.notes:self.notes[file]=owned.messages(self.campaign,f'dialog\\{self.file(file)}.msg') or {}
        t=str(self.notes[file].get(n,''));t=re.sub(r'\s+',' ',t).strip();return t.encode('cp1252','ignore').decode('cp1252')
    # ---- what follows
    def worth(self,e):
        """An old value as something a result script can work out, or nothing."""
        if isinstance(e,(int,float)):return e
        if e[0] in ('global_var','map_var','local_var','extern','script_var'):
            m=self.memory(e);return m and ('form',m)
        if e[0]=='random' and isinstance(e[1],int) and isinstance(e[2],int):return (e[1]+e[2])//2
        if e[0]=='/' and e[1]==('game_time',) and e[2]==864000:return ('form',self.var('Days'))
        if e[0] in ('+','-','*','/','==','!=','<','>','<=','>='):
            a,b=self.worth(e[1]),self.worth(e[2]);return None if a is None or b is None else (e[0],a,b)
        if e[0] in ('self','create_object'):return 1
        if e[0]=='caps_total':return ('form',self.var('Purse'))
        if e[0]=='get_critter_stat' and e[2] in range(7):
            # The memory loop keeps what the player is like.
            if e[1]==('dude',):return ('form',self.var(f'Stat{e[2]}',5))
            if e[1]==('self',):return self.nature[e[2]]
        if e[0]=='has_trait':return 0
        if e in HURT:return ('form',self.var('Hurt'))
    def feel(self,name,code):
        s,l,met=(self.var(f'L_{self.script}_{n}') for n in range(3));S,L=('form',s),('form',l);name=name.lower()
        if name=='get_reaction':
            # The first meeting: charm and what people have heard. The main loop keeps the sum of both in one global.
            first=('form',self.var('Charm',50));known=('form',met);code.put(s,('+',('*',S,known),('*',first,('-',1,known))));code.put(l,('+',('*',L,known),('*',level(first),('-',1,known))));code.put(met,1)
        elif name in ('topreact','bottomreact'):code.put(s,100 if name[0]=='t' else 0);code.put(l,3 if name[0]=='t' else 1)
        elif name in FEELING:code.put(s,('+',S,FEELING[name]));code.put(l,level(S))
        elif name=='upreactlevel':code.put(l,('+',L,('<',L,3)));code.put(s,score(L))
        elif name=='downreactlevel':code.put(l,('-',L,('>',L,1)));code.put(s,score(L))
        elif name=='reacttolevel':code.put(l,level(S))
        elif name=='leveltoreact':code.put(s,score(L))
    def experience(self,n):
        """An old reward in New Vegas's own measure."""
        return max(5,round(n*.08)*5)
    def follow(self,then,path):
        """What one way through changes: now, and once the words are spoken."""
        now,after,left,later=Code(),Code(),[],[];made=set()
        for t in then:
            k=t[0]
            if k in ('set_global_var','set_map_var','set_local_var','set_extern'):
                m=self.memory((k[4:],t[1]));v=self.worth(t[2])
                if (k == 'set_global_var' and isinstance(t[1], int) and isinstance(t[2], tuple)
                        and t[2][0] == '|' and isinstance(t[2][2], int)):
                    m, v = self.var(f'G{t[1]}_{t[2][2]}'), 1
                if m is None or v is None:later.append(t)           # a sum that only a script can work out
                else:now.put(m,v)
            elif k=='call' and t[1].lower() in STEPS:self.feel(t[1],now)
            elif k=='give_exp' and isinstance(t[1],int):now.call(0x1177,self.experience(t[1]),by=PLAYER)
            elif k=='caps_adjust' and t[1]==('dude',) and isinstance(t[2],int):
                if t[2]:now.give(CAPS,t[2])
            elif k=='caps_adjust' and t[1]==('dude',) and self.worth(t[2]) is not None:now.put(self.var('Due'),self.worth(t[2]))
            elif k in ('add_to_inven','add_mult') and t[1]==('dude',) and isinstance(t[2],tuple) and t[2][0]=='create_object':
                i=self.item(t[2][1]);n=t[3] if k=='add_mult' and isinstance(t[3],int) else 1
                if t[2][1]==41:i=CAPS
                if i:now.give(i,n*(12 if t[2][1] in (29,30,31,95,111,35,36,34,38,39) else 1))
                else:self.lost[f'give {t[2][1]}']+=1
            elif k in ('destroy_object','rm_from_inven','rm_mult','destroy_mult'):
                o=next((x for x in t[1:] if isinstance(x,tuple) and x[0]=='carried_obj'),None);i=o and o[1]==('dude',) and self.item(o[2])
                if i:now.give(i,-(t[-1] if k in ('rm_mult',) and isinstance(t[-1],int) else 1))
            elif k=='game_time_advance' and isinstance(t[1],tuple) and t[1][0]=='game_ticks':
                h=self.worth(t[1][1])
                if h:after.put(HOUR,('+',('form',HOUR),h/3600 if isinstance(h,(int,float)) else ('/',h,3600)))
            elif k=='barter':after.call(0x1173,0)
            elif k=='critter_heal' and t[1]==('dude',):now.put(self.var('Heal'),1)
            elif k=='radiation_dec' and t[1]==('dude',):now.put(self.var('Heal'),2)
            elif k=='poison':pass
            elif k=='attack' and ('dude',) in t[1:3]:left.append('fight')
            elif is_somebody(t) or k in LATER and not any(isinstance(x,tuple) and x[0] in ('carried_obj','create_object') and not is_somebody(x) for x in t[1:]):later.append(t)
            elif k not in ('gsay_start','gsay_end','start_gdialog','end_dialogue','create_object','script_overrides','call','dialogue_system_enter','critter_add_trait','anim','fade_in','fade_out','display_msg','play_sfx','debug_msg','dialogue_reaction','reg_anim_func','inven_unwield','gsay_reply','gsay_message','gsay_option','giq_option','float_msg','add_to_inven','move_inven_to','attempt_placement'):left.append(k)
        for k in self.kept:
            v=path.globals.get(k)
            if v!=self.kept[k] and self.worth(v) is not None and not (isinstance(v,tuple) and v[0] in ('self','create_object')):now.put(self.memory(('script_var',k)),self.worth(v))
        if 'fight' in left or self.turns(path):after.call(0x1016,('form',PLAYER))
        for k in left:self.lost['do '+k]+=k!='fight'
        if later:after.put(self.var('After'),self.aftermath(later))
        return now,after
    def aftermath(self,deeds):
        """The number of what happens to people and places once a talk is over. ``happening`` turns the list into scripts."""
        row=self.script,self.map,tuple(deeds)
        if row not in self.later:self.later[row]=len(self.later)+1
        return self.later[row]
    def turns(self,path):
        """Whether what the script now remembers makes its owner attack."""
        behave=I.way_in(self.program,'critter_p_proc')
        if not behave:return False
        given={k:v for k,v in path.globals.items() if isinstance(v,int) and (self.heeds is None or k in self.heeds) and (k not in self.start or self.start[k]!=v or k in self.kept) and self.ready.get(k)!=v}
        if not given:return False
        def fights(g):
            key=tuple(sorted(g.items(),key=str))
            if key not in self.tempers:
                try:ways=I.paths(self.program,*behave,inline=self.inline,given={**self.ready,**g},most=MOST)
                except (I.TooMany,ValueError,IndexError):ways=None
                self.tempers[key]=None if ways is None else {tuple(p.when) for p in ways if any(t[0]=='attack' and t[1]==('dude',) for t in p.then)}
            return self.tempers[key]
        before=fights({});after=fights(given) if before is not None else None
        if after is None:self.lost['temper']+=1;return False
        return bool(after-before)
    # ---- records
    def dial(self,said,target,iq,gates=()):
        """The topic for one thing the player can say here. ``gates``: the conditions to be offered it, any one of which is enough."""
        k=(self.script,said,target,iq,gates)
        if k not in self.dials:
            i=self.topic;self.topic+=1;self.dials[k]=(i,f'{self.key}T{len(self.dials):010}');self.queue.append(k)
        return self.dials[k][0]
    def inline(self,name):return name.lower() not in STEPS|ASIDE
    def response(self,topic,conditions,parts,options,now,after,bye,mood=50,rage=False):
        """One INFO: what is said, when, and what one can answer."""
        self.recorded=getattr(self,'recorded',set());self.marks=getattr(self,'marks',set());said=[]
        for text,key in parts or [('',None)]:
            text=in_words(text);pieces=split(text) if key not in self.recorded else [text];said+=[(piece,key if len(pieces)==1 else None) for piece in pieces]
        # The game finds a voice by a number made from its file name. Pass over the few that would share one.
        while True:
            i=self.info;self.info+=1;stems=[f'{self.name}_{topic}_{i&0xffffff:08x}_{n}'.lower() for n in range(1,len(said)+1)];marks={mark(stem,end) for stem in stems for end in ('.ogg','.lip')}
            if len(marks)==2*len(stems) and not marks&self.marks:break
        self.marks|=marks;data=sub('DATA',bytes([0,0,1 if bye else 0,0]))+sub('QSTI',self.quest())
        for n,((piece,key),stem) in enumerate(zip(said,stems),1):
            feeling,much=(1,80) if rage else MOOD.get(mood,MOOD[50]);much=min(100,much+15*('!' in piece));self.count['lines with a feeling']+=feeling>0;g=gesture(piece,feeling)
            data+=sub('TRDT',P('<IIIB3xIB3x',feeling,much,0,n,0,1))+sub('NAM1',piece or ' ')+sub('NAM2','')+sub('NAM3','')+(sub('SNAM',g) if g else b'');self.count['gestures']+=bool(g);self.lines.append((stem,self.script,piece,key))
        data+=self.speaker()+b''.join(conditions)+b''.join(sub('TCLT',o) for o in dict.fromkeys(options))
        self.count['responses']+=1;return rec('INFO',i,data+now.data()+sub('NEXT',b'')+after.data(),0x2000 if now.code or after.code else 0)  # Without the mark the game never looks for a script.
    def follow_all(self,proc,stop,known):
        """Every way through a step. Where Fallout 2 first works out what somebody thinks of the player and only then looks for
        something to say, both multiply. If that is too many, the ways wait for each other where the talk begins."""
        how=dict(most=MOST,inline=self.inline,stop=stop,given={**self.kept,**self.ready},settled=self.settled)
        try:return I.paths(self.program,proc,known,**how)
        except I.TooMany:
            if self.campaign!='fallout-2':raise
            found=I.paths(self.program,proc,known,**how,meet=('start_gdialog',self.together))
            if any(FORGOTTEN in repr((path.when,path.then)) for path in found):raise       # it did matter after all
            return found
    def together(self,waiting):
        """The same ways with one for all that did the same so far. A sum that is not the same on all of them is forgotten."""
        waiting=[row for row in waiting if self.when(row[0].when) is not None];groups=defaultdict(list)
        self.tidy([path for path,_,_ in waiting]);titles=[('global_var',n) for n in TITLES]
        for path,at,calls in waiting:
            path.then=[t for t in path.then if t[0]!='debug_msg']
            path.globals={k:v for k,v in path.globals.items() if k not in titles}
            settled=[row for row in path.known.items() if self.settled(row[0]) is not None]
            numbers=[(k,v if k in self.kept or isinstance(v,(int,float)) else None) for k,v in path.globals.items()]
            same=at,calls,path.stack,path.frames,path.turns,path.then,sorted(map(repr,settled)),sorted(map(repr,numbers))
            groups[repr(same)].append((path,at,calls))
        out=[]
        for group in groups.values():
            alike=[path for path,_,_ in group];_,at,calls=group[0]
            for row in joined([self.asked(path) for path in alike]):
                covered=[path for path in alike if all(path.known.get(e)==yes for e,yes in row)]
                one=covered[0].copy();one.when=row
                one.known={e:yes for e,yes in one.known.items() if all(path.known.get(e)==yes for path in covered)}
                for k,v in one.globals.items():
                    if any(path.globals[k]!=v for path in alike):one.globals[k]=(FORGOTTEN,k)
                out.append((one,at,calls))
        return out
    def asked(self,path):
        """The questions on one way that the game still has to ask."""
        return {e:yes for e,yes in path.when if self.settled(e) is None}
    def tidy(self,paths,kept=()):
        """Leave out what the memory loop does, and give ways that differ only in their numbers the same sums."""
        for path in paths:path.then=[t for t in path.then if not (t[0]=='set_global_var' and t[1] in TITLES)]
        even_out(paths,self.worth,kept)
    def ways(self,topic,proc,first=(),stop=(),known=None):
        """Every response a step of a conversation can give."""
        try:found=self.follow_all(proc,stop,known)
        except (I.TooMany,ValueError,IndexError,AssertionError) as why:self.lost[f'skipped {self.script}.{proc} {type(why).__name__}']+=1;return b''
        found=[p for p in found if self.when(p.when) is not None];rows={}
        if self.campaign=='fallout-2':
            self.tidy(found,self.kept)
        messages = {}
        for p in found:
            spoken=[];options=[];mood=self.moods.get(topic,50);rage=any(t[0]=='attack' and ('dude',) in t[1:3] for t in p.then)
            for t in p.then:
                if t[0] in ('gsay_reply','gsay_message'):spoken.append(t[2] if isinstance(t[2],tuple) else ('msg',t[1],t[2]))
                if t[0]=='gsay_message' and len(t)>3 and t[3] in (49,51):mood=t[3]
                if t[0]=='float_msg' and t[1]==('self',):spoken.append(t[2])
                elif t[0]=='giq_option':options+=self.offer(t[3],t[2],t[4],t[1],t[5])
                elif t[0]=='gsay_option':options+=self.offer(t[2],t[1],t[3],0,t[4])
            for expression in spoken:
                if expression not in messages:
                    messages[expression] = self.words(expression)
            if topic=='GREETING' and not options and not any(w[1] for e in spoken for w in messages[e]):continue
            now,after=self.follow(p.then,p)
            # Reduce equivalent paths before expanding the possible lines.
            # Choices, script bytes and references, mood and aggression all
            # participate in identity. Keep the original branch order.
            same = (tuple(spoken), tuple(options), *now.key(), *after.key(), mood, rage)
            # Paths already failed or passed the constant predicates in
            # when(). A folded sum may have changed their source spelling
            # even though neither predicate produces a native condition.
            # Merge on the questions the game still has to ask.
            rows.setdefault(same, (spoken, options, now, after, mood, rage, []))[-1].append(self.asked(p))
        rows = list(rows.values())
        if len(rows) > CROWDED and not self.subjects:
            rows = self.gathered(rows)
        rows = [(spoken, [self.choice(*option) for option in options], *row) for spoken, options, *row in rows]
        out=bytearray()
        for spoken, options, now, after, mood, rage, ways in rows:
            tests = {tuple(self.when(w)): dict(w) for w in joined(ways)}
            for conditions, known in tests.items():
                for extra, parts in several(spoken, messages, known):
                    out+=self.response(topic,list(first)+list(conditions)+extra,parts,options+(self.asks(options) if parts else []),now,after,not options,mood,rage)
        return bytes(out)
    def bark(self,script,file,n):
        """One line somebody says without being spoken to. Answers the topic's name."""
        k=(script,file,n)
        if k not in self.barks:
            i=self.topic;self.topic+=1;self.barks[k]=name=f'{self.key}B{len(self.barks):010}';was=getattr(self,'script','');self.script=script
            body=self.response(name,[],[(self.said(file,n),(file,n))],[],Code(),Code(),False);quest=self.quest();self.script=was
            self.rest+=rec('DIAL',i,sub('EDID',name)+sub('QSTI',quest)+sub('FULL',name)+sub('PNAM',P('<f',50))+sub('DATA',bytes([1,0])))+group(i,7,body)
        return self.barks[k]
    def gathered(self, rows):
        """The same responses with one for all that differ only in what one can answer. Each answer asks for itself whether it
        is offered: eight that come and go by themselves would otherwise need a response for each of their 256 mixtures."""
        groups = defaultdict(list)
        for row in rows:
            spoken, _, now, after, mood, rage, _ = row
            groups[tuple(spoken), now.key(), after.key(), mood, rage].append(row)
        out = []
        for group in groups.values():
            spoken, _, now, after, mood, rage, _ = group[0]
            options = self.gated([(row[1], row[-1]) for row in group], now, after)
            if options:
                out.append((spoken, options, now, after, mood, rage, [way for row in group for way in row[-1]]))
            else:
                out += group
        return out

    def gated(self, cases, now, after):
        """All answers of ``cases``, (answers, ways) each, with the conditions for each answer. Nothing if that cannot be."""
        order = woven([options for options, _ in cases])
        if not order or not all(options for options, _ in cases):
            return None
        everywhere = [way for _, ways in cases for way in ways]
        always = set.intersection(*(set(way.items()) for way in everywhere))
        out = []
        for option in order:
            offered = [way for options, ways in cases if option in options for way in ways]
            gates = []
            if len(offered) < len(everywhere):
                gates = [[row for row in way if row not in always] for way in joined(offered)]
            if not all(self.lasting(e, now, after) for gate in gates for e, _ in gate):
                return None
            out.append((*option, tuple(tuple(self.when(gate)) for gate in gates)))
        return out

    def lasting(self, e, now, after):
        """Whether a question has the same answer before and after a response's own scripts."""
        if isinstance(e, int):
            return True
        if e[0] in OPS or e[0] in ('and', 'or', 'not'):
            return all(self.lasting(part, now, after) for part in e[1:])
        done = now.said + after.said
        if e[0] in ('global_var', 'map_var', 'local_var', 'script_var') and isinstance(e[1], int):
            return ('set', self.memory(e)) not in [step[:2] for step in done]
        if e[0] in ('carries', 'has_skill') and e[1] == ('dude',) or e[0] == 'get_critter_stat' and e[1:] in BORN_WITH:
            return all(step[0] != 'call' for step in done)
        return False

    def offer(self,message,file,target,iq,mood=50):
        """One thing the player can answer: the words, the step it leads to, the intelligence it takes and how it is taken."""
        if isinstance(target,tuple):target=self.program.index.get(str(target[-1]).lower(),-1)
        name=self.program.procs[target][0] if isinstance(target,int) and 0<=target<len(self.program.procs) else None
        if name is None:self.lost['choice']+=1;return []
        out=[]
        for _,t,_ in self.words(message if isinstance(message,tuple) else ('msg',file,message))[:1]:
            if t:out.append((t,name,iq,mood))
        return out
    def choice(self,said,target,iq,mood,gates=()):
        """The topic for an answer, which also keeps how it is taken."""
        topic=self.dial(said,target,iq,gates);self.moods.setdefault(self.dials[self.script,said,target,iq,gates][1],mood);return topic
    def asks(self,options):
        """The old game's 'Tell me about', offered wherever there is a real choice of things to ask."""
        return [self.dial('Tell me about . . .','*ask',0)] if self.subjects and len(options)>3 else []
    def about(self,topic):
        out=b'';picks=[self.dial(t,f'*{n}',0) for n,t in self.subjects.items()]
        return self.response(topic,[],[],picks,Code(),Code(),False)
    def enter(self,script,where):
        """Take up one script, as it stands on one map, with all it remembers."""
        self.script,self.map=script,where;self.program=I.program(self.campaign,script);self.nature=owned.natures(self.campaign,where).get(script,(5,)*7)
        self.start=dict(enumerate(self.program.globals));self.kept={k:('script_var',k) for k in I.shared(self.program) if isinstance(self.program.globals[k],int)};self.tempers={};self.ready={}
        self.first={};self.sure={};behave=I.way_in(self.program,'critter_p_proc');self.heeds=I.reads(self.program,behave[0]) if behave else set();self.first=self.beginning();return self.program
    def settled_in(self,proc,known):
        """What the script's own variables hold once it has run for the first time."""
        try:return I.set_up(self.program,proc,known,inline=self.inline,given=self.kept,settled=self.settled)
        except (I.TooMany,ValueError,IndexError):return {}
    def intelligence(self, threshold):
        """Positive thresholds are minimum intelligence, negative ones are maxima."""
        if isinstance(threshold, (int, float)):
            if not threshold:
                return []
            return [self.test(VALUE, 9, '>=' if threshold > 0 else '<=', float(abs(threshold)), 1)]
        measured = self.measure(threshold)
        if isinstance(measured, (int, float)):
            return self.intelligence(measured)
        if not measured or measured[0] != GLOBAL or measured[3]:
            raise ValueError(f'Unresolved intelligence requirement in {self.script}: {I.show(threshold)}')
        # The script can change this bound between visits. Read it when
        # the topic is tested. Each pair forms a native OR group.
        bound = measured[1]
        negative = self.var('NegativeIntelligence', -5)
        return [self.test(GLOBAL, bound, '<=', 0., 0, either=True),
                self.test(VALUE, 9, '>=', bound, 1, shared=True),
                self.test(GLOBAL, bound, '>=', 0., 0, either=True),
                self.test(GLOBAL, negative, '>=', bound, 0, shared=True)]

    def talk(self,script,where,recorded=()):
        """Everything one script has to say."""
        begin=I.way_in(self.program,'talk_p_proc') if I.program(self.campaign,script) and self.enter(script,where) else None
        if not begin:return False
        self.ready=self.settled_in(*begin)
        self.recorded=set(recorded);number=self.files.index(script)+1;self.said(number,0);told={};self.subjects={}
        for n,t in sorted(self.notes[number].items()):
            answer=self.said(number,n+100)
            if 1000<=n<1100 and answer and answer not in told:told[answer]=n;self.subjects[n]=self.said(number,n)
        before=len(self.lines);self.queue=[];self.hello+=self.ways('GREETING',begin[0],stop=('end_dialogue',),known=begin[1])
        while self.queue:
            k=self.queue.pop(0);_,said,target,iq,gates=k;i,name=self.dials[k]
            smart = self.intelligence(iq)
            if target=='*ask':body=self.about(name)
            elif target=='*bye':body=self.response(name,[],[],[],Code(),Code(),True)
            elif target[0]=='*':
                n=int(target[1:]);body=self.response(name,[],[(self.said(number,n+100),(number,n+100))],[self.dial('Tell me about something else.','*ask',0),self.dial('That\'s all I wanted to know.','*bye',0)],Code(),Code(),False)
            else:body=b''.join(self.ways(name,target,smart+list(gate)) for gate in gates or [()])
            self.rest+=rec('DIAL',i,sub('EDID',name)+sub('QSTI',self.quest())+sub('FULL',said)+sub('PNAM',P('<f',50))+sub('DATA',bytes([0,0])))+group(i,7,body);self.count['topics']+=1
        self.count['people who talk']+=1;return len(self.lines)-before
    def records(self,greeting):
        """Every record this makes, by kind. ``greeting`` is the winning greeting topic to join."""
        data=b'';placed=False
        for k,v in greeting:
            data+=sub(k.decode(),v)
            if k==b'EDID':data+=b''.join(sub('QSTI',quest) for quest,_ in self.quests.values())
        out={'DIAL':rec('DIAL',GREETING,data)+group(GREETING,7,bytes(self.hello))+bytes(self.rest)}
        # A voice is found by the first ten letters of its quest's name, and those are the same for all of them.
        out['QUST']=b''.join(rec('QUST',quest,sub('EDID',f'{self.name}_{script}')+sub('FULL','Talk')+sub('DATA',P('<BB2xf',0x11,84,0))+speaks) for script,(quest,speaks) in self.quests.items())
        out['GLOB']=b''.join(glob(n,i,v,'f') for n,(i,v) in self.vars.items())
        out['FACT']=b''.join(rec('FACT',i,sub('EDID',f'{self.key}Is_{s}')+sub('DATA',bytes(4))) for s,i in self.factions.items())
        return out

def learned(e, yes):
    """What an answer says, the way a path notes it: both halves of a question when they are settled with it."""
    if isinstance(e, tuple) and e[0] == 'not':
        return learned(e[1], not yes)
    if isinstance(e, tuple) and e[0] == ('and' if yes else 'or'):
        return [row for part in e[1:] for row in learned(part, yes)]
    return [(e, yes)]

def joined(ways):
    """The same outcome's ways with every question left out that does not matter: asked, and answered both ways."""
    order, positions = {}, {}
    for n, way in enumerate(ways):
        for expression in way:
            order.setdefault(expression, len(order))
        positions.setdefault(frozenset(way.items()), n)

    def known(way):
        return sorted(way, key=lambda row: order[row[0]])

    todo = list(positions)
    while todo:
        merged = False
        while todo:
            w = todo.pop()
            if w not in positions:
                continue
            for e, yes in known(w):
                rest = w - {(e, yes)}
                other = rest.union(learned(e, not yes))
                if other in positions:
                    # The first matching response wins. The merged row inherits
                    # the earliest position, including an existing shorter row.
                    first = min(positions.pop(w), positions.pop(other))
                    positions[rest] = min(first, positions.get(rest, first))
                    todo.append(rest)
                    merged = True
                    break
        if merged:
            # "Not both" only finds its counterpart, one and the other, when it is looked at itself.
            todo = [w for w in positions if any(learned(e, not yes) != [(e, not yes)] for e, yes in w)]
    return [known(w) for w in sorted(positions, key=positions.get)]
def woven(rows):
    """Everything in ``rows`` once, in an order that all of them keep, or nothing."""
    out = []
    for row in rows:
        at = 0
        for x in row:
            if x not in out:
                out.insert(at, x)
            at = out.index(x) + 1
    kept = all([x for x in out if x in row] == list(dict.fromkeys(row)) for row in rows)
    return out if kept else None

def several(spoken, messages, known=None):
    """Combine lines in source order, retaining one value per shared counter.

    If the next line uses the same counter plus one, only consecutive
    message IDs can occur. Separate random draws remain independent.
    ``known`` are the answers on this way: a value they rule out is not said.
    """
    way = I.Path()
    way.known = known or {}
    rows = [([], [], {})]
    for expression in spoken:
        variable, base = (I.apart(expression[2]) if isinstance(expression, tuple) and expression[0] == 'msg'
                          else (None, 0))
        linked = variable and variable[0] in ('global_var', 'map_var', 'local_var', 'script_var')
        expanded = []
        for tests, parts, selected in rows:
            for extra, text, key in messages[expression]:
                chosen = selected
                if linked and key is not None:
                    value = key[1] - base
                    if selected.get(variable, value) != value or I.holds(way, ('==', variable, value)) is False:
                        continue
                    chosen = {**selected, variable: value}
                expanded.append((tests + list(extra), parts + ([(text, key)] if text else []), chosen))
        rows = expanded
    for tests, parts, _ in rows:
        yield tests, parts
ROUND_ABOUT={**dict.fromkeys(('minutes','hours','days'),'a few'),**dict.fromkeys(('caps','bucks','dollars','gold'),'the agreed'),'percent':'so many'}

def in_words(text):
    """A sum that only the running game knows, said the way people get round a number. ``thing``: what there are so many of."""
    before,sign,after=text.partition(SUM)
    if not sign:return text
    before,after=before.rstrip('$ '),after.strip();thing=re.match(r'\w*',after)[0].lower()
    said='' if thing.isdigit() else ROUND_ABOUT.get(thing,'the usual rate')
    if before.endswith(' the'):said=said.removeprefix('the ')
    return in_words(re.sub(r' (?=[.,!?](?!\.))','',' '.join(filter(None,(before,said,after)))))

def split(text,most=240):
    """Long speeches in pieces that fit under a face."""
    out=[''];
    for s in re.findall(r'.+?(?:[.!?]+["\')\]]*(?=\s|$)|$)\s*',text) or [text]:
        if out[-1] and len(out[-1])+len(s)>most:out.append('')
        out[-1]+=s
    return [s.strip() for s in out if s.strip()] or [text]
