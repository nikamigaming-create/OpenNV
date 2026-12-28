"""Match two complete right-eye spectator frames from the private VR test.

Labels occupy their own matte. A single JPG is the user's side-by-side
proof, independent of the route diagram and free of game-window pixels.
"""
import json
import math
import subprocess
from .records import OUT,WORK
from .titles import Image,ImageDraw,lettering,WHITE,SAFFRON,BLACK

def run():
    bin=WORK/'shots'
    trips=[json.loads((bin/('views-'+n+'.json')).read_text()) for n in ('one','two')]
    a,b=[trip[0]['plan'] for trip in trips]
    assert a//4!=b//4 and a%4!=b%4
    lane=0 if (a^b)&1 else 1
    pair=[trip[lane] for trip in trips]
    left,right=pair
    for field in ['type','heading','height','pitch','weather','eye']:
        assert left[field]==right[field],(field,left,right)
    assert math.dist(left['player'][:2],right['player'][:2])<1
    assert abs(left['player'][2]-right['player'][2])<8
    inputs=[]
    pid=None
    matte=bin/'comparison.png'
    target=OUT/'The-Long-Haul-Same-Pass.jpg'
    board=Image.new('RGBA',(2080,1360),BLACK)
    d=ImageDraw.Draw(board)
    lettering(d,43,'T H E   W A S T E    /    S A N D Y   V A L L E Y','arialnb',27,SAFFRON,4,1040)
    for n,ac in enumerate(pair):
        name=ac['clip']
        assert ac['type']=='spectator' and ac['eye']=='right'
        meta=json.loads((bin/(name+'.json')).read_text())
        assert meta['width']==1032 and meta['height']==1104
        assert meta['eye']=='right' and meta['transportVersion']==2
        assert meta['encodedFrames']==len(meta['frames'])==48
        assert meta['repeatedFrames']==0 and all(f['projectionViews']==2 for f in meta['frames'])
        assert not pid or pid==meta['pid']
        pid=meta['pid']
        inputs+=['-ss','1','-i',str(bin/(name+'.mp4'))]
        label=('GOODSPRINGS' if n==0 else 'JEAN FREIGHT')+'     /     PLAN  '+str(ac['plan']+1).zfill(2)
        lettering(d,101,label,'AGENCYB',47,WHITE,4,516+n*1048)
        d.rectangle((1048*n,150,1048*n+1031,1253),fill=(0,0,0,0))
    half='EAST' if lane else 'WEST'
    lettering(d,1305,f'{half} BEND     /     SAME LOOKOUT     /     TTWVR SIMULATOR     /     SPECTATOR CAMERA',
              'arialnb',26,WHITE,4,1040)
    try:
        board.save(matte)
        subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-i',str(matte),
             '-filter_complex','[0:v]pad=1048:1104[l];[l][1:v]hstack=2,pad=2080:1360:0:150[v];[v][2:v]overlay=format=auto',
             '-frames:v','1','-q:v','2',str(target)],check=True)
        assert Image.open(target).size==board.size
    finally:matte.unlink(missing_ok=True)
    print('Matched',pid,half,'plans',a+1,b+1,'height difference',round(abs(left['player'][2]-right['player'][2])/70,4),'m',target)

if __name__=='__main__':run()
