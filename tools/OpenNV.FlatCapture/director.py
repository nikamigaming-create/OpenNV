"""Bounded, single-client command exchange on one private desktop."""
import os,time,json,re,math,uuid
from pathlib import Path
import itinerary
import flat_desktop as desk
import fixture
from meter import status

def put(path,text):
    fixture.check_local(path)
    tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        with tmp.open('x',encoding='ascii',newline='') as f:f.write(text)
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

def sessiondir(name):
    if not re.fullmatch(r'OpenNVPrivate_[0-9a-f]{24}',name):raise ValueError('Invalid worker ID')
    root=desk.state/name
    fixture.check_local(root)
    return root

def messages(path,pid):
    """Discard only an unfinished last line while the game is flushing."""
    if not path.exists():return []
    if path.stat().st_size>512*1024:raise ValueError('Unexpected reply volume')
    raw=path.read_bytes()
    result=[]
    for line in raw[:raw.rfind(b'\n')+1].decode('ascii').splitlines():
        t,kind,k,*values=line.split()
        found=dict(at=int(t),event=kind,id=int(k))
        for field in values:
            name,val=field.split('=',1)
            num=float(val)
            if name in found or not math.isfinite(num):raise ValueError('Corrupt status')
            found[name]=num
        if not result:
            if found['event']!='pid' or found['id']!=pid:raise ValueError('Unexpected native recorder')
        elif found['event'] not in ('ready','request','done'):raise RuntimeError(('Game stopped the session',found))
        if result and result[-1]['at']>found['at']:raise ValueError('Nonmonotonic replies')
        result.append(found)
    return result

class Director:
    def __init__(self,pid,hwnd,limit):
        self.pid=pid;self.hwnd=hwnd
        self.root=sessiondir(desk.guard(pid,hwnd))
        if str(self.root)!=os.environ.get('FC_PRIVATE_SESSION'):raise ValueError('Another worker is active')
        self.deadline=time.monotonic()+itinerary.whole(limit,45,1120)
        self.last=0;self.actions=[];self.history=[]
        self.current=None
    def alive(self,margin=0):
        if time.monotonic()+margin>=self.deadline:raise TimeoutError('Graphics budget exhausted')
        desk.guard(self.pid,self.hwnd)
    def wait(self,event,timeout):
        until=time.monotonic()+timeout
        log=self.root/'runtime.log'
        while time.monotonic()<until:
            self.alive()
            for reply in reversed(messages(log,self.pid)):
                if reply['event']==event and reply['id']==self.last:
                    if reply.get('ttw')!=1:raise ValueError(('TTW not confirmed',reply))
                    self.current=reply
                    return reply
            time.sleep(.056)
        raise TimeoutError(('No response to',self.last,event))
    def call(self,command):
        self.alive()
        self.last+=1
        put(self.root/'step.txt',str(self.last)+' '+command)
        return self.wait('done',66 if command.startswith(('world ','cell ')) else 12)
    def ready(self):
        self.wait('ready',420)
        until=time.monotonic()+25
        while time.monotonic()<until:
            sample=self.call('status')
            if sample['main']==1 and sample['at']>=2000:
                m=status()
                if m.get('pid')!=self.pid or not m.get('nonInput') or m.get('readErrors'):
                    raise RuntimeError(('Wrong initial display',m))
                print('READY',self.pid,'TTW, private graphics, recording disabled',flush=True)
                return
            time.sleep(.35)
        raise TimeoutError('No main menu')
    def observe(self,seconds):
        """Let the real engine run with no control events. Check the counters
        before and after. Status samples are callback reads only.
        """
        self.alive(seconds+1)
        first=status()
        end=time.monotonic()+seconds
        history=[self.call('status')]
        while time.monotonic()<end:
            time.sleep(min(1,max(0,end-time.monotonic())))
            history.append(self.call('status'))
        last=status()
        if any(x.get('pid')!=self.pid or not x.get('nonInput') for x in (first,last)):
            raise RuntimeError('Display ownership changed')
        if last['presents']<=first['presents'] or first['received']!=last['received'] or last['readErrors']!=first['readErrors']:
            raise RuntimeError('No display progress or unexpected recording')
        return dict(framesRendered=last['presents']-first['presents'],framesRecorded=0,observations=history)
    def film(self,item):
        import camera
        self.alive(item['seconds']+8)
        dest=desk.state/'media'
        fixture.check_local(dest)
        dest.mkdir(exist_ok=True)
        p=dest/(item['name']+'.mp4')
        record=p.with_suffix('.json')
        tmp=dest/(item['name']+'.part.mp4')
        for f in (p,record,tmp):
            fixture.check_local(f)
            if f.exists():raise FileExistsError('Choose a new clip name or retire the prior result: '+str(f))
        if sum(f.stat().st_size for f in dest.glob('*.mp4'))+min(160,5*item['seconds']+6)*1024**2>=875*1024**2:
            raise ValueError('Review and retire old clips before recording more')
        try:
            before=self.call('status')
            report=camera.video(self.pid,self.hwnd,item['seconds'],tmp)
            after=self.call('status')
            if report['renderedPictures']<.79*report['frames'] or report['worstMs']>76 or report['captureErrors']:
                raise ValueError(('Insufficient screen cadence',report['renderedPictures'],report['frames'],report['worstMs']))
            from subprocess import run,CREATE_NO_WINDOW
            probe=run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames','-of','json',tmp],
                      capture_output=True,check=True,timeout=10,creationflags=CREATE_NO_WINDOW)
            image,=json.loads(probe.stdout)['streams']
            if int(image['nb_frames'])!=report['frames'] or [image['width'],image['height']]!=report['resolution']:
                raise ValueError('Incomplete encoded clip')
            proof=dict(kind='diagnostic',audio=False,before=before,after=after,display=report,sha256=fixture.slot.sha(tmp))
            tmp.rename(p)
            try:put(record,json.dumps(proof,indent=1))
            except BaseException:p.unlink();raise
            return dict(file=str(p),sha256=proof['sha256'],frames=report['frames'],unique=report['renderedPictures'],audio=False)
        finally:tmp.unlink(missing_ok=True)
    def perform(self,action):
        self.alive()
        itinerary.validate(self.actions+[action])
        command=itinerary.item(action)
        op=action['action']
        self.actions.append(action)
        if op=='watch':result=self.observe(action['seconds'])
        elif op=='film':result=self.film(action)
        else:
            result=self.call(command)
            if op in ('world','cell','look') and (result.get('main')!=0 or result.get('ui')!=0):
                raise RuntimeError(('Unexpected menu',result))
            if op=='world':
                coords=[math.floor(result[k]/4096) for k in ('x','y')]
                if coords!=[action['x'],action['y']]:raise ValueError(('Wrong cell coordinates',coords))
            if op=='look' and (abs((result['yaw']-action['yaw']+180)%360-180)>1.2 or abs(result['pitch']-action['pitch'])>1.2):
                raise ValueError(('View moved or clamped',result))
        self.history.append(dict(request=action,result=result))
        print('ACK',self.pid,command,'native sequence',self.last,flush=True)
        return result

    def live(self,seconds):
        """One request at a time. Idle intervals are free-running game time."""
        self.alive(seconds+1)
        until=time.monotonic()+seconds
        marker=self.root/'open.json'
        put(marker,json.dumps(dict(pid=self.pid,ends=time.time()+seconds)))
        try:
            req=self.root/'queue.json'
            reply=self.root/'reply.json'
            while time.monotonic()<until:
                self.alive()
                if not req.exists():
                    time.sleep(.1);continue
                if req.stat().st_size>1536:raise ValueError('Oversized request')
                value=json.loads(req.read_bytes())
                if set(value)!={'token','action'} or not re.fullmatch('[0-9a-f]{32}',value['token']):
                    raise ValueError('Malformed request')
                tok=value['token']
                q=value['action']
                response={'token':tok,'pid':self.pid}
                try:
                    itinerary.item(q)
                    # Do not accept work that would outlive this live window.
                    reserve=66 if q['action'] in ('cell','world') else q.get('seconds',0)+2
                    if time.monotonic()+reserve>until and q['action']!='finish':
                        raise ValueError('Too little time left in this session')
                    itinerary.validate(self.actions+[q])
                except ValueError as ex:
                    response['error']=str(ex)
                else:
                    try:response['result']=self.perform(q)
                    except BaseException as ex:
                        response['error']=str(ex)
                        raise
                finally:
                    put(reply,json.dumps(response))
                    req.unlink(missing_ok=True)
                if q['action']=='finish' and 'result' in response:
                    # The reply is consumed before removing the job directory.
                    for _ in range(40):
                        if not reply.exists():break
                        time.sleep(.05)
                    return
        finally:marker.unlink(missing_ok=True)
    def execute(self,spec):
        success=False
        try:
            self.ready()
            for q in spec['steps']:self.perform(q)
            if spec.get('serve'):self.live(spec['serve'])
            if not self.actions or self.actions[-1]['action']!='finish':self.call('finish')
            success=True
        finally:
            out=dict(pid=self.pid,succeeded=success,mode=spec['content'],history=self.history,display=status())
            put(desk.qa/'last-session.json',json.dumps(out,indent=1))

