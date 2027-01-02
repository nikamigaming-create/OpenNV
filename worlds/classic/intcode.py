"""Follow the scripts in the player's own Fallout 1 and 2 down every branch.

A path through a procedure is what had to be true and, in order, what then happened. Nothing is run and nothing is
kept: the builder turns the paths into dialogue, conditions and small scripts for New Vegas.
"""
import struct
from functools import lru_cache
from . import owned

# Name, how many values it takes, whether it answers.
OPS={0x80a1:('give_exp',1,0),0x80a2:('script_returns',1,0),0x80a3:('play_sfx',1,0),0x80a4:('obj_name',1,1),0x80a5:('sfx_open_name',2,1),0x80a6:('get_pc_stat',1,1),
 0x80a7:('tile_contains_pid_obj',3,1),0x80a8:('set_map_start',4,0),0x80a9:('override_map_start',4,0),0x80aa:('has_skill',2,1),0x80ab:('using_skill',2,1),0x80ac:('roll_vs_skill',3,1),
 0x80ad:('skill_contest',3,1),0x80ae:('do_check',3,1),0x80af:('is_success',1,1),0x80b0:('is_critical',1,1),0x80b1:('how_much',1,1),0x80b2:('mark_area_known',3,0),0x80b3:('reaction_influence',3,1),
 0x80b4:('random',2,1),0x80b5:('roll_dice',2,1),0x80b6:('move_to',3,1),0x80b7:('create_object',4,1),0x80b8:('display_msg',1,0),0x80b9:('script_overrides',0,0),0x80ba:('carries',2,1),
 0x80bb:('tile_contains_obj_pid',3,1),0x80bc:('self',0,1),0x80bd:('source',0,1),0x80be:('target',0,1),0x80bf:('dude',0,1),0x80c0:('used_with',0,1),0x80c1:('local_var',1,1),
 0x80c2:('set_local_var',2,0),0x80c3:('map_var',1,1),0x80c4:('set_map_var',2,0),0x80c5:('global_var',1,1),0x80c6:('set_global_var',2,0),0x80c7:('script_action',0,1),0x80c8:('obj_type',1,1),
 0x80c9:('item_subtype',1,1),0x80ca:('get_critter_stat',2,1),0x80cb:('set_critter_stat',3,1),0x80cc:('anim_stand',1,0),0x80cd:('anim_stand_reverse',1,0),0x80ce:('walk_to_tile',3,0),
 0x80cf:('tile_in_rect',5,1),0x80d0:('attack',8,0),0x80d1:('make_daytime',0,0),0x80d2:('tile_distance',2,1),0x80d3:('obj_distance',2,1),0x80d4:('tile_num',1,1),0x80d5:('tile_in_direction',3,1),
 0x80d6:('pickup_obj',1,0),0x80d7:('drop_obj',1,0),0x80d8:('add_to_inven',2,0),0x80d9:('rm_from_inven',2,0),0x80da:('wield',2,0),0x80db:('use_obj',1,0),0x80dc:('can_see',2,1),
 0x80de:('start_gdialog',5,0),0x80df:('end_dialogue',0,0),0x80e0:('dialogue_reaction',1,0),0x80e1:('metarule3',4,1),0x80e2:('set_map_music',2,0),0x80e3:('set_visibility',2,0),0x80e4:('load_map',2,0),
 0x80e5:('area_set_pos',3,0),0x80e6:('set_exit_grids',5,0),0x80e7:('anim_busy',1,1),0x80e8:('critter_heal',2,0),0x80e9:('set_light_level',1,0),0x80ea:('game_time',0,1),0x80eb:('game_seconds',0,1),
 0x80ec:('elevation',1,1),0x80ed:('kill_critter',2,0),0x80ee:('kill_critter_type',2,0),0x80ef:('critter_dmg',3,0),0x80f0:('add_timer_event',3,0),0x80f1:('rm_timer_event',1,0),0x80f2:('game_ticks',1,1),
 0x80f3:('has_trait',3,1),0x80f4:('destroy_object',1,0),0x80f5:('can_hear',2,1),0x80f6:('game_hour',0,1),0x80f7:('fixed_param',0,1),0x80f8:('tile_is_visible',1,1),0x80f9:('dialogue_system_enter',0,0),
 0x80fa:('action_being_used',0,1),0x80fb:('critter_state',1,1),0x80fc:('game_time_advance',1,0),0x80fd:('radiation_inc',2,0),0x80fe:('radiation_dec',2,0),0x80ff:('attempt_placement',3,1),
 0x8100:('obj_pid',1,1),0x8101:('map_index',0,1),0x8102:('critter_add_trait',4,1),0x8103:('critter_rm_trait',4,1),0x8104:('proto_data',2,1),0x8105:('msg',2,1),0x8106:('critter_inven_obj',2,1),
 0x8107:('obj_set_light',3,0),0x8108:('world_map',0,0),0x8109:('inven_cmds',3,1),0x810a:('float_msg',3,0),0x810b:('metarule',2,1),0x810c:('anim',3,0),0x810d:('carried_obj',2,1),0x810e:('reg_anim_func',2,0),
 0x810f:('reg_anim_animate',3,0),0x8110:('reg_anim_reverse',3,0),0x8111:('reg_walk_to_obj',3,0),0x8112:('reg_run_to_obj',3,0),0x8113:('reg_walk_to_tile',3,0),0x8114:('reg_run_to_tile',3,0),
 0x8115:('play_movie',1,0),0x8116:('add_mult',3,0),0x8117:('rm_mult',3,1),0x8118:('get_month',0,1),0x8119:('get_day',0,1),0x811a:('explosion',3,0),0x811b:('days_since_visited',0,1),
 0x811c:('gsay_start',0,0),0x811d:('gsay_end',0,0),0x811e:('gsay_reply',2,0),0x811f:('gsay_option',4,0),0x8120:('gsay_message',3,0),0x8121:('giq_option',5,0),0x8122:('poison',2,0),0x8123:('get_poison',1,1),
 0x8124:('party_add',1,0),0x8125:('party_remove',1,0),0x8126:('reg_anim_forever',2,0),0x8127:('critter_injure',2,0),0x8128:('in_combat',0,1),0x8129:('barter',1,0),0x812a:('difficulty',0,1),
 0x812b:('burning_guy',0,1),0x812c:('inven_unwield',0,0),0x812d:('is_locked',1,1),0x812e:('lock',1,0),0x812f:('unlock',1,0),0x8130:('is_open',1,1),0x8131:('open',1,0),0x8132:('close',1,0),
 0x8133:('ui_disable',0,0),0x8134:('ui_enable',0,0),0x8135:('ui_is_disabled',0,1),0x8136:('fade_out',1,0),0x8137:('fade_in',1,0),0x8138:('caps_total',1,1),0x8139:('caps_adjust',2,1),
 0x813a:('anim_action_frame',2,1),0x813b:('reg_anim_sfx',3,0),0x813c:('mod_skill',3,1),0x813d:('sfx_char_name',3,1),0x8143:('attack_setup',2,0),0x8144:('destroy_mult',2,1),0x8145:('use_obj_on_obj',2,0),0x8146:('endgame_slideshow',0,0),0x8148:('endgame_movie',0,0),
 0x8141:('sfx_weapon_name',4,1),0x8147:('move_inven_to',2,0),0x8149:('obj_art',1,1),0x814a:('art_anim',1,1),0x814b:('party_member',1,1),0x814c:('rotation_to_tile',2,1),0x814d:('jam_lock',1,0),0x814e:('set_barter_mod',1,0),
 0x814f:('combat_difficulty',0,1),0x8150:('on_screen',1,1),0x8151:('is_fleeing',1,1),0x8152:('set_flee',2,0),0x8153:('terminate_combat',0,0),0x8154:('debug_msg',1,0),0x8155:('stop_attacking',1,0),
 0x806b:('print',1,0),0x804e:('say_start',0,0),0x804d:('say_end',0,0),0x8052:('say_reply',2,0),0x8053:('say_option',2,0),0x8054:('say_message',2,0)}
