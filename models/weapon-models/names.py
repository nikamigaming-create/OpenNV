"""Gives the moving pieces of finished models their plain names back. Blender numbers a name that another open gun already has (trigger.001)."""
import json,re,struct,sys
for p in sys.argv[1:]:
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); was=json.dumps(j)
    for row in j.get('nodes',[])+j.get('meshes',[]):
        if 'name' in row: row['name']=re.sub(r'\.\d{3}$','',row['name'])
    names=[x['name'] for x in j['nodes']]
    if len(set(names))!=len(names): raise SystemExit(f'{p}: two pieces share a name: {names}')
    if json.dumps(j)==was: continue
    q=json.dumps(j,separators=(',',':')).encode(); q+=b' '*(-len(q)%4); rest=b[20+n:]
    open(p,'wb').write(b[:8]+struct.pack('<I',20+len(q)+len(rest))+struct.pack('<I',len(q))+b[16:20]+q+rest); print(p.rsplit('/',1)[-1],names)
