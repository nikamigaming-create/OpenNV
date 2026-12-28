S=D:/code/OpenNV/local/weapon-models/work
grep -haE "JOINT_PASS|Arm:" $S/g/j.log | cut -c1-300 | head -2; for i in 0 1 2; do grep -aE "^own|beyond a person|GUN_HOLD|FAILED|GUN_HANDS_" $S/g/a$i.log | cut -c1-900; done | python -c "
import sys,re
h=''
for l in sys.stdin:
    if 'GUN_HOLD' in l: h+=l.split('effort=')[1].strip()+' '
    elif 'beyond' in l: print('  ',' '.join(re.findall(r'(?:left|right) \w+ \d+',l)))
    else: print((h if l.startswith('own') else '')+l.strip()); h=''"
