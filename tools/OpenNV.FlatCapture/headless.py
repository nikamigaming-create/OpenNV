"""Operate one unsaved flat TTW instance without using the input desktop."""
from pathlib import Path
import argparse,json,os,re,shutil,subprocess as sp,sys,uuid
import flat_desktop as host
import itinerary,fixture,meter,director

def show(value):print(json.dumps(value,indent=2),flush=True)
def doctor():
    """Read-only preflight. No launch, mount or rendering."""
    report={'desktop':'WinSta0' if host.name(host.get_station()).casefold()=='winsta0' else 'unavailable',
            'tools':str(host.home),'status':meter.status(),'privateSlot':str(fixture.slot.game)}
    checks={name:bool(shutil.which(name)) for name in ('pwsh','ffmpeg','ffprobe','python')}
    checks['inputSeparate']=bool(host.input_name()) and not host.current().startswith('OpenNVPrivate_')
    checks['gate']=fixture.GATE.is_file()
    checks['organizer']=(fixture.MO/'portable.txt').is_file()
    checks['profileBackupClear']=not any(p.exists() for p in (fixture.slot.binding,fixture.slot.original,fixture.BACKUP,fixture.PRIVATE_DLL))
    checks['build']=all((host.state/'build'/p).is_file() for p in ['display.exe','dsound.dll','d3d9.dll',fixture.PLUGIN])
    checks['observer']=Path(os.environ.get('FC_GHIDRUST_WIN32','D:/Dev/Tools/Ghidrust/builds/wow64-i686-codex-nogpu/i686-pc-windows-msvc/release/ghidrust.exe')).is_file()
    checks['dependencies']=False
    try:
        import cv2,numpy
        checks['dependencies']=True
        if report['status']['state']!='idle':raise RuntimeError('Recording service in use')
        report['studio']=str(fixture.STUDIO)
        report['pluginCount']=len(fixture.inspect_profile())
        report['game']=fixture.slot.identity(fixture.GAME/'FalloutNV.exe')
        report['localSaves']=len(fixture.protected())
        checks['game']=report['game']['version']=='1.4.0.525'
        checks['profile']=True
    except Exception as ex:report['detail']=str(ex);checks['profile']=False
    ok=report['desktop']=='WinSta0' and all(checks.values())
    show(dict(report,checks=checks,ready=ok))
    return 0 if ok else 1

def status():
    doc=meter.status()
    path=host.qa/'session.json'
    if path.exists():
        d=director.sessiondir(json.loads(path.read_bytes())['desktop'])
        info=d/'open.json'
        if info.exists():doc['live']=json.loads(info.read_bytes())
        track=d/'runtime.log'
        if track.exists() and doc.get('pid'):
            records=director.messages(track,doc['pid'])
            if records:doc['last']=records[-1]
    show(doc)

def start(mode,plan=None):
    ps=shutil.which('pwsh')
    if not ps:raise FileNotFoundError('PowerShell 7')
    if host.current().startswith('OpenNVPrivate_'):raise RuntimeError('No nested sessions')
    if not fixture.GATE.is_file():raise FileNotFoundError('Configure FC_FLAT_STUDIO with a dedicated profile and a graphics queue')
    if mode not in ('restore','test'):fixture.inspect_profile()
    env={'FC_FLAT_STUDIO':str(fixture.STUDIO.resolve()),'FC_FLAT_GAME':str(fixture.GAME.resolve())}
    if plan:
        director.check_spec(plan)
        host.qa.mkdir(parents=True,exist_ok=True)
        job=host.qa/(uuid.uuid4().hex+'.json')
        director.put(job,json.dumps(plan))
        env['FC_SESSION_JOB']=str(job)
    try:
        # No game arguments or source code can be supplied by an itinerary.
        for k in ('FC_REGION','FC_LEGS','FC_CAST_ROLL','FC_VISIT','FC_SCENE_COMPARE','FC_PRIVATE_SESSION','FC_SCREEN_LINE','FC_TRAVEL'):
            os.environ.pop(k,None)
        os.environ.update(env)
        cmd=[ps,'-NoLogo','-NoProfile','-NonInteractive','-File',host.home/'worker.ps1','-Mode',mode]
        return host.launch(cmd,mode in ('test','restore'))
    finally:
        if plan:job.unlink(missing_ok=True)

