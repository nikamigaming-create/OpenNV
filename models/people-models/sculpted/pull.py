"""pull.py <glb> <image name>: takes one picture out of a glb into out/pulled.png or .jpg, without Blender."""
import json,struct,sys
from pathlib import Path
b=Path(sys.argv[1]).read_bytes();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);d=b[28+n:]
for i in j['images']:
    if len(sys.argv)<3:print(i['name'],i['mimeType'])
    elif i['name']==sys.argv[2]:
        v=j['bufferViews'][i['bufferView']];o=v.get('byteOffset',0);p=Path(__file__).parent/'out'/('pulled.'+i['mimeType'][6:]);p.write_bytes(d[o:o+v['byteLength']]);print(p)
