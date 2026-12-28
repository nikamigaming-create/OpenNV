"""Collects how each gun is worked from the finished models into the game's own table, in metres in the model's own space."""
import json,glob,os,sys
W='D:/code/OpenNV/local/weapon-models/'; R=sys.argv[1] if len(sys.argv)>1 else 'D:/code/OpenNV/runtime/'
def has(n,piece):
    try: b=open(f'{R}assets/classic/props/{n}.glb','rb').read()
    except FileNotFoundError: return False
    k=int.from_bytes(b[12:16],'little'); return any(x.get('name')==piece for x in json.loads(b[20:20+k])['nodes'])
SPIN={'minigun':-.1216,'avenger_minigun':-.1216,'gatling_laser':-.1285,'vindicator_minigun':-.121}  # the height of the line the barrels turn about
guns={}; seats=json.load(open(W+'seats.json')) if os.path.exists(W+'seats.json') else {}  # where each lies best in the hand, found by the gun hands audit
for p in sorted(glob.glob(W+'out/*/*.json')):
    i=json.load(open(p)); h=i.get('handling'); n=os.path.basename(p)[:-5]
    if not h: continue
    if not has(n,h['feed']['piece']): continue  # its model in the game is still the one without loose pieces
    if 'worked' in i: h=i['worked']  # the kit has worked it out already
    gx,gy,m=h.get('origin',(0,0,1))  # the grip on the page, and metres to one unit of it
    sx=-1 if i['left'] and not h.get('true') else 1
    at=lambda q:[round(v,5) for v in ((q[0]-gx)*m*sx,-(q[1]-gy)*m,(q[2] if len(q)>2 else 0)*.001)]
    way=lambda q:[round(v,5) for v in (q[0]*m*sx,-q[1]*m,(q[2] if len(q)>2 else 0)*.001)]
    if 'worked' in i: at=way=lambda q:q
    f=h['feed']; out={'Feed':{k:v for k,v in dict(Kind=f['kind'],Piece=f['piece'],Way=way(f['way']),Grab=at(f['grab']),Open=f.get('open'),Pull=f.get('pull'),Each=f.get('each')).items() if v is not None}}
    if w:=h.get('work'): out['Work']={k:v for k,v in dict(Piece=w['piece'],Way=way(w['way']),Grab=at(w['grab']),Springs=w.get('springs'),Stays=w.get('stays'),Chambers=w.get('chambers'),Pivot=at(w['pivot']) if 'pivot' in w else None,Axis=w.get('axis'),Degrees=w.get('degrees'),Lift=w.get('lift'),Name=w.get('name')).items() if v is not None}
    if t:=h.get('trigger'): out['Trigger']=dict(Pivot=at(t['pivot']),Degrees=t['turn'])
    if h.get('round'): out['Round']='round'
    if n in SPIN: out['Spin']=dict(Piece='barrels',Pivot=[0,SPIN[n],0])
    if h.get('port'): out['Port']=at(h['port'])
    if n in seats: out['Seat']=seats[n]
    guns[n]=out
rows=',\n'.join(f'    {json.dumps(n)}: {json.dumps(g)}' for n,g in guns.items())
open(R+'config/classic-gun-handling-v1.json','w',encoding='utf8',newline='\n').write('{\n  "Schema": "opennv-classic-gun-handling/v1",\n  "Guns": {\n'+rows+'\n  }\n}\n'); print(len(guns),'guns')
