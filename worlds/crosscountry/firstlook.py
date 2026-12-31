"""Short dispatch film with an unbroken fourteen-second drive."""
import json
from pathlib import Path
import tempfile,subprocess
from .records import OUT,WORK
from .titles import stamp,matte
from .score import preview

def validate_take(path,frames):
    data=json.loads(path.with_suffix('.json').read_text())
    assert data['eye']=='right' and data['transportVersion']==2
    assert (data['width'],data['height'],data['fps'])==(1032,1104,24)
    assert data['encodedFrames']==frames==len(data['frames'])
    assert all(f['projectionViews']==2 and not f['repeated'] for f in data['frames'])
    return data['pid']

def short():
    s=WORK/'shots'
    a,b=s/'westpass.mp4',s/'sandy.mp4'
    assert validate_take(a,144)==validate_take(b,336)
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        w=Path(folder)
        stamp().save(w/'title.png')
        matte(w/'pass.png','GOODSPRINGS     /     WEST PASS')
        matte(w/'drive.png','SANDY VALLEY     /     EASTBOUND')
        preview(w/'score.wav')
        output=OUT/'The-Long-Haul-West-Pass.mp4'
        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-i',str(a),'-i',str(b)]
        for name in ('pass','drive','title'):
            cmd+=['-loop','1','-framerate','24','-t','4' if name=='title' else '6' if name=='pass' else '14','-i',str(w/(name+'.png'))]
        cmd+=['-i',str(w/'score.wav')]
        graph=''
        for i in range(2):
            graph+=f'[{i}:v]scale=1080:1156:flags=lanczos,setsar=1,pad=1080:1350:0:97,format=yuv444p,eq=gamma=1.08:saturation=1.06[v{i}];'
            graph+=f'[v{i}][{2+i}:v]overlay=shortest=1:format=yuv444,format=yuv420p[ab{i}];'
        graph+='[4:v]setsar=1,format=yuv420p,fade=t=out:st=3.5:d=0.5[end];[ab0][ab1][end]concat=n=3:v=1:a=0[out]'
        cmd+=['-filter_complex',graph,'-map','[out]','-map','5:a','-c:v','libx264','-preset','fast','-crf','16',
              '-maxrate','16M','-bufsize','26M','-c:a','aac','-b:a','224k','-movflags','+faststart','-metadata',
              'title=The Long Haul | West Pass','-metadata','artist=Filthy Casuals','-t','24',str(w/'result.mp4')]
        subprocess.run(cmd,check=True)
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(w/'result.mp4')]))['streams']
        assert int(streams[0]['nb_frames'])==576 and streams[1]['channels']==2
        (w/'result.mp4').replace(output)
        print('Finished',output,output.stat().st_size)

if __name__=='__main__':short()
