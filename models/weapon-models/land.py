TURN={'rocket_launcher':'@-90'}
"""Copies the finished models into the worktree and points every weapon at its own."""
import json,glob,os,re,shutil,sys
sys.path.insert(0,r'D:\code\OpenNV\local\model-gallery'); import standins as s
W='D:/code/OpenNV/local/weapon-models/'; R='D:/code/OpenNV/runtime/'
made={}; bare=set()
for p in glob.glob(W+'out/*/*.json'):
    n=os.path.basename(p)[:-5]; i=json.load(open(p)); made[i['pid']]=n; bare|={n} if i['match']==0 else set(); shutil.copy(p[:-5]+'.glb',R+f'assets/classic/props/{n}.glb')
twin={351:[500],292:[496],293:[497],426:[486]}
for a,b in twin.items():
    if a in made: made.update({x:made[a] for x in b})
_,rows=s.weapons(R[:-1]); rows=[w for w in rows if w['pid'] in made]
def load(p): b=open(R+p,'rb').read().decode(); return b.replace('\r\n','\n'),'\r\n' in b
def save(p,t,c): json.loads(t); open(R+p,'wb').write((t.replace('\n','\r\n') if c else t).encode())
# in the hand
t,c=load('config/classic-humanoids-v1.json'); done=set()
for pid,n in made.items():
    t,k=re.subn(r'(\{"Pid": %d,\s*"WeaponAnimation": \d+,\s*"Model": )"[^"]+"'%pid,r'\1"own:%s"'%(n+TURN.get(n,'')),t); done|={pid} if k else set()
save('config/classic-humanoids-v1.json',t,c); print('not held:',[made[p] for p in made if p not in done])
# on the ground
t,c=load('config/classic-world-assets-v1.json'); i=t.index('"Props": [')+len('"Props": ['); depth=0; j=i; spans=[]
while True:
    ch=t[j]
    if ch=='{': start=j if depth==0 else start; depth+=1
    if ch=='}':
        depth-=1
        if depth==0: spans.append((start,j+1))
    if ch==']' and depth==0: break
    j+=1
keep=[]
for a,b in spans:
    r=json.loads(t[a:b]); p=r.get('Pids')
    if p and any(x in made for x in p):
        rest=[x for x in p if x not in made]
        if not rest: continue
        r['Pids']=rest; keep.append(json.dumps(r,indent=2).replace('\n','\n    '))
    else: keep.append(t[a:b])
new={}; upright={'grenade_frag','grenade_plasma','grenade_pulse','molotov','holy_grenade','mega_power_fist','power_fist','rock','gold_nugget','uranium_ore','boxing_gloves','plated_boxing_gloves'}
for w in rows: new.setdefault((w['pid'],w['ground']),set()).add('fallout-2' if w['game'][-1]=='2' else 'fallout-1')
fresh=[]
for (pid,ground),games in sorted(new.items()):
    r=dict(ArtPattern='^'+re.escape(ground).replace('\\-','-')+'$',Pids=[pid],Campaigns=sorted(games),FitSourceArt=False,Exact=True,Model='own:'+made[pid])
    if made[pid] not in upright: r['PitchDegrees']=90
    fresh.append(json.dumps(r,indent=2).replace('\n','\n    '))
t=t[:i]+'\n    '+',\n    '.join(fresh+keep)+'\n  '+t[j:]; save('config/classic-world-assets-v1.json',t,c)
# the pictures
t,c=load('config/classic-prop-models-v1.json'); por={made[w['pid']]:'' if made[w['pid']] in bare|{'phazer','zip_gun'} else 'art/inven/'+w['bag'] for w in rows}; t,k=re.subn(r'"Portraits": \{[^}]*\}',lambda m:'"Portraits": '+json.dumps(dict(sorted(por.items())),indent=2).replace('\n','\n  '),t); assert k==1; save('config/classic-prop-models-v1.json',t,c)
names={w['pid']:w['name'] for w in rows}; order=sorted((p for p in made if not any(p in b for b in twin.values())),key=lambda p:(p not in done,next(w['hold'] for w in rows if w['pid']==p),p)); open('show.txt','w').write('\n'.join(f'{p}|{names[p]}|' for p in order))
print(len(made),'models',len(fresh),'ground rows; missing names:',[made[p] for p in made if p not in names])
