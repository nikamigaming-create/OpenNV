from text import *
def origin(pic,back,patches,box=None):
    b=art(back); r=[]
    for p in patches:
        s,x,y=find(pic,b.crop(p),box)[0]; r.append((s,x-p[0],y-p[1]))
    return r
def cut(n,boxes):
    i=art(n).copy()
    for b in boxes: i.paste((0,0,0,0),b)
    return i
def at(pic,o,items,box=None,n=1):
    for t in items:
        im,name=(t,'img') if not isinstance(t,(str,tuple)) else ((art(t),t) if isinstance(t,str) else (text(*t),t))
        print('  ',name,[(s,x-o[0],y-o[1]) for s,x,y in find(pic,im,box,n)])