TWO={0x8033:'==',0x8034:'!=',0x8035:'<=',0x8036:'>=',0x8037:'<',0x8038:'>',0x8039:'+',0x803a:'-',0x803b:'*',0x803c:'/',0x803d:'%',0x803e:'and',0x803f:'or',0x8040:'&',0x8041:'|'}
OPPOSITE={'==':'!=','!=':'==','<=':'>','>':'<=','>=':'<','<':'>='}
DO={'==':lambda a,b:int(a==b),'!=':lambda a,b:int(a!=b),'<=':lambda a,b:int(a<=b),'>=':lambda a,b:int(a>=b),'<':lambda a,b:int(a<b),'>':lambda a,b:int(a>b),'+':lambda a,b:a+b,'-':lambda a,b:a-b,
 '*':lambda a,b:a*b,'/':lambda a,b:int(a/b) if b else 0,'%':lambda a,b:a%b if b else 0,'and':lambda a,b:int(bool(a and b)),'or':lambda a,b:int(bool(a or b)),'&':lambda a,b:int(a)&int(b),'|':lambda a,b:int(a)|int(b)}
# Asked twice these may answer differently, so each asking is its own.
CHANCE={'random','roll_dice','roll_vs_skill','do_check','skill_contest','create_object','rm_mult'}

