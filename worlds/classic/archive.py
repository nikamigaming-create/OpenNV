"""Write one New Vegas archive (BSA 104). Files with the same contents are stored once."""
import hashlib,struct
def mark(name,ext=''):
    """The number the game looks a name up by."""
    b=name.lower().encode('cp1252');low=b[-1]|(b[-2]<<8 if len(b)>2 else 0)|len(b)<<16|b[0]<<24;low|={'.kf':0x80,'.nif':0x8000,'.dds':0x8080,'.wav':0x80000000}.get(ext,0);mid=end=0
    for c in b[1:-2]:mid=(mid*0x1003f+c)&0xffffffff
    for c in ext.encode():end=(end*0x1003f+c)&0xffffffff
    return ((mid+end)&0xffffffff)<<32|low
def write(path,files,kinds=0x18):
    """files: {'folder\\name.ext': path or bytes}."""
    folders={}
    for name,data in files.items():
        folder,leaf=name.lower().replace('/','\\').rsplit('\\',1);stem,dot,ext=leaf.rpartition('.');folders.setdefault(folder,[]).append((mark(stem,dot+ext),leaf,data))
    order=sorted(folders,key=mark)
    for f in order:
        folders[f].sort(key=lambda r:r[0]);assert len({r[0] for r in folders[f]})==len(folders[f]),('two names look alike to the game',f)
    leaves=b''.join(r[1].encode('cp1252')+b'\0' for f in order for r in folders[f]);count=sum(map(len,folders.values()));names=sum(len(f)+1 for f in order)
    blocks=36+16*len(order);body=blocks+sum(len(f)+2+16*len(folders[f]) for f in order)+len(leaves);head=[];lists=[];at=body;stored={};data=[];p=blocks
    for f in order:
        head.append(struct.pack('<QII',mark(f),len(folders[f]),p+len(leaves)));raw=bytes([len(f)+1])+f.encode('cp1252')+b'\0'
        for h,leaf,d in folders[f]:
            d=d if isinstance(d,bytes) else d.read_bytes();key=hashlib.sha1(d).digest()
            if key not in stored:stored[key]=at;data.append(d);at+=len(d)
            raw+=struct.pack('<QII',h,len(d),stored[key])
        lists.append(raw);p+=len(raw)
    path.write_bytes(struct.pack('<4s8I',b'BSA\0',104,36,3,len(order),count,names,len(leaves),kinds)+b''.join(head)+b''.join(lists)+leaves+b''.join(data));return count,len(data)
