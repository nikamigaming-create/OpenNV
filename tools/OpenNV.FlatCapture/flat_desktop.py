"""Run only the private flat recorder or its self-test on a non-input Win32
desktop. Never activate it. Every window check is confined to our own PID
and desktop. Child processes inherit the private desktop, not the pointer.
"""
import ctypes as C, ctypes.wintypes as W, os, sys, re, uuid, subprocess as sp, shutil, msvcrt, time, json
from pathlib import Path
home=Path(__file__).resolve().parent
state=home.parents[1]/'local/flat-capture'
qa=state/'checks'
u=C.WinDLL('user32',use_last_error=True)
k=C.WinDLL('kernel32',use_last_error=True)
P=C.c_void_p
def api(lib,name,out,*args):
    f=getattr(lib,name);f.restype=out;f.argtypes=args;return f
def require(r,what):
    if not r:raise OSError(what+': '+str(C.WinError(C.get_last_error())))
    return r
create=api(u,'CreateDesktopW',P,W.LPCWSTR,P,P,W.DWORD,W.DWORD,P)
open_input=api(u,'OpenInputDesktop',P,W.DWORD,W.BOOL,W.DWORD)
close=api(u,'CloseDesktop',W.BOOL,P)
get_info=api(u,'GetUserObjectInformationW',W.BOOL,P,C.c_int,P,W.DWORD,P)
get_desktop=api(u,'GetThreadDesktop',P,W.DWORD)
get_tid=api(k,'GetCurrentThreadId',W.DWORD)
get_station=api(u,'GetProcessWindowStation',P)
owner=api(u,'GetWindowThreadProcessId',W.DWORD,W.HWND,P)
visible=api(u,'IsWindowVisible',W.BOOL,W.HWND)
def name(h):
    buf=C.create_unicode_buffer(256)
    require(get_info(h,2,buf,C.sizeof(buf),None),'Desktop identity')
    return buf.value
def current():
    return name(require(get_desktop(get_tid()),'Launch desktop'))
def input_name():
    h=require(open_input(0,False,1),'Input desktop')
    try:return name(h)
    finally:close(h)
def guard(pid=None,hwnd=None):
    wanted=os.environ.get('FC_RECORDING_DESKTOP','')
    if not re.fullmatch(r'OpenNVPrivate_[a-f0-9]{24}',wanted):raise RuntimeError('Missing private desktop')
    if current()!=wanted or input_name().casefold()==wanted.casefold():raise RuntimeError('Wrong desktop. Not starting a game.')
    if pid is not None:
        if not re.fullmatch(r'hwnd=[0-9]+',hwnd):raise ValueError('Game window required')
        h=int(hwnd[5:])
        real=W.DWORD()
        tid=require(owner(h,C.byref(real)),'Game window')
        if real.value!=pid or name(get_desktop(tid))!=wanted or not visible(h):
            raise RuntimeError('No visible game window on the private desktop')
    return wanted
class Startup(C.Structure):
    _fields_=[('cb',W.DWORD),('lpReserved',W.LPWSTR),('lpDesktop',W.LPWSTR),('lpTitle',W.LPWSTR),
              *[(key,W.DWORD) for key in ('dwX','dwY','dwXSize','dwYSize','dwXCountChars','dwYCountChars','dwFillAttribute','dwFlags')],
              ('wShowWindow',W.WORD),('cbReserved2',W.WORD),('lpReserved2',P),
              ('hStdInput',P),('hStdOutput',P),('hStdError',P)]
class Child(C.Structure):
    _fields_=[('process',P),('thread',P),('pid',W.DWORD),('tid',W.DWORD)]
