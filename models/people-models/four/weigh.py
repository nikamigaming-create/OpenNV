"""weigh.py <file.glb>: what the bytes of a model are spent on, and what it holds."""
import json,struct,sys,collections
b=open(sys.argv[1],'rb').read();n=struct.unpack('<I',b[12:16])[0];d=json.loads(b[20:20+n]);V=d['bufferViews'];use=collections.Counter()
for i in d['images']:use['pictures '+i['mimeType']]+=V[i['bufferView']]['byteLength'];print(i['name'],i['mimeType'],V[i['bufferView']]['byteLength']//1024,'KB')
seen=set()
def add(k,a):
    a=d['accessors'][a]
    for v in ([a['bufferView']] if 'bufferView' in a else [])+([a['sparse']['indices']['bufferView'],a['sparse']['values']['bufferView']] if 'sparse' in a else []):
        if v not in seen:seen.add(v);use[k]+=V[v]['byteLength']
for m in d['meshes']:
    for p in m['primitives']:
        for k,a in p['attributes'].items():add(k,a)
        add('index',p['indices'])
        for t in p.get('targets',[]):
            for k,a in t.items():add('shape '+k,a)
    print(m['name'],m.get('extras',{}).get('targetNames',''))
print({k:v//1024 for k,v in use.most_common()},d.get('extensionsUsed'),[m['name'] for m in d['materials']])
