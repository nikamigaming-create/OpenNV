import zipfile,glob,struct,os,collections
R='D:/SteamLibrary/steamapps/common/Fallout Tactics/core/'
Z={}
for f in glob.glob(R+'*.bos'):
    z=zipfile.ZipFile(f)
    for n in z.namelist(): Z[n.lower().replace('\\','/')]=(z,n)
def raw(n):
    n=n.lower()
    if os.path.exists(R+n): return open(R+n,'rb').read()
    z,k=Z[n]; return z.read(k)
def head(n):
    b=raw(n); p=b.index(0)+1; 
    # part: name, 0, version text, 0
    q=b.index(0,p); p=q+1
    size=tuple(b[p:p+3]); fx,fy=struct.unpack('<ii',b[p+3:p+11]); p+=14
    def I():
        nonlocal p; v=struct.unpack('<i',b[p:p+4])[0]; p+=4; return v
    seqs=[]; 
    for _ in range(I()):
        k=I(); st=struct.unpack('<%dh'%k,b[p:p+2*k]); p+=2*k; mv=struct.unpack('<%df'%k,b[p:p+4*k]); p+=4*k
        l=I(); nm=b[p:p+l].decode('cp1252'); p+=l; a=struct.unpack('<h',b[p:p+2])[0]; p+=2
        seqs.append((nm,st,a,round(sum(mv),2)))
    return size,(fx,fy),seqs,len(b)