class Program:
    def __init__(self,raw,name=''):
        self.raw,self.name=raw,name;w=lambda p:struct.unpack_from('>i',raw,p)[0];n=w(42);ids=46+n*24;end=ids+4+w(ids);self.ids=ids
        assert w(end)==-1,name
        self.words=end+4;size=w(self.words);self.words_end=self.words+4+max(0,size)
        self.procs=[(self.text(ids+w(46+i*24)),w(62+i*24),w(66+i*24)) for i in range(n)];self.index={p[0].lower():i for i,p in enumerate(self.procs)}
        self.code=min(p[1] for p in self.procs if p[1]>0);self.globals=self._globals()
    def text(self,p):return self.raw[p:self.raw.index(b'\0',p)].decode('cp1252')
    def _globals(self):
        """What the script's own variables start as."""
        p=self.words_end;out=[]
        if struct.unpack_from('>i',self.raw,p)[0]==-1:p+=4
        while p<self.code:
            op,=struct.unpack_from('>H',self.raw,p);p+=2
            if op in (0xc001,0xa001,0x9001,0x9801):out.append((op,struct.unpack_from('>f' if op==0xa001 else '>i',self.raw,p)[0]));p+=4
            elif op==0x802c:out=[]
            elif op in TWO or op in OPS or op in (0x8046,0x8016,0x8013):
                # Set further down by the script itself, where it matters.
                break
        return [self.word(op,v) for op,v in out]
    def word(self,op,v):
        if op==0x9801:return ('str',self.text(self.words+v))
        if op==0x9001:
            # Names and phrases share one tag in some compilers.
            return ('name',v)
        return v

def fold(op,a,b):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):return DO[op](a,b)
    if op=='and' and 0 in (a,b) and isinstance(a if a==0 else b,int):return 0
    if op=='and':
        if isinstance(a,int):return b
        if isinstance(b,int):return a
    if op=='or':
        if a==0 and isinstance(a,int):return b
        if b==0 and isinstance(b,int):return a
        if isinstance(a,int) or isinstance(b,int):return 1
    if op in ('+','-') and b==0 and isinstance(b,int):return a
    # Less than nothing is shared out with its sign turned twice, which changes nothing.
    if op=='*' and a==-1 and isinstance(b,tuple) and b[0]=='/' and isinstance(b[1],tuple) and b[1][:2]==('*',-1):return ('/',b[1][2],b[2])
    if op in ('==','!=') and isinstance(b,int) and b in (0,1) and answers_yes_or_no(a):return a if (op=='==')==(b==1) else no(a)
    return (op,a,b)
def answers_yes_or_no(e):
    """Whether something is a question itself, whose answer the scripts like to compare with nothing or one."""
    return isinstance(e,tuple) and e[0] in ('not','and','or',*OPPOSITE)
def no(e):
    if isinstance(e,(int,float)):return int(not e)
    if e[0]=='not':return e[1]
    if e[0] in OPPOSITE:return (OPPOSITE[e[0]],*e[1:])
    return ('not',e)

class Path:
    """One way through: ``when`` had to hold, ``then`` is what happened."""
    __slots__=('when','then','stack','frames','globals','known','turns')
    def __init__(self):self.when,self.then,self.stack,self.frames,self.globals,self.known,self.turns=[],[],[],[],{},{},0
    def copy(self):
        p=Path();p.when,p.then,p.stack,p.globals,p.known,p.turns=self.when[:],self.then[:],self.stack[:],dict(self.globals),dict(self.known),self.turns;p.frames=[f[:] for f in self.frames];return p

