"""Play Junktown's converted conversations out of the finished plugin, without the game.

Reads topics, conditions and compiled result scripts back from the bytes, so it proves what was written, not what was
meant. It cannot prove how New Vegas itself runs them: that is for the simulator and the headset.
"""
import re,struct,sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from worlds.crosscountry import records as R
from worlds.classic.build import payload
class Town:
    def __init__(self):
        esp,files=payload('fallout-1');raw=next(p for r,p in files.items() if r.name==esp).read_bytes();self.g={};self.named={};self.dials={};self.infos=defaultdict(list);self.facts={};self.items=defaultdict(int);self.av=defaultdict(lambda:5);self.sex=0;self.log=[]
        for t,i,fl,p,n,path in R.records(raw,tops=(b'GLOB',b'FACT',b'DIAL',b'MISC',b'QUST')):
            row=list(R.fields(R.body(raw,fl,p,n)));d=dict(row);name=d.get(b'EDID',b'').rstrip(b'\0').decode('cp1252')
            if t==b'GLOB':self.g[i]=struct.unpack('<f',d[b'FLTV'])[0]
            if t==b'INFO':
                assert fl&0x2000 or b'SCDA' not in d,('a script the game would never run',hex(i));self.infos[path[-1][1] if isinstance(path[-1][1],int) else R.ui(path[-1][1])].append(self.info(i,row));continue
            if t==b'DIAL':self.dials[i]=(name,d.get(b'FULL',b'').rstrip(b'\0').decode('cp1252'))
            if name:self.named[name]=i
        self.g.setdefault(0x38,12.);self.g.setdefault(0x39,1.)
    def info(self,i,row):
        out=dict(id=i,said=[],when=[],to=[],scripts=[],bye=0);refs=[]
        for k,v in row:
            if k==b'DATA':out['bye']=v[2]&1
            elif k==b'NAM1':out['said'].append(v.rstrip(b'\0').decode('cp1252').strip())
            elif k==b'CTDA':out['when'].append(struct.unpack('<I4s5I',v))
            elif k==b'TCLT':out['to'].append(R.ui(v))
            elif k==b'SCHR':out['scripts'].append([b'',[]])
            elif k==b'SCDA':out['scripts'][-1][0]=v
            elif k==b'SCRO':out['scripts'][-1][1].append(R.ui(v))
        return out
    def ask(self,c,who):
        kind,value,fn,arg,_,run,_=c;v=self.g[R.ui(value)] if kind&4 else struct.unpack('<f',value)[0]
        x={71:lambda:float(arg==self.named.get('FCF1Is_'+who)),74:lambda:self.g[arg],14:lambda:self.av[arg],47:lambda:self.items[arg],70:lambda:float(self.sex==arg),18:lambda:self.g[0x38]}[fn]()
        return {0:abs(x-v)<1e-4,1:abs(x-v)>1e-4,2:x>v,3:x>=v,4:x<v,5:x<=v}[kind>>5]
    def fits(self,info,who):
        # Conditions joined by "or" belong together, the rest must all hold.
        some=False
        for n,c in enumerate(info['when']):
            some=some or self.ask(c,who)
            if not c[0]&1:
                if not some:return False
                some=False
        return True
    def first(self,dial,who):return next((i for i in self.infos[dial] if self.fits(i,who)),None)
    def run(self,script):
        code,refs=script;p=0
        while p<len(code):
            op,n=struct.unpack_from('<HH',code,p);p+=4
            if op==0x1c:op,n=struct.unpack_from('<HH',code,p);p+=4
            body=code[p:p+n];p+=n
            if op==0x15:
                form=refs[struct.unpack_from('<H',body,1)[0]-1];stack=[];e=body[5:];q=0
                assert struct.unpack_from('<H',body,3)[0]==len(e)
                while q<len(e):
                    assert e[q]==32;q+=1
                    if e[q:q+1]==b'G':stack.append(self.g[refs[struct.unpack_from('<H',e,q+1)[0]-1]]);q+=3;continue
                    w=re.match(rb'[^ ]+',e[q:]).group().decode();q+=len(w)
                    if re.fullmatch(r'[\d.]+',w):stack.append(float(w));continue
                    b,a=stack.pop(),stack.pop();stack.append(float({'+':a+b,'-':a-b,'*':a*b,'/':a/b if b else 0,'==':a==b,'!=':a!=b,'>':a>b,'<':a<b,'>=':a>=b,'<=':a<=b}[w]))
                self.g[form],=stack
            else:
                args=[];q=2
                for _ in range(struct.unpack_from('<H',body)[0]):
                    k=body[q:q+1]
                    if k==b'r':args.append(refs[struct.unpack_from('<H',body,q+1)[0]-1]);q+=3
                    else:args.append(struct.unpack_from('<i',body,q+1)[0]);q+=5
                if op==0x1002:self.items[args[0]]+=args[1]
                elif op==0x1052:self.items[args[0]]-=args[1]
                else:self.log.append((hex(op),args))
    def talk(self,who,*picks,start=None):
        """Greet somebody and choose replies by a piece of their words. Answers everything that was said."""
        info=self.first(0xc8,who);said=[];assert info,(who,'has nothing to say')
        for pick in (*picks,None):
            said+=info['said'];self.run(info['scripts'][0]);self.run(info['scripts'][1]);rows={self.dials[t][1]:n for t in info['to'] if (n:=self.first(t,who))};self.rows=rows
            if pick is None:return said,list(rows),info
            got=next((r for r in rows if pick.lower() in r.lower()),None);assert got,(who,'cannot be told',pick,'only',list(rows));info=rows[got]
    def let(self,name,value):self.g[self.named['FCF1'+name]]=float(value)
    def see(self,name):return self.g[self.named['FCF1'+name]]
