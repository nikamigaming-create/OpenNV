import time
p='runtime/config/classic-cast-v1.json'; s=open(p,'rb').read().decode('utf-8')
a='"MouthSad": 2}, "Hair": "HairBun", "HairColor": "a4a29c", "Wears": ["ArroyoElder", "ElderHood"]'
assert s.count(a)==1, 'row changed'; s=s.replace(a,a.replace('"Hair": "HairBun", ',''))
s=s.replace("the Chosen One's mother, grey hair under a woven hood","the Chosen One's mother, her head deep in a woven hood")
for turn in range(30):
    try:
        open(p,'r+b').close(); f=open(p,'wb'); f.write(s.encode('utf-8')); f.close(); print('written'); break
    except OSError as e: time.sleep(3)
