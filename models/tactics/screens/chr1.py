from text import *
F=Image.open('man/i12_0.png').convert('RGB')
def m(s,f,box=None):
    r=find(F,text(s,'fnt_'+f,back=(0,0,0,0) if f in('Large','tallthin','Medium') else (0,0,0,255)),box,1)[0]; print(s,f,round(r[0],2),r[1:])
P=art('back/CharReview')
for b in ((300,255,340,300),(600,410,760,460),(5,310,60,350),(480,38,530,66)):
    r=find(F,P.crop(b),None,1)[0]; print('art',b[:2],round(r[0],2),r[1:])
for s in ('MICK','AGE 19','MALE','HUMAN','ST','PE','LK','PERKS','STATUS','KILLS','SKILLS','PTS.'): m(s,'Large')
for s in ('Average','Hit Points 37/37','Armor Class','23','Perk rate','Level: 1','Next Level: 1000','Rank: Initiate','Reputation: Warrior','Small Guns','57%','Outdoorsman','24%'): m(s,'Monitor')
m('Status','tallthin')
for s in ('Outlines the status of','the wasteland.'): m(s,'Monitor')
for s in ('DONE','CANCEL','OPTIONS'): m(s,'Medium')
r=find(F,art('pip/status'),None,1)[0]; print('pip',r)
for k in ('splus_up','sminus_up'): print(k,find(F,art('btn/'+k),(560,40,600,90),1)[0])
sp=art('font/spin_large'); fw=13
print('spin',[find(F,sp.crop((d*fw,0,d*fw+fw,22)),(25,25,75,70),1)[0] for d in (0,8)], [find(F,sp.crop((0,0,fw,22)),(470,30,540,70),2)])
