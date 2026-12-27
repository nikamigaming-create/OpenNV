"""Timed mono speech from one opted-in background application.

The output device, its volume and the desktop mix are never touched. Only
22050 Hz signed mono buffers are sampled. Reads are bounded and one-shot.
"""
from contextlib import contextmanager
from collections import namedtuple,Counter
import ctypes as c
import struct,hashlib,time
import numpy as np
import camera as display
import flat_desktop as host

LIMIT=12*1024**2
event=struct.Struct('<Q10I')
Record=namedtuple('Record','clock type id rate channels bits capacity pos size extra hz data')

def unpack(blob):
    records=[]
    p=0
    while p<len(blob):
        if p+event.size>len(blob):raise ValueError('Truncated event')
        row=event.unpack_from(blob,p)
        p+=event.size
        n=row[8]
        if row[1] not in range(1,8) or n>LIMIT or p+n>len(blob):raise ValueError('Unexpected speech record')
        if n and (row[1]!=1 or row[3:6]!=(22050,1,16) or n%2 or row[7]+n>row[6]):
            raise ValueError('Invalid speech format')
        records.append(Record(*row,blob[p:p+n]))
        p+=n
    return records

class Voices:
    gate=ptr=mapping=None
    def __init__(self,pid,hwnd):
        self.pid=pid
        self.hwnd=hwnd
        prefix='Local\\'+host.guard(pid,hwnd)
        try:
            self.mapping=host.require(display.open_map(6,False,prefix+'_Sound'),'Private speech output')
            self.ptr=host.require(display.map_view(self.mapping,6,0,0,LIMIT+64),'Private speech buffer')
            self.gate=host.require(display.open_event(2,False,prefix+'_ReadSound'),'Private speech gate')
            self.check()
        except BaseException:self.close();raise
    def check(self):
        tag,pid,used,lost,seq=struct.unpack('<5I',c.string_at(self.ptr,20))
        if tag!=0x31435541 or pid!=self.pid or used>LIMIT:raise ValueError('Wrong speech owner')
        return used,lost,seq
    def __enter__(self):
        try:
            used,lost,seq=self.check()
            if used:c.memset(self.ptr+64,0,used)
            self.epoch=seq+1
            c.memmove(self.ptr+8,struct.pack('<3I',0,0,self.epoch),12)
            host.require(display.arm(self.gate),'Record speech')
            return self
        except BaseException:self.close();raise
    def read(self):
        host.guard(self.pid,self.hwnd)
        host.require(display.disarm(self.gate),'Stop recording speech')
        # A writer may still be returning a span to the audio driver.
        time.sleep(.018)
        n,lost,seq=self.check()
        if lost or seq!=self.epoch:raise ValueError(('Speech event loss',lost))
        body=c.string_at(self.ptr+64,n)
        if (n,lost,seq)!=self.check():raise ValueError('Speech changed during read')
        return unpack(body)
    def close(self):
        if self.gate:
            display.disarm(self.gate)
            host.dispose(self.gate);self.gate=None
        if self.ptr:
            display.unmap(self.ptr);self.ptr=None
        if self.mapping:host.dispose(self.mapping);self.mapping=None
    def __exit__(self,*args):self.close()

def info(events):
    kinds=Counter((r.rate,r.channels,r.bits,r.type) for r in events)
    return {'.'.join(map(str,k)):v for k,v in sorted(kinds.items())}
def probe(events):
    rows=[r for r in events if r.type==1]
    if len(rows)!=1 or rows[0].size!=4410:raise ValueError(('Missing speech test',info(events)))
    test=np.frombuffer(rows[0].data,'<i2')
    if not np.array_equal(test,np.arange(2205)%17-8):raise ValueError('Different speech samples')
    plays=[r for r in events if r.type==2 and r.id==rows[0].id]
    if len(plays)!=1 or plays[0].pos:raise ValueError('Unexpected Play count')
    return plays[0].clock

