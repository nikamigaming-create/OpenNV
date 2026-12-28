"""Pictures of the originals, for looking only."""
import sys; from sprsheet import *
def strip(name, seqs, out, dirs=(0,1,2,3,4,5,6,7), z=3, bg=(120,120,130)):
    rows=[]
    for q,st in seqs:
        ims=[]
        for d in dirs:
            try: im,_,_,_=pic('sprites/'+name+'.spr',seqname=q if isinstance(q,str) else None,index=q if isinstance(q,int) else None,direction=d,step=st); b=im.getbbox(); im=im.crop(b).resize(((b[2]-b[0])*z,(b[3]-b[1])*z),Image.LANCZOS)
            except Exception as e: print(q,d,e); im=Image.new('RGBA',(10,10))
            ims.append(im)
        rows.append(ims)
    w=max(i.width for r in rows for i in r)+8; h=max(i.height for r in rows for i in r)+8
    S=Image.new('RGB',(w*len(dirs),h*len(rows)),bg)
    for j,r in enumerate(rows):
        for i,im in enumerate(r): S.paste(im,(i*w+(w-im.width)//2,j*h+h-im.height),im)
    S.save(out); print(out,S.size)
if __name__=='__main__':
    n=sys.argv[1]
    if len(sys.argv)==2:
        _,size,_,seq,an=read('sprites/'+n+'.spr'); print(size,[(s[0],len(s[1])) for s in seq])
    else: strip(n,[(a.split(':')[0],int(a.split(':')[1])) for a in sys.argv[3:]],sys.argv[2])
