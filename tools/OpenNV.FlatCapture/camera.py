"""Read only frames a private graphics session explicitly publishes.

The producer and reader share a named, write-once-per-slot ring. The captured
video clock is the time of the first rendered frame. Each output instant takes
the closer of its two surrounding frames, without warping or playback changes.
"""
from __future__ import annotations
import ctypes as c, ctypes.wintypes as w, struct, os, sys, time, re, math, subprocess as sp
from pathlib import Path
from collections import namedtuple
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2
import flat_desktop as booth

root=Path(__file__).resolve().parents[1].parent
build=root/'local/flat-capture/build'
CAP=6
SIZE=1920*1080*4
SPAN=64+SIZE
FORMAT=0x39564346
Header=namedtuple('Header','tag version pid cap seq presents errors epoch width height hr draws versionD3D thread status backend')
Stamp=namedtuple('Stamp','seq pitch width height ticks present epoch draws format pid thread')
def bind(name,result,*args):
    op=getattr(booth.k,name);op.restype=result;op.argtypes=args;return op
open_map=bind('OpenFileMappingW',c.c_void_p,w.DWORD,w.BOOL,w.LPCWSTR)
open_event=bind('OpenEventW',c.c_void_p,w.DWORD,w.BOOL,w.LPCWSTR)
map_view=bind('MapViewOfFile',c.c_void_p,c.c_void_p,w.DWORD,w.DWORD,w.DWORD,c.c_size_t)
unmap=bind('UnmapViewOfFile',w.BOOL,c.c_void_p)
arm=bind('SetEvent',w.BOOL,c.c_void_p)
disarm=bind('ResetEvent',w.BOOL,c.c_void_p)

class Source:
    ptr=None
    memory=None
    event=None
    def __init__(self,pid,hwnd,timeout=3):
        self.pid=pid
        self.hwnd=hwnd
        prefix='Local\\'+booth.guard(pid,hwnd)
        deadline=time.monotonic()+timeout
        self.dropped=0
        try:
            while time.monotonic()<deadline:
                self.memory=open_map(4,False,prefix+'_Pictures') # FILE_MAP_READ
                if self.memory:break
                time.sleep(.04)
            if not self.memory:raise RuntimeError('The selected renderer has not published a surface')
            self.ptr=booth.require(map_view(self.memory,4,0,0,64+CAP*SPAN),'Read-only camera')
            self.event=booth.require(open_event(2,False,prefix+'_Expose'),'Exposure gate')
            header=self.stats()
            self.last=header.seq
            self.epoch=header.epoch
            self.errors=header.errors
        except BaseException:
            self.close();raise
    def stats(self):
        h=Header(*struct.unpack('<16I',c.string_at(self.ptr,64)))
        if (h.tag,h.version,h.pid,h.cap,h.versionD3D,h.backend)!=(FORMAT,1,self.pid,CAP,9,1):
            raise RuntimeError(('Unrecognised graphics owner',h))
        return h
    def close(self):
        if self.event:
            disarm(self.event)
            booth.dispose(self.event);self.event=None
        if self.ptr:unmap(self.ptr);self.ptr=None
        if self.memory:booth.dispose(self.memory);self.memory=None
    def __enter__(self):
        try:booth.require(arm(self.event),'Capture start')
        except BaseException:self.close();raise
        return self
    def __exit__(self,*args):self.close()
    def receive(self,timeout=2.5):
        stop=time.monotonic()+timeout
        while time.monotonic()<stop:
            h=self.stats()
            if h.epoch!=self.epoch or h.errors!=self.errors:raise ValueError(('Rendering changed during the take',h))
            if h.seq<=self.last:time.sleep(.00085);continue
            n=max(self.last+1,h.seq-CAP+2)
            loc=self.ptr+64+(n-1)%CAP*SPAN
            idx=Stamp(*struct.unpack('<4IQ6I',c.string_at(loc,48)))
            if idx.seq!=n:continue
            if idx.pid!=self.pid or not 1<=idx.height<=1080 or not 1<=idx.width<=1920 or idx.pitch!=idx.width*4:
                raise ValueError(('Invalid image geometry',idx))
            if idx.format not in (21,22) or idx.epoch!=self.epoch:raise ValueError(('Invalid pixel format',idx))
            buf=c.string_at(loc+64,idx.pitch*idx.height)
            if c.c_uint32.from_address(loc).value!=n:continue
            self.dropped+=n-self.last-1
            self.last=n
            return idx,np.frombuffer(buf,'u1').reshape(idx.height,idx.width,4)
        raise RuntimeError(('Timed out waiting for a rendered picture',self.stats()))