def holds(path,e):
    """What this path already knows about a question: yes, no or nothing."""
    if isinstance(e,(int,float)):return bool(e)
    if e[0]=='str' or e[0] in ('self','dude'):return True
    if e[0]=='msg':return True              # a line that is missing still answers with words
    if e[0] in ('==','!=') and isinstance(e[1],tuple) and e[1][0]=='msg' and e[2]==0:return e[0]=='!='
    if e in path.known:return path.known[e]
    if no(e) in path.known:return not path.known[no(e)]
    if e[0] in DO and len(e)==3 and isinstance(e[2],(int,float)) and e[0] in OPPOSITE:
        # Compare against every other bound on the same thing.
        low,high,out=-1e9,1e9,set()
        for k,v in path.known.items():
            if len(k)==3 and k[0] in OPPOSITE and k[1]==e[1] and isinstance(k[2],(int,float)):
                op=k[0] if v else OPPOSITE[k[0]];c=k[2]
                if op=='==':low=max(low,c);high=min(high,c)
                elif op=='!=':out.add(c)
                elif op=='<':high=min(high,c-1)
                elif op=='<=':high=min(high,c)
                elif op=='>':low=max(low,c+1)
                elif op=='>=':low=max(low,c)
            elif k==e[1]:
                if v:out.add(0)
                else:low=max(low,0);high=min(high,0)
        while low in out:low+=1
        while high in out:high-=1
        a,b=DO[e[0]](low,e[2]),DO[e[0]](high,e[2])
        if e[0] in ('==','!='):
            if low==high:return bool(DO[e[0]](low,e[2]))
            if e[2]<low or e[2]>high or e[2] in out:return e[0]=='!='
        elif a==b:return bool(a)
    elif not isinstance(e[0],str) or e[0] not in OPPOSITE:
        if ('==',e,0) in path.known:return not path.known['==',e,0]
        for k,v in path.known.items():
            if len(k)==3 and k[1]==e and v and k[0]=='==' and isinstance(k[2],int):return bool(k[2])
    return None

def apart(e):
    """A sum as the one part of it that is not settled and the number that goes with it. No such part: nothing and 0."""
    if isinstance(e,tuple) and e[0]=='+' and isinstance(e[1],int):inner,n=apart(e[2]);return inner,n+e[1]
    if isinstance(e,tuple) and e[0] in ('+','-') and isinstance(e[2],int):inner,n=apart(e[1]);return inner,n+(e[2] if e[0]=='+' else -e[2])
    return (e,0) if isinstance(e,tuple) else (None,0)

def simpler(path,e):
    """The same question without the parts this path has already settled."""
    if not isinstance(e,tuple):return e
    known=holds(path,e)
    if known is not None and e[0] not in ('str','self','dude'):return int(known)
    if e[0]=='not':return no(simpler(path,e[1]))
    if e[0] in ('and','or'):
        out=fold(e[0],simpler(path,e[1]),simpler(path,e[2]))
        if isinstance(out,tuple) and out!=e:
            known=holds(path,out)
            if known is not None:return int(known)
        return out
    return e

# What the game tells a script is happening to it, for the procedures that are followed here.
HAPPENS={'talk_p_proc':11,'critter_p_proc':12,'map_enter_p_proc':15,'destroy_p_proc':18}
ACTION=next(op for op,(name,*_) in OPS.items() if name=='script_action')
def way_in(program,proc):
    """Where the game enters a script for ``proc``, and what is known there, or nothing. The oldest scripts have no such
    procedure: they always start at the top and ask what is happening."""
    if proc in program.index:return proc,{}
    if struct.pack('>HHiH',ACTION,0xc001,HAPPENS[proc],0x8033) not in program.raw:return None
    return 'start',{('==',('script_action',),n):n==HAPPENS[proc] for n in range(1,30)}

def set_up(program,proc,known,**how):
    """What the oldest scripts leave in their own variables the first time they run. That run does nothing else, so whoever
    is spoken to has long had it behind them. Nothing for a script that listens at once."""
    if proc!='start':return {}
    runs=paths(program,proc,known,**how)
    if any(step[0] in SPEAKS for run in runs for step in run.then):return {}
    return {n:runs[0].globals[n] for n,before in enumerate(program.globals)
            if isinstance(runs[0].globals[n],int) and runs[0].globals[n]!=before and all(run.globals[n]==runs[0].globals[n] for run in runs)}
SPEAKS=('gsay_reply','gsay_message','gsay_option','giq_option','float_msg')

class TooMany(Exception):pass

