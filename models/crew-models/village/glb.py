import json,struct,sys
for p in sys.argv[1:]:
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; g=json.loads(b[20:20+n]); print('==',p)
    for x in g['nodes']:
        if 'mesh' in x:
            m=g['meshes'][x['mesh']]
            for q in m['primitives']:
                a=g['accessors'][q['attributes']['POSITION']]; print(x['name'],x.get('translation'),g['materials'][q['material']]['name'],[round(v,2) for v in a['min']],[round(v,2) for v in a['max']],a['count'])
        else: print('node',x['name'],x.get('translation'))
