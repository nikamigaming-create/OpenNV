"""One read-only Win32 observer per QA game. No memory writes or process control."""
from pathlib import Path
import subprocess as sp,json,sys,os,time
import flat_desktop as host
class Witness:
    def __init__(self):
        exe=Path(os.environ.get('FC_GHIDRUST_WIN32','D:/Dev/Tools/Ghidrust/builds/wow64-i686-codex-nogpu/i686-pc-windows-msvc/release/ghidrust.exe'))
        self.proc=sp.Popen([str(exe),'mcp'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True,encoding="utf-8",creationflags=sp.CREATE_NO_WINDOW)
        self.i=0
        meta=self.ask('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'flat-loadout-readonly','version':'1'}})['serverInfo']
        if meta['name']!='ghidrust' or int(meta["toolSurface"])<8:raise ValueError(meta)
        self.proc.stdin.write(json.dumps(dict(jsonrpc='2.0',method='notifications/initialized',params={}))+'\n')
        self.proc.stdin.flush()
    def ask(self,method,params):
        self.i+=1
        self.proc.stdin.write(json.dumps(dict(jsonrpc='2.0',id=self.i,method=method,params=params))+'\n')
        self.proc.stdin.flush()
        raw=self.proc.stdout.readline()
        if not raw:raise OSError('Win32 observer disconnected')
        ans=json.loads(raw)
        if 'error' in ans:raise OSError(ans['error'])
        return ans['result']
    def tool(self,name,**arguments):
        if name not in ['process_attach','process_modules','process_detach']:raise ValueError(name)
        obj=self.ask('tools/call',dict(name=name,arguments=arguments))
        if obj.get('isError'):raise OSError(obj['content'][0]['text'][:260])
        return json.loads(obj['content'][0]['text'])
    def modules(self,pid):
        s=self.tool('process_attach',pid=pid,mode='observe')
        try:
            if s['mode']!='observe':raise RuntimeError('Observer must be read only')
            mods=self.tool('process_modules',session_id=s['session_id'])
            names=sorted(m['name'].lower() for m in mods)
            if 'falloutnv.exe' not in names:raise ValueError('Wrong game')
            return [k for k in names if 'nvse' in k or 'stewie' in k or k in ['falloutnv.exe','usvfs_x86.dll','d3d9.dll','uio.dll','dsound.dll','opennvprivatesession.dll'] or 'johnnyguitar' in k or 'ttw' in k]
        finally:self.tool('process_detach',session_id=s['session_id'])
    def close(self):
        self.proc.stdin.close()
        self.proc.wait(8)
if __name__=='__main__':
    pid=int(sys.argv[1]);window=sys.argv[2]
    host.guard(pid,window)
    obs=Witness()
    try:
        for _ in range(12):
            host.guard(pid,window)
            names=obs.modules(pid)
            expected={'nvse_1_4.dll','usvfs_x86.dll','opennvprivatesession.dll','falloutnv.exe'}
            if expected<=set(names) and names.count('d3d9.dll')>=2:
                print('Verified owned private game',pid,'xNVSE, virtual profile, recorder and system graphics',flush=True)
                break
            time.sleep(1)
        else:raise RuntimeError(('Incomplete module list',names))
    finally:obs.close()
