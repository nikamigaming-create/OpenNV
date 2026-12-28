"""Takes the best seats found by the gun hands audit into seats.json: land-seats.py <log>..."""
import json,re,sys
W='D:/code/OpenNV/local/weapon-models/'; seats=json.load(open(W+'seats.json')); n=0
for p in sys.argv[1:]:
    for m in re.finditer(r'SEAT (\S+) (\S+) (\S+) (\S+)',open(p,encoding='utf8',errors='replace').read()): seats[m[1]]=[float(m[2]),float(m[3]),float(m[4])]; n+=1
json.dump(seats,open(W+'seats.json','w',newline='\n'),indent=1); print(n,'seats')