def probe():
    booth.guard()
    with sp.Popen([str(build/'display.exe')],cwd=build,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,creationflags=sp.CREATE_NO_WINDOW) as demo:
        win=demo.stdout.readline().strip()
        if not re.fullmatch('hwnd=[0-9]+',win):raise RuntimeError(('No private Direct3D device',win,demo.wait(timeout=12)))
        values=set()
        import speech
        with speech.Voices(demo.pid,win) as sound, Source(demo.pid,win) as src:
            start=0
            seen=0
            latest=0
            while not start or latest-start<17500000:
                i,p=src.receive()
                bgr=tuple(map(int,p[180,320,:3]))
                if bgr not in ((55,95,223),(88,196,37)) or not np.all(p[:,:,:3]==bgr):raise ValueError(('Wrong displayed image',bgr))
                if i.ticks<=latest:raise ValueError('Non-increasing render clock')
                start=start or i.ticks;latest=i.ticks
                seen+=1;values.add(bgr)
            if len(values)!=2 or seen<26:raise ValueError(('Missing display output',values,seen))
            print('Verified',seen,'timed Direct3D frames. Both test colours exact in all pixels. Reader missed',src.dropped,flush=True)
            play=speech.probe(sound.read())
            if not start<play<latest:raise ValueError('Speech time outside frame range')
            booth.guard(demo.pid,win)
            disarm(src.event)
            time.sleep(.2);after=src.stats()
            time.sleep(.25);idle=src.stats()
            if after.seq!=idle.seq or after.presents>=idle.presents:raise ValueError('Recording did not return to idle')
            print('Recording off, simulation continued',after.presents,idle.presents,flush=True)
        report=demo.communicate(timeout=7)
        if demo.returncode:raise RuntimeError(('Preview failed',demo.returncode,report))
        issued=re.search(r'Pulse (\d+)',report[0])
        if not issued or not 0<=play-int(issued[1])<500000:raise ValueError(('Audio timing failure',report))
        print('Verified 2205 mono samples. Play time error',round((play-int(issued[1]))/10000,3),'ms',flush=True)
        print(report[0].strip(),flush=True)
def frame_stream(src,n,fps=30):
    a,p=src.receive()
    t0=a.ticks;idx=0
    while idx<n:
        b,q=src.receive()
        if b.ticks<=a.ticks or b.present<=a.present or q.shape!=p.shape:raise ValueError('Camera discontinuity')
        while idx<n and idx*10000000*2<=(a.ticks+b.ticks-2*t0)*fps:
            yield a,p,(a.ticks-t0-idx*10000000./fps)/10000.
            idx+=1
        a,p=b,q
def video(pid,hwnd,duration,path,*,fps=30):
    if not 0<duration<=89:raise ValueError('Set a bounded capture duration first')
    cv2.setNumThreads(3)
    n=round(duration*fps)
    process=None;to_write=None
    meta=[];luma=[];mean_delta=[]
    previous=None
    try:
        with ThreadPoolExecutor(1) as pool,Source(pid,hwnd) as src:
            for stamp,img,err in frame_stream(src,n,fps):
                if process is None:
                    h,w=img.shape[:2]
                    if h%2 or w%2:raise ValueError('Non-even camera')
                    process=sp.Popen(['ffmpeg','-hide_banner','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',str(w)+'x'+str(h),'-r',str(fps),'-i','pipe:0',
                          '-an','-c:v','libx264','-preset','veryfast','-crf','14','-threads','6','-bf','0','-g','15','-maxrate','26M','-bufsize','30M','-pix_fmt','yuv420p',
                          '-movflags','+faststart','-fs','160M',str(path)],stdin=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
                yuv=cv2.cvtColor(img,cv2.COLOR_BGRA2YUV_I420)
                small=yuv[:h:24,::24].copy()
                if previous is not None:mean_delta.append(float(cv2.absdiff(previous,small).mean()))
                luma.append((float(small.mean()),float(small.std())))
                if to_write and to_write.result()!=yuv.size:raise OSError('Incomplete frame write')
                to_write=pool.submit(process.stdin.write,memoryview(yuv))
                meta.append([stamp.seq,stamp.ticks,stamp.present,stamp.draws,stamp.thread,round(err,3)])
                previous=small
            if to_write.result()!=yuv.size:raise OSError('Short frame at end')
            if len(meta)!=n or max(v[1]for v in luma)<2. or max(v[0]for v in luma)<18.:raise ValueError('Blank or incomplete game picture')
            booth.guard(pid,hwnd)
            missed=src.dropped
            end=src.stats()
        process.stdin.close()
        if process.wait(timeout=12):raise RuntimeError('Failed to encode the recorded game')
        summary=dict(pid=pid,privateDesktop=True,renderer='D3D9Ex',resolution=[w,h],fps=fps,frames=n,epoch=end.epoch,
            captureErrors=end.errors-src.errors,start=meta[0][1]/1.e7,clock='100 ns since Unix epoch',missed=missed,
            renderedPictures=len(set(m[0]for m in meta)),worstMs=max(abs(m[-1]) for m in meta),peakDelta=max(mean_delta,default=0.),
            samples=meta)
        return summary
    finally:
        if process and process.poll() is None:
            process.terminate();process.wait(timeout=8)
if __name__=='__main__':probe()
