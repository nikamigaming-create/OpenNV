from inv import *
P('back/Multi-take',0,0)
W('MOVE ITEMS',76,10,'Large',PL,170)
its=[k for k in S if k.startswith('sprites/items') and 'syringe' in k or 'stim' in k][:1]
if its: I(its[0],90,78,'guibig',True)
W('x 5',138,106)
sp=art('font/spin_large'); print(sp.size)
fw=sp.width//14
for i,c in enumerate('00005'): SC.alpha_composite(sp.crop((int(c)*fw,0,int(c)*fw+fw,sp.height)),(223+15*i,46))
def key(p,w,x,y): 
    P('btn/'+p+'_up',x,y); a=art('btn/'+p+'_up').width; W(w,x,y+2,'Large',PL,a)
for d in range(10):
    x,y=(0,3) if d==0 else ((d-1)%3,2-(d-1)//3); key('roundsm',str(d),179+int(x*39),98+int(y*30.7))
key('roundlg','CLEAR',179+39,98+int(3*30.7)); key('roundlg','ALL',24,131)
knob('small',24,190,'DONE');knob('small',24,215,'CANCEL',4)
o=Image.new('RGB',(1300,520)); o.paste(SC.convert('RGB').crop((0,0,322,254)).resize((644,508)),(0,0)); q=Image.open('man/i12_2.png').convert('RGB'); o.paste(q.resize((q.width*2,q.height*2)),(650,0)); o.save('o.png')
