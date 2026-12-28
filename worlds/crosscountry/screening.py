"""Review every gameplay frame against the selected live eye before retiring takes.

Run locally after mastering. The 4:5 delivery has two margins. Exclude them
from image metrics to detect a lost source, a jump or a framing error.
"""
import json
import subprocess
import sys
import cv2
import numpy as np
from .campaign import BIN,OUT,FPS,H,W,check


def player(p):
    cap=cv2.VideoCapture(str(p))
    if not cap.isOpened():raise OSError(str(p))
    return cap


def image(cap):
    ok,rgb=cap.read()
    if not ok:raise ValueError('Early end of movie')
    return rgb


def patch(frame):
    return cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(86,92),
                      interpolation=cv2.INTER_AREA).astype(np.float32)


def report(stem,cuts,*,captions=False):
    cv2.setNumThreads(2)
    path=OUT/(stem+'.mp4')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error',
        '-show_entries','stream=codec_type,codec_name,nb_frames,width,height,duration,channels,sample_rate:stream_tags=language',
        '-of','json',str(path)]))['streams']
    print(info,flush=True)
    v,a,*sub=info
    total=sum(c.count for c in cuts)
    if (v['codec_name'],v['width'],v['height'],int(v['nb_frames']))!=('h264',W,H,total):
        raise ValueError(v)
    if (a['codec_name'],a['channels'],int(a['sample_rate']))!=('aac',2,48000):
        raise ValueError(a)
    if abs(float(a['duration'])-total/FPS)>.03:raise ValueError(a['duration'])
    if captions and (len(sub)!=1 or sub[0]['tags']['language']!='eng' or
                     sub[0]['codec_name']!='mov_text' or int(sub[0]['nb_frames'])<2):
        raise ValueError('Missing text')
    pub=player(path)
    raw=None
    frames=0
    errors=[]
    brightness=[]
    jumps=[]
    repeats=[]
    try:
        for c in cuts:
            if c.clip in ('waste-title','slate'):
                for k in range(c.count):image(pub)
                continue
            meta=check(c)
            raw=player(BIN/(c.clip+'.mp4'))
            first=round(c.start*meta['fps']/FPS)
            raw.set(cv2.CAP_PROP_POS_FRAMES,first)
            last=first-1
            previous=None
            for i in range(c.count):
                where=round((c.start+i)*meta['fps']/FPS)
                while last<where:
                    source=image(raw)
                    last+=1
                row=meta['frames'][where]
                if row.get('repeated') or row.get('readRetryExhausted'):
                    repeats.append((c.clip,where))
                actual=patch(image(pub)[100:1250,2:1077])
                expected=patch(source)
                frames+=1
                brightness.append((round(float(actual.mean()),2),c.clip,where))
                errors.append((round(float(abs(actual-expected).mean()),3),c.clip,where))
                if previous is not None:
                    jumps.append((round(float(abs(actual-previous).mean()),3),c.clip,where))
                previous=actual
            raw.release()
            raw=None
        if pub.grab():raise ValueError('Extra frame')
    finally:
        if raw is not None:raw.release()
        pub.release()
    print('Live frames',frames,'repeated',repeats,'darkest',min(brightness),
          'largest mean luma difference from source',max(errors),flush=True)
    print('Largest in-shot changes',sorted(jumps,reverse=True)[:6])
    if max(errors)[0]>8 or min(brightness)[0]<4 or repeats:
        raise ValueError('Review selected take')
    subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-xerror','-i',str(path),'-f','null','-'],check=True)


if __name__=='__main__':
    from .premiere import edit
    if len(sys.argv)!=1:raise SystemExit('Use python -m worlds.crosscountry.screening')
    report('Filthy-Casuals',edit(),captions=True)