def paths(program,proc,start=None,most=4000,inline=lambda name:True,begin=(),stop=(),given=None,settled=lambda e:None,meet=None):
    """Every path through ``proc``. ``start`` seeds what is known and ``given`` what variables hold. Calls that ``inline``
    refuses are listed, not followed. A path ends early at anything named in ``stop``. ``settled`` says yes or
    no to a question with the same answer on every path, so that only one side of it is followed, and otherwise nothing.
    ``meet`` names a step where the paths wait for each other, and what then makes fewer of them: it takes and answers a
    list of (path, where to go on, calls it is in)."""
    raw=program.raw;done=[];waiting=[];i=program.index[proc.lower()];first=Path()
    if start:first.known.update(start)
    first.globals=dict(enumerate(program.globals));first.globals.update(given or {});first.then=list(begin);todo=[(first,program.procs[i][1],[])]
    # An entry of the call stack: where to go on, and how deep the frames were.
    while todo or waiting:
        if not todo:todo,waiting,meet=meet[1](waiting),[],None
        path,p,calls=todo.pop();held=[];steps=0
        while True:
            steps+=1
            if steps>60000 or len(todo)+len(done)+len(waiting)>most:raise TooMany((program.name,proc,len(done),len(todo)))
            op,=struct.unpack_from('>H',raw,p);at=p;p+=2;S=path.stack
            if op in (0xc001,0xa001,0x9001,0x9801):
                v,=struct.unpack_from('>f' if op==0xa001 else '>i',raw,p);p+=4;S.append(program.word(op,v));continue
            if op==0x802b:path.frames.append([len(S)-(calls[-1][1] if calls else 0)]);continue
            if op==0x800d:held.append(S.pop());continue
            if op==0x800c:S.append(held.pop() if held else 0);continue
            if op==0x8019:
                # A value goes back to whoever asked.
                v=held.pop();base=path.frames.pop()[0];del S[base:]
                if not calls:break
                p,_,held=calls[-1][0],None,calls[-1][2];calls=calls[:-1];S.append(v);continue
            if op in (0x802a,0x8029):
                if op==0x802a:del S[path.frames[-1][0]:]
                else:path.frames.pop()
                continue
            if op==0x801c:
                if not calls:break
                p,held=calls[-1][0],calls[-1][2];calls=calls[:-1];continue
            if op==0x801a:S.pop();continue
            if op==0x801b:S.append(S[-1]);continue
            if op==0x8004:p=S.pop();continue
            if op==0x802f or op==0x8030:
                test=simpler(path,S.pop());target=S.pop() if op==0x802f else S[-1];known=holds(path,test)
                if known is None:
                    known=settled(test)
                    if known is not None:_learn(path,test,known)     # so that the opposite question gets the opposite answer
                if op==0x8030:
                    path.turns+=1
                    if path.turns>40 or known is None and path.turns>4:known=False     # around again and again teaches nothing new
                if known is None:
                    other=path.copy();_learn(other,test,False);oc=list(calls)
                    if op==0x8030:other.stack.pop()
                    todo.append((other,target,oc));_learn(path,test,True)
                elif not known:
                    if op==0x8030:S.pop()
                    p=target
                continue
            if op==0x8005:
                which=S.pop();args=S.pop();back=held.pop();name,body,count=program.procs[which] if isinstance(which,int) else (str(which),0,args)
                if body<=0 or len(calls)>40 or (inline is not None and not inline(name)):
                    given=S[len(S)-args:] if args else [];del S[len(S)-args:];path.then.append(('call',name,*given));S.append(0);p=back;continue
                calls=calls+[(back,args,held)];held=[];p=body;continue
            if op in (0x8012,0x8013):
                k=S.pop()
                if op==0x8012:S.append(path.globals.get(k,0))
                else:path.globals[k]=S.pop()
                continue
            if op in (0x8014,0x8015):
                k=S.pop();k=program.text(program.ids+(k[1] if isinstance(k,tuple) else k))
                if op==0x8014:S.append(('extern',k))
                else:path.then.append(('set_extern',k,S.pop()))
                continue
            if op in (0x8031,0x8032):
                k=S.pop()+path.frames[-1][0]
                if op==0x8032:S.append(S[k])
                else:
                    v=S.pop();S[k]=v
                continue
            if op in TWO:b=S.pop();a=S.pop();S.append(fold(TWO[op],a,b));continue
            if op==0x8045:S.append(no(S.pop()));continue
            if op==0x8046:v=S.pop();S.append(-v if isinstance(v,(int,float)) else ('-',0,v));continue
            if op==0x8044:continue
            if op==0x8028:
                v=S.pop()
                # A step that is only known while the game runs stays a name, and the call to it is listed.
                S.append(program.index[(v[1] if v[0]=='str' else program.text(program.words+v[1])).lower()] if isinstance(v,tuple) and v[0] in ('str','name') else show(v));continue
            if op==0x8027:S.pop();S.pop();continue
            if op in (0x8003,0x8002,0x802c):continue
            if op==0x800f:break
            if op not in OPS:raise ValueError((program.name,proc,hex(at),hex(op)))
            name,args,answers=OPS[op]
            if name in stop:break
            if meet and name==meet[0]:waiting.append((path,at,calls));path=None;break
            given=tuple(S[len(S)-args:]) if args else ();del S[len(S)-args:]
            if name in ('local_var','map_var','global_var'):S.append(_read(path,(name,*given)));continue
            if name in CHANCE:given=(*given,('#',at,path.turns))
            if name=='obj_name':S.append((name,*given));continue
            if answers:S.append((name,*given))
            if not answers or name in ('caps_adjust','rm_mult','set_critter_stat','critter_add_trait','critter_rm_trait','mod_skill','create_object','move_to','attempt_placement','destroy_mult'):path.then.append((name,*given))
            if name in ('set_local_var','set_map_var','set_global_var'):_write(path,(name[4:],given[0]),given[1])
        if path:done.append(path)
    return done
