"""Generate mechanical forwarding methods using the local Windows SDK at build time.
Only the standard public Direct3D9 interfaces are used. No executable inspection.
"""
from pathlib import Path
import re,sys,os
def methods(header,name,expected):
    section=header.split('DECLARE_INTERFACE_('+name+', IUnknown)',1)[1].split('#ifdef D3D_DEBUG_INFO',1)[0].split('};')[0]
    rows=re.findall(r'STDMETHOD(_?)\(([^)]+)\)\(THIS(?:_\s+([^)]*))?\)\s*PURE;',section)
    if len(rows)!=expected:raise ValueError((name,len(rows)))
    for typed,signature,args in rows:
        ret,fun=map(str.strip,signature.split(',',1)) if typed else ('HRESULT',signature.strip())
        args=args.strip().replace('D3DPRIMITIVETYPE,','D3DPRIMITIVETYPE PrimitiveType,')
        if fun=='MultiplyTransform':args='D3DTRANSFORMSTATETYPE State, CONST D3DMATRIX* pMatrix'
        if fun in ('SetLight','GetLight') and args.endswith('*'):args+=' pLight'
        names=[re.search(r'(\w+)\s*(?:\[[^\]]*\])?$',arg).group(1) for arg in args.split(',') if arg.strip()]
        yield ret,fun,args,', '.join(names)
def emit(root,name,size):
    sdk=next(p for base in os.environ['INCLUDE'].split(';') if base and (p:=Path(base)/'d3d9.h').is_file())
    header=sdk.read_text('cp1252')
    dst=root/(name+'.inc')
    with dst.open('w',encoding='ascii') as file:
        for ret,fn,args,call in methods(header,name,size):
            if fn in {'AddRef','Release','QueryInterface','CreateDevice','GetDirect3D','Present','Reset'}:continue
            intro=''
            if fn in ('CreateTexture','CreateCubeTexture','CreateVolumeTexture'):
                intro='if(Pool==D3DPOOL_MANAGED){Pool=D3DPOOL_DEFAULT; Usage|=D3DUSAGE_DYNAMIC;} '
            if fn in ('CreateVertexBuffer','CreateIndexBuffer'):
                intro='created+=Length; if(Pool==D3DPOOL_MANAGED){Pool=D3DPOOL_DEFAULT; if(Length<3000000)Usage|=D3DUSAGE_DYNAMIC;} '
            if fn in ('DrawPrimitive','DrawIndexedPrimitive','DrawPrimitiveUP','DrawIndexedPrimitiveUP'):intro='++draws; '
            if ret=='HRESULT' and fn.startswith('Create'):
                body=f'const auto result=inner->{fn}({call}); if(FAILED(result))warn("{fn}",result); return result;'
                if fn in ('CreateVertexBuffer','CreateIndexBuffer'):
                    body=body.replace('",result);','",result,Length);')
            else:body=f'return inner->{fn}({call});'
            print(f'{ret} STDMETHODCALLTYPE {fn}({args}) override {{ {intro}{body} }}',file=file)

if __name__=='__main__':
    out=Path(sys.argv[1]).resolve(strict=True)
    emit(out,'IDirect3D9',17);emit(out,'IDirect3DDevice9',119)