def send(q):
    itinerary.item(q)
    job=desk.qa/'session.json'
    if not job.exists():raise RuntimeError('No private game is active')
    root=sessiondir(json.loads(job.read_bytes())['desktop'])
    p=root/'open.json'
    if not p.is_file():raise RuntimeError('No live command window. Check status first.')
    lease=json.loads(p.read_bytes())
    m=status()
    if not m.get('nonInput') or m.get('pid')!=lease['pid'] or lease['ends']<time.time():
        raise RuntimeError('The game session has changed')
    token=uuid.uuid4().hex
    lock=root/'client'
    out=root/'reply.json'
    temp=root/(token+'.json')
    with lock.open('x',encoding='ascii') as access:
        access.write(token)
    try:
        temp.write_text(json.dumps(dict(token=token,action=q)),encoding='ascii')
        temp.rename(root/'queue.json')
        stop=time.monotonic()+max(80,q.get('seconds',0)+30)
        while time.monotonic()<stop:
            if out.exists():
                data=json.loads(out.read_bytes())
                if data['token']==token:
                    if data['pid']!=lease['pid']:raise ValueError('Unexpected game')
                    out.unlink()
                    if 'error' in data:raise RuntimeError(data['error'])
                    return data
            if not p.is_file():break
            time.sleep(.09)
        raise TimeoutError('No acknowledgement. Check the session before retrying.')
    finally:
        temp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)

def check_spec(spec):
    if set(spec)!={'steps','content','serve'} or spec['content'] not in ('project','base'):
        raise ValueError('Unrecognised session plan')
    if spec['steps']:itinerary.validate(spec['steps'])
    if spec['serve']:
        itinerary.whole(spec['serve'],10,780)
        if spec['steps']:raise ValueError('Start live mode separately')
    elif not spec['steps']:raise ValueError('An action is required')
    return spec

if __name__=='__main__':
    import sys
    pid,window,limit=sys.argv[1:4]
    with open(os.environ['FC_SESSION_JOB'],'rb') as f:plan=check_spec(json.load(f))
    Director(int(pid),window,int(limit)).execute(plan)
