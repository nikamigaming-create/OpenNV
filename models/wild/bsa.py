"""bsa.py archive word word: lists the files of an archive whose paths hold all the words."""
import struct,sys
def names(path):
    f=open(path,'rb'); h=struct.unpack('<4sIIIIIIII',f.read(36)); n=h[4]
    counts=[struct.unpack('<QII',f.read(16)) for _ in range(n)]
    out=[]
    for _,c,_o in counts:
        l=f.read(1)[0]; d=f.read(l)[:-1].decode('latin1')
        f.read(16*c); out.append((d,c))
    ns=f.read(h[7]).split(b'\0'); i=0
    for d,c in out:
        for k in range(c): yield (d+'/'+ns[i].decode('latin1')).replace('\\','/'); i+=1
for p in names(sys.argv[1]):
    if all(w in p for w in sys.argv[2:]): print(p)
