from item import *
from find import *
import zipfile,glob
names=set()
for b in glob.glob(C+'*.bos'):
    try: z=zipfile.ZipFile(b)
    except Exception: continue
    names|={n for n in z.namelist() if n.lower().startswith('sprites/') and n.lower().endswith('.spr') and any(k in n.lower() for k in ('weapon','item','inventory'))}
big=Image.open('man/i11_1.png').convert('RGB')
r=[]
for n in sorted(names):
    try: im,l,t=gui(n,'guismall')
    except Exception: continue
    if im.width<12: continue
    s=find(big,im.convert('RGBA'),(15,40,185,230))
    if s: r.append((s[0][0],n.split('/')[-1],s[0][1]-l,s[0][2]-t,(l,t),im.size))
r.sort(reverse=True)
for x in r[:16]: print(x)