def readings(args):
    script=fixture.STUDIO/'booth.py'
    if not (script.is_file() and (fixture.STUDIO/'read_run.ps1').is_file()):
        raise RuntimeError('The local, authored campaign adapter is not installed')
    if not 1<=len(args.visits)<=34 or not all(re.fullmatch(r'[a-z0-9_]{2,64}(?:@[0-3])?',a) for a in args.visits):
        raise ValueError('Use a list of private speaker keys and optional @0 to @3')
    if len({s.split('@')[0] for s in args.visits})!=len(args.visits):raise ValueError('Duplicate reading')
    if len(' '.join(args.visits))>1100:raise ValueError('Too many characters for this adapter')
    return sp.call([sys.executable,'-B','-u',script,'read',args.era,' '.join(args.visits)],cwd=fixture.STUDIO)

def main(args=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='mode',required=True)
    for name,why in [('doctor','check prerequisites with no writes'),('build','compile the local x86 tools'),
                     ('test','verify timed video and silent audio in isolation'),('status','read live frame counters without filming'),
                     ('restore','recover a portable fixture after an interrupted session'),('finish','end an open live session')]:
        sub.add_parser(name,help=why)
    for name in ('run','check'):
        v=sub.add_parser(name,help='validate'+(' and run' if name=='run' else '')+' a JSON itinerary')
        v.add_argument('file',type=Path)
        if name=='run':v.add_argument('--content',choices=['base','project'],default='base')
    for name in ('serve','observe'):
        v=sub.add_parser(name,help='take typed requests as they arrive' if name=='serve' else 'let the engine run without control events')
        v.add_argument('--seconds',type=int,required=True)
        v.add_argument('--content',choices=['base','project'],default='base')
        if name=='observe':
            v.add_argument('--cell',help='enter this cell once before observing')
            v.add_argument('--film',help='record instead of sampling status only')
    v=sub.add_parser('send',help='request one typed step on the running game')
    v.add_argument('action',help='JSON object')
    v=sub.add_parser('readings',help='run the local verified cast adapter')
    v.add_argument('--era',choices=['both','fallout-1','fallout-2'],default='both')
    v.add_argument('visits',nargs='+')
    a=p.parse_args(args)
    if a.mode=='doctor':return doctor()
    if a.mode=='status':return status()
    if a.mode=='build':
        if meter.status()['state']!='idle':raise RuntimeError('Wait for the private game to finish')
        return sp.call(['cmd.exe','/d','/c','build.cmd'],cwd=host.home)
    if a.mode in ('test','restore'):return start(a.mode)
    if a.mode=='readings':return readings(a)
    if a.mode in ('send','finish'):
        q=itinerary.load('['+a.action+']') if a.mode=='send' else [{'action':'finish'}]
        if len(q)!=1:raise ValueError('One live action at a time')
        return show(director.send(q[0]))
    steps=[]
    serve=0
    if a.mode in ('run','check'):
        if not a.file.is_file() or a.file.stat().st_size>32*1024:raise ValueError('Provide a small local itinerary')
        steps=itinerary.load(a.file.read_bytes())
        if a.mode=='check':return show([itinerary.item(q) for q in steps])
    elif a.mode=='observe':
        if a.cell:steps.append({'action':'cell','id':a.cell})
        steps.append(dict(action='film',seconds=a.seconds,name=a.film) if a.film else dict(action='watch',seconds=a.seconds))
    elif a.mode=='serve':serve=itinerary.whole(a.seconds,10,780)
    return start(a.content,dict(steps=steps,serve=serve,content=a.content))
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,RuntimeError) as exc:
        print('Stopped:',exc,file=sys.stderr);sys.exit(1)
