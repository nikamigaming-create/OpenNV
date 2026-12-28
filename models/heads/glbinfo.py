import sys,json,struct
for f in sys.argv[1:]:
    b=open(f,'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);print(f,len(b)//1024,'KB')
    A=j['accessors']
    for m in j['meshes']:
        for p in m['primitives']:print(' mesh',m['name'],'tris',A[p['indices']]['count']//3,'v',A[p['attributes']['POSITION']]['count'],A[p['attributes']['POSITION']]['min'],A[p['attributes']['POSITION']]['max'],list(p['attributes']),m.get('extras',{}).get('targetNames'))
    print(' mats',[(m['name'],m.get('alphaMode'),m.get('alphaCutoff'),m.get('doubleSided')) for m in j['materials']])
    print(' images',[(i['name'],i['mimeType'],j['bufferViews'][i['bufferView']]['byteLength']//1024) for i in j['images']])
    s=j['skins'];print(' skins',len(s),[ (j['nodes'][k]['name']) for k in s[0]['joints']][:12],len(s[0]['joints']))
    print(' nodes',[(n['name'],n.get('translation'),n.get('rotation')) for n in j['nodes'] if 'Head' in n['name'] or 'Neck' in n['name'] or 'Spine' in n['name'] or 'bones' in n['name']])
