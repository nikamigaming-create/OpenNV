"""Verify the Sandy Valley original sign overlay is exactly two new records."""
import hashlib,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from plugin_records import records, fields, body
from build_loop import SIGN_REF,SIGN_STAT,SIGN_PATH,SIGN_XY,elevation
from highway import centerline

def parse(path):
    b=path.read_bytes(); out={}
    for tag,fid,fl,p,n,parent in records(b):
        if fid==0:continue
        assert fid not in out
        out[fid]=(tag, fl, body(b,fl,p,n),parent)
    return out
base,candidate=map(Path,sys.argv[1:3])
a,b=parse(base),parse(candidate)
assert set(b)-set(a)=={SIGN_STAT,SIGN_REF}
assert all(b[fid]==value for fid,value in a.items()),'Existing region record data or ownership changed'
assert b[SIGN_STAT][0]==b'STAT'
assert b[SIGN_REF][0]==b'REFR'
stat=dict(fields(b[SIGN_STAT][2]));placed=dict(fields(b[SIGN_REF][2]))
assert stat[b'MODL'].rstrip(b'\0').decode()==SIGN_PATH
assert struct.unpack('<I',placed[b'NAME'])[0]==SIGN_STAT
sx,sy=SIGN_XY
assert struct.unpack('<6f',placed[b'DATA'])==(sx,sy,8*elevation(sx,sy),0,0,0)
assert abs(sx-centerline(sy))>=640
print(f'{len(a)} exact existing records, only one new sign base and one placement, x/y {sx}/{sy}.')
print('Candidate SHA256',hashlib.sha256(candidate.read_bytes()).hexdigest())

