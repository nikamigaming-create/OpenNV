from art import *
import sys
for n in Z.namelist():
    if n.startswith("gui/") and n.lower().endswith((".zar",".jpg",".png")):
        try: im=art(n[4:-4])
        except Exception as x: print("BAD",n,x); continue
        o="art/"+n[4:-4]+".png"; os.makedirs(os.path.dirname(o),exist_ok=True); im.save(o)
        if not n.startswith(("gui/char","gui/pip","gui/target")): print(n[4:],im.size)
