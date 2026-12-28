"""bsa.py: takes the few surface pictures the game's own named surfaces use out of the user's installation, for preview pictures only (ref/, never shipped)."""
import struct,zlib,sys,pathlib
D=pathlib.Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data');out=pathlib.Path(__file__).parent/'ref'/'surfaces';out.mkdir(parents=True,exist_ok=True)
want={w.replace('/','\\').lower() for w in sys.argv[1:]}
for f in ('Fallout - Textures.bsa','Fallout - Textures2.bsa'):
    with open(D/f,'rb') as b:
        _,ver,off,flags,nd,nf,ld,lf,_=struct.unpack('<4s8I',b.read(36));dirs=[struct.unpack('<QII',b.read(16)) for _ in range(nd)];rows=[]
        for _,n,_ in dirs:
            k=b.read(1)[0];name=b.read(k)[:-1].decode('latin1').lower();rows+=[(name,*struct.unpack('<QII',b.read(16))) for _ in range(n)]
        names=b.read(lf).decode('latin1').split('\0')
        for (d,_,size,at),n in zip(rows,names):
            p=d+'\\'+n.lower()
            if p not in want:continue
            packed=bool(flags&4)^bool(size&0x40000000);b.seek(at);raw=b.read(size&0x3fffffff)
            if flags&0x100:raw=raw[1+raw[0]:]
            if packed:raw=zlib.decompress(raw[4:])
            (out/n.lower()).write_bytes(raw);print(p,len(raw))
