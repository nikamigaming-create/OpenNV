from bar import *
SC=Image.new('RGBA',(800,600),(40,40,48,255))
GR=(60,248,0);PL=(224,198,84)
def P(n,x,y): SC.alpha_composite(art(n).convert('RGBA'),(int(x),int(y)))
def W(s,x,y,f='Monitor',c=GR,cen=None):
    t=text(s,'fnt_'+f,back=(0,0,0,0),col=c)
    if cen: x=x+(cen-t.width)//2
    SC.alpha_composite(t,(int(x),int(y)))
def I(n,x,y,which='guismall',mid=False):
    im,l,t=gui(n,which)
    if mid: SC.alpha_composite(im,(int(x-im.width/2),int(y-im.height/2)))
    else: SC.alpha_composite(im,(int(x+l),int(y-im.height)))
def knob(size,x,y,w,k=3): P(f'btn/{size}/{k}',x,y); P(f'btn/{size}/up',x,y); W(w,x+32,y+2,'Medium',PL)
D=ImageDraw.Draw(SC)
