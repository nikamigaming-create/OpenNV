"""Writes outputs/Start here.html from whatever lies in outputs/. Run it again after anything is added or removed."""
import cv2,os,html,json,hashlib
from datetime import date
from urllib.parse import quote
R='D:/code/OpenNV/outputs/'; P=R+'.pictures/'; os.makedirs(P,exist_ok=True); cv2.setNumThreads(2)
ABOUT={
'The Long Haul':('The hub with the big map, the truck stop and the road. Runs in New Vegas on the flat screen.',['The stories of the other lands on the map','The stop\'s diner, housing, own room and map game','The accidents that throw you into each land','Anything in the headset']),
'High Water':('The squad story in flooded Miami. Runs in New Vegas.',['The first mission from start to finish','The squad\'s voices','Anything in the headset']),
'Fighting ring':('Side-on fights with brutal endings and comic hits.',['Everything. The moves work in a first test in New Vegas, but no fight is filmed yet']),
'Pinball and arcade':("Astr0's Funhouse, the Mojave in miniature under glass.",['The other pinball and arcade machines','The room at the stop where they stand']),
'Filthy Casuals in VR':('The headset mod for Tale of Two Wastelands. Filmed in the headset simulator, not in a real headset.',['The same films for New Vegas in the headset without Tale of Two Wastelands']),
'Filthy Casuals flat':('The same mod on a normal screen.',['Every film, there are only two pictures. Races, Easy Pete and breaking bottles run in the game but are not filmed','Pool, riding and driving on the flat screen']),
'Older worlds':('Fallout 1, 2, Tactics and The Waste rebuilt inside New Vegas.',['Tactics as one big land, filmed from the ground','A quest played from start to finish on film']),
'Models and faces':('People, weapons and things we made ourselves.',[]),
'OpenNV the program':('Our own program that reads your game files. It comes last.',['Fallout 3 from Vault 101 to Megaton on film','Goodsprings to Primm on film']),
'Packages to install':('What can be put into Mod Organizer 2 today.',['The Long Haul as a package','High Water as a package','Filthy Casuals for New Vegas in the headset']),
}
V=('.mp4','.webm'); I=('.jpg','.png'); body=[]; nav=[]; counts=[0,0,0]
for d in [*ABOUT,*sorted(x for x in os.listdir(R) if os.path.isdir(R+x) and x[0]!='.' and x not in ABOUT)]:
    text,todo=ABOUT.get(d,('',[])); cards=[]; f=sorted(os.listdir(R+d)) if os.path.isdir(R+d) else []
    for n in sorted(f,key=lambda n:(not n.endswith(V),n)):
        p=f'{R}{d}/{n}'; name,e=os.path.splitext(n); url=quote(f'{d}/{n}'); st=os.stat(p); day=date.fromtimestamp(st.st_mtime); when=f'{day.day} {day:%b}'
        if e in V:
            t=hashlib.md5(f'{n}{st.st_size}'.encode()).hexdigest()[:12]+'.jpg'; c=cv2.VideoCapture(p); s=int(c.get(7)/(c.get(5) or 1))
            if not os.path.exists(P+t):
                best=None
                for at in (.2,.4,.6,.8):
                    c.set(1,int(c.get(7)*at)); ok,im=c.read()
                    if ok and (best is None or im.std()>best.std()): best=im
                k=480/max(best.shape[:2]); cv2.imwrite(P+t,cv2.resize(best,None,fx=k,fy=k,interpolation=cv2.INTER_AREA),[1,80])
            counts[0]+=1; cards.append(f'<button data-v="{url}"><img loading="lazy" src=".pictures/{t}" alt=""><b>{html.escape(name)}</b><small>{s//60}:{s%60:02} · {when}</small></button>')
        elif e in I: counts[1]+=1; cards.append(f'<button data-i="{url}"><img loading="lazy" src="{url}" alt=""><b>{html.escape(name)}</b><small>Picture · {when}</small></button>')
        else: counts[2]+=1; cards.append(f'<div class="file"><b>{html.escape(name)}</b><small>{st.st_size/1e6:.0f} MB · {when}</small></div>')
    i=d.lower().replace(' ','-'); nav.append(f'<a href="#{i}">{html.escape(d)} <small>{len(cards)}</small></a>')
    body.append(f'<section id="{i}"><h2>{html.escape(d)}</h2><p>{html.escape(text)}</p><div class="grid">{"".join(cards)}</div>'+(f'<div class="todo"><h3>Not made yet</h3><ul>{"".join("<li>"+html.escape(x)+"</li>" for x in todo)}</ul></div>' if todo else '')+'</section>')
page=('''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>What we have made</title><style>
*{box-sizing:border-box}body{margin:0;background:#14130f;color:#ece5d3;font:16px/1.45 "Segoe UI",sans-serif}header,section{max-width:1500px;margin:auto;padding:28px 28px 8px}
h1{font-size:34px;margin:0 0 4px}h2{font-size:25px;margin:0;color:#f2b544}h3{font-size:15px;margin:0 0 4px}p{margin:4px 0 14px;color:#b9b09a}
nav{position:sticky;top:0;z-index:2;background:#14130ff2;border-bottom:1px solid #3a362b;padding:10px 28px;display:flex;flex-wrap:wrap;gap:6px 18px}nav a{color:#ece5d3;text-decoration:none}nav a:hover{color:#f2b544}small{color:#a39a84}
section{scroll-margin-top:80px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px}
button,.file{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:2px}button:focus-visible{outline:2px solid #f2b544;outline-offset:4px}button img{width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:6px;background:#000}button:hover b{color:#f2b544}
.file{cursor:auto;border:1px solid #3a362b;border-radius:6px;padding:12px}.todo{margin:18px 0 10px;border-left:3px solid #b5532f;padding:2px 14px}.todo ul{margin:0;padding-left:18px;color:#d3c9b1}
dialog{border:0;background:#000;color:#ece5d3;padding:0;max-width:96vw;max-height:96vh}dialog::backdrop{background:#000c}dialog video,dialog img{display:block;max-width:96vw;max-height:88vh}dialog div{padding:8px 14px;display:flex;justify-content:space-between;gap:20px}dialog button{color:#f2b544}
</style><header><h1>What we have made</h1><p>%s films, %s pictures and %s packages. Click one to play it. Newest version only.</p></header><nav>%s</nav>%s
<dialog><span></span><div><b></b><button>Close</button></div></dialog><script>
const d=document.querySelector('dialog'),s=d.querySelector('span'),shut=()=>{s.textContent='';d.close()};
document.querySelectorAll('[data-v],[data-i]').forEach(b=>b.onclick=()=>{const v=b.dataset.v,e=document.createElement(v?'video':'img');e.src=v||b.dataset.i;if(v){e.controls=true;e.autoplay=true}s.replaceChildren(e);d.querySelector('b').textContent=b.querySelector('b').textContent;d.showModal()});
d.querySelector('button').onclick=shut;d.onclick=e=>{if(e.target===d)shut()};d.onclose=()=>s.textContent='';
</script></html>'''.replace('%','%%').replace('%%s','%s'))%(*counts,''.join(nav),''.join(body))
open(R+'Start here.html','w',encoding='utf-8').write(page); used={x.split('"')[0] for x in page.split('.pictures/')[1:]}
for t in os.listdir(P):
    if t not in used: os.remove(P+t)
print(counts)
