"""What the old games' scripts do when somebody dies: the player's name suffers, a town takes offence, a quest is done.

Every script has its own answer to its owner's death. Here each becomes a small New Vegas script, and one event finds the
right one by the faction that the dead belong to.
"""
from collections import Counter
from . import intcode as I
from .speech import DAYS,GLOBAL,TITLES

DUDE=('==',('source',),('dude',))
# Nearly every death counts for what the player is known as. These are the numbers of that count, which has nothing to do
# with whatever else the death changes.
FAME={'fallout-1':set(range(155,161)),'fallout-2':{0,1,2,3,4,5}|set(TITLES)}
SETS=('set_global_var','set_map_var','set_local_var','set_extern')
# What cannot be seen or matters no more: who stands on whose side, the end of a fight that New Vegas ends by itself.
ASIDE={'critter_add_trait','terminate_combat','debug_msg','fade_in','fade_out','rm_timer_event','script_overrides','create_object','critter_injure','set_visibility'}
# As many people as one script asks about.
ROW=30

def about(e,numbers):
    """Whether a question or a value has to do with one of these numbers of the whole game."""
    return isinstance(e,tuple) and (e[0]=='global_var' and e[1] in numbers or any(about(x,numbers) for x in e[1:]))

class Deaths:
    def __init__(self,speech):
        self.s=speech;self.texts={};self.lost=Counter();self.skipped=[]
    def name(self,i):
        """What scripts call a variable, given its number."""
        return next((name for name,(n,_) in self.s.vars.items() if n==i),'GameDaysPassed' if i==DAYS else None)
    # ---- old values and questions as New Vegas writes them
    def value(self,e):
        """An old value as text, or nothing."""
        known=self.s.measure(e)
        if isinstance(known,(int,float)):return self.number(known)
        if known and known[0]==GLOBAL:return f'({self.name(known[1])} + {self.number(known[3])})' if known[3] else self.name(known[1])
        if isinstance(e,tuple) and e[0] in ('+','-','*','/','%'):
            a,b=self.value(e[1]),self.value(e[2]);return None if a is None or b is None else f'({a} {e[0]} {b})'
        made=self.s.worth(e);return None if made is None else self.formula(made)
    def number(self,n):return str(n) if n>=0 else f'(0 - {-n})'
    def formula(self,e):
        if isinstance(e,(int,float)):return self.number(e)
        if e[0]=='form':return self.name(e[1])
        return f'({self.formula(e[1])} {e[0]} {self.formula(e[2])})'
    def asked(self,e,yes):
        """One question as text, or True or False when its answer is settled."""
        if e==DUDE:return 'rKiller == player' if yes else 'rKiller != player'
        if isinstance(e,(int,float)):return bool(e)==yes
        if e[0]=='not':return self.asked(e[1],not yes)
        if e[0] in ('and','or'):
            both=(e[0]=='and')==yes;parts=[self.asked(x,yes) for x in e[1:]]
            if (not both) in parts:return not both
            parts=[x for x in parts if x is not both];return '('+(' && ' if both else ' || ').join(parts)+')' if parts else both
        op,a,b=e if e[0] in I.OPPOSITE else ('!=',e,0);fixed=[self.s.measure(x) for x in (a,b)]
        if all(isinstance(x,(int,float)) for x in fixed):return bool(I.DO[op](*fixed))==yes
        a,b=self.value(a),self.value(b)
        if a is None or b is None:self.lost['ask '+I.show(e)[:60]]+=1;return not yes
        return f'{a} {op if yes else I.OPPOSITE[op]} {b}'
    def settled(self,e):
        """The answer that nothing in New Vegas can change, or nothing."""
        got=self.asked(e,True);return got if isinstance(got,bool) else None
    # ---- what follows
    def gift(self,pid):
        """Something the dead turn out to carry."""
        if pid in self.s.own_items:return [f'rDead.AddItem {self.s.own_items[pid][1]} 1']
        return [f'let rThing := GetFormFromMod "FalloutNV.esm" "{self.s.item(pid):06X}"','rDead.AddItem rThing 1']
    def steps(self,then):
        """What one way through does, as lines of a script."""
        sets,lines={},[]
        for t in then:
            k=t[0]
            if k in SETS:sets[k[4:],t[1]]=t[2]
            elif k=='give_exp' and isinstance(t[1],int):lines.append(f'player.RewardXP {self.s.experience(t[1])}')
            elif k=='caps_adjust' and t[1]==('dude',) and isinstance(t[2],int):lines.append(f'player.{"AddItem" if t[2]>0 else "RemoveItem"} Caps001 {abs(t[2])}')
            elif k=='add_to_inven' and t[1]==('self',) and t[2][0]=='create_object' and self.s.item(t[2][1]):lines+=self.gift(t[2][1])
            elif k=='display_msg':
                said=self.s.words(t[1])[0][1].replace('"',"'").replace('%','%%')
                if said and 'experience' not in said:lines.append(f'MessageEx "{said}"')
            elif k not in ASIDE:self.lost['do '+k]+=1
        # The old script works out every number from what was there before, so all are worked out before any is changed.
        news=[]
        for (kind,n),v in sets.items():
            if isinstance(v,tuple) and v[0] in '|&' and isinstance(v[2],int):
                # Many yes-or-no answers in one number. Each has a variable of its own here, and the last word on it counts.
                flags={}
                while isinstance(v,tuple) and v[0] in '|&':flags.setdefault(*((v[2],'1') if v[0]=='|' else (~v[2],'0')));v=v[1]
                news+=[(self.name(self.s.var(f'G{n}_{flag}')),text) for flag,text in flags.items()];continue
            text=self.value(v)
            if text is None:self.lost['set '+I.show(v)[:60]]+=1
            elif text!=(name:=self.name(self.s.memory((kind,n)))):news.append((name,text))
        early=[text for _,text in news if not text.isdigit()]
        lines+=[f'let fNew{n} := {text}' for n,text in enumerate(early)]
        for name,text in news:lines.append(f'set {name} to '+(text if text.isdigit() else f'fNew{early.index(text)}'))
        return lines
    def choose(self,ways):
        """The lines for all ways through: one question after another, as the old script asked them."""
        does,first=ways[0]
        if not first:return self.steps(does)
        e=next(iter(first));sides=[self.choose([(then,{k:v for k,v in when.items() if k!=e}) for then,when in ways if when.get(e,yes)==yes] or [((),{})]) for yes in (True,False)]
        good,bad=sides;deep=lambda lines:['\t'+l for l in lines]
        if good==bad:return good
        if not good:return [f'if eval {self.asked(e,False)}',*deep(bad),'endif']
        lines=[f'if eval {self.asked(e,True)}',*deep(good)]
        if not bad:return lines+['endif']
        # A question that is all there is to the other side follows without another step inwards.
        return lines+(['else'+bad[0],*bad[1:]] if bad[0].startswith('if ') and bad.index('endif')==len(bad)-1 else ['else',*deep(bad),'endif'])
    def script(self,ways):
        """The name of the script for all ways through, or nothing when they change nothing. Equal ones are written once."""
        lines=self.choose(ways)
        if not lines:return None
        news=sorted({l.split()[1] for l in lines if l.lstrip().startswith('let fNew')},key=lambda name:int(name[4:]))
        text='\n'.join([*(f'float {name}' for name in news),'ref rDead','ref rKiller','ref rThing','begin function {rDead, rKiller}',*('\t'+l for l in lines),'end'])
        return self.texts.setdefault(text,f'Death{len(self.texts):03}')
    def parts(self,script,where):
        """The ways through one death: what they do to the player's name, and all the rest."""
        way=I.way_in(self.s.enter(script,where),'destroy_p_proc') if I.program(self.s.campaign,script) else None
        if not way:return ()
        fame=FAME[self.s.campaign];ways=I.paths(self.s.program,*way,settled=self.settled)
        # The loop that keeps Fallout 2's titles sees to them.
        titles=TITLES if self.s.campaign=='fallout-2' else ();counts=lambda t:t[0]=='set_global_var' and t[1] in fame
        def part(does,asks):
            """The ways with only some of their steps and questions: [(what they do, when)]."""
            return [(tuple(t for t in w.then if does(t) and not (counts(t) and t[1] in titles)),{e:yes for e,yes in w.when if asks(e) and self.settled(e) is None}) for w in ways]
        name=part(counts,lambda e:e==DUDE or about(e,fame));rest=part(lambda t:not counts(t),lambda e:e==DUDE or not about(e,fame))
        # The two have nothing to do with each other when, for the same killer, every one of the first goes with every one of the second.
        pairs={}
        for (does,when),(others,also) in zip(name,rest):pairs.setdefault(when.get(DUDE),set()).add(((does,frozenset(when.items())),(others,frozenset(also.items()))))
        apart=all(len(both)==len({x for x,_ in both})*len({y for _,y in both}) for both in pairs.values())
        return (name,rest) if apart else (part(lambda t:True,lambda e:True),)
    def write(self,people,save):
        """The scripts for everybody in ``people``, who are pairs of a script and the map it stands on. Says whether there are any."""
        found=[]
        for script,where in people:
            try:made=[self.script(ways) for ways in self.parts(script,where)]
            except I.TooMany:self.skipped.append(script);continue
            if any(made):found.append((f'{self.s.key}Is_{script}',[name for name in made if name]))
        for text,name in self.texts.items():save(self.s.key+name,text)
        rows=[found[n:n+ROW] for n in range(0,len(found),ROW)];call=lambda name:f'Call (CompileScript "FCWorlds/{self.s.key}{name}.txt") rDead rKiller'
        for n,row in enumerate(rows):
            save(f'{self.s.key}Dead{n}','ref rDead\nref rKiller\nbegin function {rDead, rKiller}\n'+''.join(f'    if eval rDead.GetInFaction {who}\n'+''.join(f'        {call(name)}\n' for name in names)+'    endif\n' for who,names in row)+'end')
        save(self.s.key+'Dead','ref rDead\nref rKiller\nbegin function {rDead, rKiller}\n'+''.join(f'    {call(f"Dead{n}")}\n' for n in range(len(rows)))+'end')
        print('  deaths:',len(found),'people,',len(self.texts),'scripts; too branched:',self.skipped,'not carried over:',dict(self.lost.most_common(12)),flush=True)