spawn=api(k,'CreateProcessW',W.BOOL,W.LPCWSTR,W.LPWSTR,P,P,W.BOOL,W.DWORD,P,W.LPCWSTR,C.POINTER(Startup),C.POINTER(Child))
wait=api(k,'WaitForSingleObject',W.DWORD,P,W.DWORD)
code=api(k,'GetExitCodeProcess',W.BOOL,P,P)
dispose=api(k,'CloseHandle',W.BOOL,P)
def assigned(args,desk,probe):
    si=Startup()
    si.cb=C.sizeof(si)
    si.lpDesktop='WinSta0\\'+desk
    si.dwFlags=0x101   # STARTF_USESTDHANDLES and STARTF_USESHOWWINDOW
    si.wShowWindow=0
    ctx=Child()
    out=qa/('desktop-test.log' if probe else 'desktop-recording.log')
    with open(os.devnull,'rb') as null,open(out,'wb') as pipe:
        si.hStdInput=msvcrt.get_osfhandle(null.fileno())
        si.hStdError=si.hStdOutput=msvcrt.get_osfhandle(pipe.fileno())
        os.set_handle_inheritable(si.hStdInput,True);os.set_handle_inheritable(si.hStdOutput,True)
        cmd=C.create_unicode_buffer(sp.list2cmdline(list(map(str,args))))
        require(spawn(str(args[0]),cmd,None,None,True,sp.CREATE_NO_WINDOW,None,str(home),C.byref(si),C.byref(ctx)),'Start private process')
        dispose(ctx.thread)
        try:
            print('Private worker',ctx.pid,'input excluded',flush=True)
            if wait(ctx.process,0xffffffff)!=0:raise RuntimeError('Private worker stopped')
            status=W.DWORD()
            require(code(ctx.process,C.byref(status)),'Private worker exit')
            return status.value
        finally:dispose(ctx.process)
def launch(args,probe):
    if name(get_station()).casefold()!='winsta0':raise RuntimeError('Expected interactive station')
    desk='OpenNVPrivate_'+uuid.uuid4().hex[:24]
    before=input_name()
    if before.casefold()==desk.casefold():raise RuntimeError('Desktop collision')
    qa.mkdir(parents=True,exist_ok=True)
    # A process-scoped named mutex serialises all launch modes, including
    # flight and campaign extensions using their own graphics queues.
    mutex=api(k,'CreateMutexW',P,P,W.BOOL,W.LPCWSTR)
    lock=require(mutex(None,False,'Local\\OpenNVFlatCamera'),'Private display mutex')
    if C.get_last_error()==183:
        dispose(lock)
        raise RuntimeError('A private recording already owns this session')
    # Read, create, enumerate and write objects only. No switch or hook rights.
    h=require(create(desk,None,None,0,0xc7,None),'Create private desktop')
    session=None
    try:
        if name(h)!=desk or input_name().casefold()==desk.casefold():raise RuntimeError('Desktop must remain inactive')
        if os.environ.get('FC_SESSION_JOB'):
            folder=state/desk
            if folder.resolve()!=folder:raise ValueError('Unexpected session output')
            folder.mkdir()
            session=folder
        (qa/'session.json').write_text(json.dumps({'desktop':desk,'pid':os.getpid(),'begin':time.time(),'kind':'probe' if probe else 'game'}),encoding='ascii')
        os.environ['FC_RECORDING_DESKTOP']=desk
        os.environ['FC_FLAT_LOG']=str(qa/'projection.log')
        (qa/'projection.log').write_text('',encoding='ascii')
        p=assigned(args,desk,probe)
        print('Inactive throughout worker checks, original input desktop still current:',input_name()==before,flush=True)
        if p:
            log=qa/('desktop-test.log' if probe else 'desktop-recording.log')
            print(log.read_text(encoding='utf-8-sig',errors='replace')[-1050:],flush=True)
        return p
    finally:
        os.environ.pop('FC_RECORDING_DESKTOP',None)
        os.environ.pop('FC_FLAT_LOG',None)
        # No changes to the user's desktop. Closing the last handle retires the booth.
        (qa/'session.json').unlink(missing_ok=True)
        if current()!=desk:close(h)
        dispose(lock)
        if session and not (qa/'binding.json').exists():
            for filename in ('step.txt','open.json','reply.json','runtime.log','queue.json'):
                path=session/filename
                if path.resolve()==path and not path.is_symlink():path.unlink(missing_ok=True)
            if not any(session.iterdir()):session.rmdir()