def _learn(path,e,yes):
    if isinstance(e,tuple) and e[0]=='not':return _learn(path,e[1],not yes)
    if isinstance(e,tuple) and e[0]=='and' and yes or isinstance(e,tuple) and e[0]=='or' and not yes:
        for x in e[1:]:
            if holds(path,x) is None:_learn(path,x,yes)
        return
    path.known[e]=yes;path.when.append((e,yes))
def _read(path,k):
    return path.globals.get(k,k)
def _write(path,k,v):path.globals[k]=v

@lru_cache(None)
def program(campaign,name):
    raw=owned.read(campaign,f'scripts\\{name}.int');return Program(raw,name) if raw else None
def reads(program,proc):
    """Every variable that ``proc`` and what it calls look at, or nothing when the code works out which one while it runs."""
    starts=sorted({b for _,b,_ in program.procs if b>0}|{len(program.raw)});found=set();done=set();todo=[program.index[proc]]
    while todo:
        i=todo.pop();p=program.procs[i][1]
        if i in done or p<=0:continue
        done.add(i);end=starts[starts.index(p)+1];before=None
        while p<end:
            op,=struct.unpack_from('>H',program.raw,p);p+=2;name=OPS[op][0] if op in OPS else ''
            if op in (0xc001,0xa001,0x9001,0x9801):before,=struct.unpack_from('>i',program.raw,p);p+=4;continue
            if op in (0x8012,0x8005) or name in ('local_var','map_var','global_var'):
                if before is None:return None
                if op==0x8005:todo.append(before)
                else:found.add(before if op==0x8012 else (name,before))
            before=None
    return found
@lru_cache(None)
def shared(program):
    """The script's own variables that one procedure sets and another asks about."""
    put,ask=set(),set();order=sorted((b,n) for n,b,_ in program.procs if b>0)
    for (a,n),(b,_) in zip(order,order[1:]+[(len(program.raw),'')]):
        p=a
        while p<b-1:
            op,=struct.unpack_from('>H',program.raw,p)
            if op==0xc001:
                k,then=struct.unpack_from('>iH',program.raw,p+2) if p+8<=len(program.raw) else (0,0)
                if then==0x8013 and n not in ('start','critter_p_proc'):put.add((k,n))
                if then==0x8012:ask.add((k,n))
                p+=6
            else:p+=6 if op in (0xa001,0x9001,0x9801) else 2
    return sorted({k for k,n in put if k<len(program.globals) and any(j==k and m!=n for j,m in ask)})
def show(e):
    if isinstance(e,tuple):
        if e[0] in DO:return f'({show(e[1])} {e[0]} {show(e[2])})'
        if e[0]=='str':return repr(e[1])
        if e[0]=='#':return '#'
        return e[0]+('('+', '.join(show(x) for x in e[1:])+')' if len(e)>1 else '')
    return str(e)
