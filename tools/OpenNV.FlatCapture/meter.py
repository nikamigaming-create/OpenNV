"""Read the recorder's public status. No game process or input access."""
import ctypes as c, ctypes.wintypes as w,json,re,time
import struct
import flat_desktop as host

def status():
    p=host.qa/'session.json'
    if not p.is_file():return {'state':'idle'}
    d=json.loads(p.read_bytes())
    name=d['desktop']
    if not re.fullmatch('OpenNVPrivate_[a-f0-9]{24}',name):raise ValueError('Unexpected session label')
    info={'state':'starting','kind':d['kind'],'age':round(time.time()-d['begin'],2)}
    open_map=host.api(host.k,'OpenFileMappingW',c.c_void_p,w.DWORD,w.BOOL,w.LPCWSTR)
    read=host.api(host.k,'MapViewOfFile',c.c_void_p,c.c_void_p,w.DWORD,w.DWORD,w.DWORD,c.c_size_t)
    close=host.api(host.k,'UnmapViewOfFile',w.BOOL,c.c_void_p)
    data=open_map(4,False,'Local\\'+name+'_Sound')
    info['audioDevice']=bool(data)
    if data:host.dispose(data)
    data=open_map(4,False,'Local\\'+name+'_Pictures')
    if not data:return info
    try:
        ptr=host.require(read(data,4,0,0,64),'Display status')
        try:
            values=struct.unpack('<16I',c.string_at(ptr,64))
            if values[:2]!=(0x39564346,1):raise RuntimeError('Unexpected display metadata')
            info.update(state='running',nonInput=name.casefold()!=host.input_name().casefold(),pid=values[2],received=values[4],
                presents=values[5],readErrors=values[6],epoch=values[7],lastCapture=list(values[8:10]),draws=values[11],graphics=values[12],
                status=values[14])
        finally:close(ptr)
    finally:host.dispose(data)
    return info
if __name__=='__main__':print(json.dumps(status()))