def walk(town,who,most=400):
    """Try every reply from every greeting state reachable now and name dead ends."""
    seen=set();dead=[];todo=[i for i in town.infos[0xc8] if any(c[2]==71 and c[3]==town.named['FCF1Is_'+who] for c in i['when'])];first=len(todo)
    while todo:
        i=todo.pop()
        if i['id'] in seen:continue
        seen.add(i['id'])
        if not i['to'] and not i['bye']:dead.append(i['id'])
        for t in i['to']:
            if not town.infos[t]:dead.append((i['id'],town.dials[t][1]))
            todo+=town.infos[t]
    return first,len(seen),dead
def reach(town,who,name,value,most=1500):
    """Find a way to talk somebody into something, from the state the town is in now, and leave the town in that state."""
    g,items=dict(town.g),dict(town.items);todo=[()];seen=set()
    for _ in range(most):
        if not todo:break
        path=todo.pop(0);town.g=dict(g);town.items.clear();town.items.update(items);town.log=[];said,rows,info=town.talk(who,*path)
        if (town.items[town.named['FCF1'+name]] if name in ('Bug','Recorder','DogTags') else town.see(name))==value:return path
        key=(info['id'],tuple(sorted(town.g.items())))
        if key not in seen:seen.add(key);todo+=[path+(r,) for r in rows]
    raise AssertionError((who,'can never bring about',name,value))
def story(town):
    """Both sides of the quest, one conversation after another. What happens between them is what the town's script does."""
    import copy
    new=copy.deepcopy((town.g,town.items))
    def step(title,who,name,value):p=reach(town,who,name,value);print('  ',title,'in',len(p),'replies',[r[:40] for r in p] if '-v' in sys.argv else '')
    print('Killian\'s side');step('meet Killian','killian','M_junkkill_5',1);town.let('M_junkkill_5',2);town.let('M_junkkill_2',1);step('take his job','killian','G36',1);assert town.items[town.named['FCF1Bug']]==1
    step('Gizmo offers money','gizmo','G39',1);town.let('G39',0);town.let('G42',1);step('bring the proof','killian','G104',1);step('go with Lars','lars','S_lars_5',1)
    town.let('G38',1);town.let('G104',2);assert town.talk('killian')[0];assert town.talk('lars')[0]
    town.g,town.items=copy.deepcopy(new);print('Gizmo\'s side');step('take his job','gizmo','G39',1);town.let('G37',1);town.items[town.named['FCF1DogTags']]=1;done=copy.deepcopy((town.g,town.items));step('be paid','gizmo','X_payment',1000);town.g,town.items=done;step('show him the proof','gizmo','G39',2);assert town.items[town.named['FCF1DogTags']]==0;assert town.talk('gizmo')[0]
    town.g,town.items=copy.deepcopy(new);print('Shop');p=[()]
    while p:
        q=p.pop(0);town.g=dict(new[0]);town.log=[];_,rows,_=town.talk('killian',*q)
        if any(o==hex(0x1173) for o,_ in town.log):print('   opens in',len(q),'replies',[r[:40] for r in q]);break
        assert len(q)<7;p+=[q+(r,) for r in rows]
    else:raise AssertionError('no way to the shop')
if __name__=='__main__':
    t=Town();t.av[9]=8;bad=0
    for who in sorted(n[7:] for n in t.named if n.startswith('FCF1Is_')):
        first,steps,dead=walk(t,who);bad+=len(dead)
        if '-v' in sys.argv or dead or not first:print(who,'greetings',first,'steps',steps,'dead ends',dead[:4])
    print(len(t.dials),'topics',sum(map(len,t.infos.values())),'responses',bad,'dead ends')
    story(t);sys.exit(bool(bad))