def playbacks(rows,seconds,begin):
    """Reconstruct only samples submitted by the game, relative to its own
    Play calls. Honour looped streaming rewrites as well as short buffers.
    A missing byte range stays unknown. Never fill a hole with a reference.
    """
    stores={};sources={};active={};out=[]
    frames=round(seconds*22050)
    def advance(key,clock,final=False):
        if key not in active:return
        item=active[key];play=item['play'];buf=stores[key]
        capacity=len(buf)//2
        duration=round((clock-play.clock)*22050/10000000.)
        if not (play.extra&1):duration=min(duration,capacity-play.pos//2)
        want=max(0,min(frames-item['offset'],duration))
        j=item['written']
        while j<want:
            src=(play.pos//2+j)%capacity
            num=min(capacity-src,want-j)
            dst=item['offset']+j
            if dst<0:
                j+=min(num,-dst);continue
            item['samples'][dst:dst+num]=np.frombuffer(buf,dtype='<i2',offset=src*2,count=num)
            j+=num
        item['written']=j
        if final:
            del active[key]
            if j>800 and np.any(item['samples']):out.append(item)
    stop=round((begin+seconds)*1e7)
    # The producer stamps each event at the driver boundary, before acquiring
    # the publication lock. Serialise by that stamp for concurrent submissions.
    for r in sorted(rows,key=lambda x:x.clock):
        if (r.rate,r.channels,r.bits)!=(22050,1,16) or not 0<r.capacity<=LIMIT or r.capacity%2:continue
        if r.clock>stop:break
        key=r.id
        if r.type==7 and r.pos in stores:
            stores[key]=stores[r.pos]
            sources[key]=r.pos
        if r.type in (1,2,6):
            if key not in stores:
                if sum(len(x) for x in stores.values())+r.capacity>64*1024**2:raise ValueError('Speech allocation limit')
                stores[key]=bytearray(r.capacity)
        if r.type==1:
            buf=stores[key]
            if len(buf)!=r.capacity:raise ValueError('Changed buffer')
            for k in tuple(active):
                if stores[k] is buf:advance(k,r.clock)
            buf[r.pos:r.pos+r.size]=r.data
        if r.type in (3,4,5):advance(key,r.clock,True)
        if r.type==2 and key in stores and r.hz==r.rate and r.pos%2==0 and r.pos<r.capacity:
            if len(active)+len(out)>=75:raise ValueError('Too many concurrent sounds')
            advance(key,r.clock,True)
            active[key]=dict(play=r,written=0,offset=round((r.clock-round(begin*1e7))*22050/1.e7),samples=np.zeros(frames,'<i2'))
    for k in tuple(active):advance(k,stop,True)
    return out

def choose(events,seconds,begin,reference,correlate):
    """Select a recorded voice by waveform. The reference is used only for
    scoring. The return data is always the submitted, time-stamped PCM.
    """
    play=playbacks(events,seconds,begin)
    best=None;score=-1.
    stats=[]
    for item in play:
        r=item['play']
        if item['written']<len(reference)*.70:
            stats.append((r.id,item['offset'],item['written'],'short'));continue
        samples=item['samples'].astype('float64')/32768.
        lag,c=correlate(samples,reference)
        stats.append((r.id,item['offset'],item['written'],round(c,4)))
        if c>score:best=item;score=c;match=lag
    if best is None or score<.46:
        raise ValueError(('No verified in-game speech',info(events),stats[:8]))
    raw=best['samples'].tobytes()
    r=best['play']
    details=dict(stream='DirectSound game submission',events=info(events),
                 selected=r.id,trigger=r.clock,playhead=r.pos,flags=r.extra,buffer=r.capacity,
                 observedSamples=best['written'],sampleRate=r.rate,correlation=round(score,6),
                 aligned=match,pcmHash=hashlib.sha256(raw).hexdigest())
    return raw,details
