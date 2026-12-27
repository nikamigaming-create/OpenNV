#pragma once
// The private desktop is never activated. Accept graphics from this process
// only, after the launcher selected our non-input desktop and requested it.
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
#include <cwchar>
#include <cstring>
#include <string>
#include <cstdio>

namespace projection {
static bool privateDesktop(std::wstring& label){
    wchar_t expected[64]{},here[96]{},other[96]{};
    const DWORD n=GetEnvironmentVariableW(L"FC_RECORDING_DESKTOP",expected,64);
    if(n!=38||wcsncmp(expected,L"OpenNVPrivate_",14)||wcsspn(expected+14,L"0123456789abcdef")!=24)return false;
    DWORD used=0;
    const auto own=GetThreadDesktop(GetCurrentThreadId());
    if(!own||!GetUserObjectInformationW(own,UOI_NAME,here,sizeof(here),&used)||wcscmp(here,expected))return false;
    const auto input=OpenInputDesktop(0,FALSE,DESKTOP_READOBJECTS);
    if(!input)return false;
    bool ok=GetUserObjectInformationW(input,UOI_NAME,other,sizeof(other),&used)!=0&&_wcsicmp(other,expected);
    CloseDesktop(input);
    label=expected;
    return ok;
}
static std::uint64_t timestamp(){
    FILETIME when{};
    GetSystemTimePreciseAsFileTime(&when);
    return (((std::uint64_t)when.dwHighDateTime<<32)|when.dwLowDateTime)-116444736000000000ULL;
}
constexpr unsigned maxWidth=1920,maxHeight=1080;
constexpr unsigned slots=6, pitchBytes=maxWidth*maxHeight*4;
struct alignas(64) Info {
    DWORD signature,version,pid,capacity;
    volatile LONG sequence,presents,errors,epoch;
    volatile LONG width,height,hr,draws;
    volatile LONG gpuVersion,renderThread,presentStatus,configuration;
};
struct alignas(64) Stamp {
    volatile LONG complete;
    DWORD pitch,width,height;
    std::uint64_t time100ns;
    DWORD present,epoch,draws,format,pid,thread,reserved[4];
};
struct Picture {
    Stamp stamp;
    unsigned char bytes[pitchBytes];
};
static_assert(sizeof(Info)==64&&sizeof(Stamp)==64&&sizeof(Picture)==64+pitchBytes);
struct Tape {
    Info info;
    Picture images[slots];
};
static_assert(sizeof(void*)==4,"Use a Win32 toolchain for this recorder");
struct FrameSink {
    HANDLE memory=nullptr,request=nullptr;
    Tape* tape=nullptr;
    IDirect3DSurface9 *cpu=nullptr,*single=nullptr;
    D3DFORMAT format=D3DFMT_UNKNOWN;
    DWORD cachedWidth=0,cachedHeight=0;
    std::uint64_t sampled=0,started=0;
    bool attach(){
        std::wstring desktop;
        if(!privateDesktop(desktop))return false;
        const auto prefix=std::wstring(L"Local\\")+desktop;
        memory=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Tape),(prefix+L"_Pictures").c_str());
        if(!memory||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        request=CreateEventW(nullptr,TRUE,FALSE,(prefix+L"_Expose").c_str());
        if(!request||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        tape=static_cast<Tape*>(MapViewOfFile(memory,FILE_MAP_WRITE,0,0,sizeof(Tape)));
        if(!tape)return false;
        auto& header=tape->info;
        header.version=1;
        header.pid=GetCurrentProcessId();
        header.capacity=slots;
        header.epoch=1;
        header.gpuVersion=9;
        MemoryBarrier();
        header.signature=0x39564346;
        return true;
    }
    void release(){
        if(single){single->Release();single=nullptr;}
        if(cpu){cpu->Release();cpu=nullptr;}
        format=D3DFMT_UNKNOWN;
    }
    void reset(){
        release();
        if(tape)InterlockedIncrement(&tape->info.epoch);
    }
    ~FrameSink(){
        release();
        if(tape){tape->info.signature=0;UnmapViewOfFile(tape);}
        if(memory)CloseHandle(memory);
        if(request)CloseHandle(request);
    }
    void error(HRESULT result){
        tape->info.hr=result;
        InterlockedIncrement(&tape->info.errors);
    }
    HRESULT prepare(IDirect3DDevice9* device,const D3DSURFACE_DESC& d){
        if(d.Width==0||d.Width>maxWidth||d.Height==0||d.Height>maxHeight||
           (d.Format!=D3DFMT_A8R8G8B8&&d.Format!=D3DFMT_X8R8G8B8))return E_INVALIDARG;
        const bool multisample=d.MultiSampleType!=D3DMULTISAMPLE_NONE;
        if(cpu&&d.Format==format&&d.Width==cachedWidth&&d.Height==cachedHeight&&bool(single)==multisample)return S_OK;
        release();
        auto hr=device->CreateOffscreenPlainSurface(d.Width,d.Height,d.Format,D3DPOOL_SYSTEMMEM,&cpu,nullptr);
        if(SUCCEEDED(hr)&&multisample)hr=device->CreateRenderTarget(d.Width,d.Height,d.Format,D3DMULTISAMPLE_NONE,0,FALSE,&single,nullptr);
        if(FAILED(hr)){release();return hr;}
        format=d.Format;cachedWidth=d.Width;cachedHeight=d.Height;
        return S_OK;
    }
    void present(IDirect3DDevice9* device, DWORD drawCount){
        if(!tape)return;
        auto& header=tape->info;
        InterlockedIncrement(&header.presents);
        header.draws=drawCount;
        header.renderThread=GetCurrentThreadId();
        if(WaitForSingleObject(request,0)!=WAIT_OBJECT_0){
            if(cpu)release();
            started=sampled=0;
            return;
        }
        const auto instant=timestamp();
        if(!started)started=instant;
        // Capture is opt-in, bounded even when the requesting process dies.
        if(instant>started+930000000ull){ResetEvent(request);release();return;}
        if(instant<sampled+119000ull)return;
        sampled=instant;
        IDirect3DSurface9* back=nullptr;
        HRESULT result=device->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&back);
        if(FAILED(result)){error(result);return;}
        D3DSURFACE_DESC d{};
        result=back->GetDesc(&d);
        if(SUCCEEDED(result))result=prepare(device,d);
        if(SUCCEEDED(result)&&single)result=device->StretchRect(back,nullptr,single,nullptr,D3DTEXF_NONE);
        if(SUCCEEDED(result))result=device->GetRenderTargetData(single?single:back,cpu);
        back->Release();
        if(FAILED(result)){error(result);return;}
        D3DLOCKED_RECT area{};
        result=cpu->LockRect(&area,nullptr,D3DLOCK_READONLY);
        if(FAILED(result)){error(result);return;}
        const unsigned stride=d.Width*4;
        if(area.Pitch<static_cast<int>(stride)||!area.pBits){cpu->UnlockRect();error(E_INVALIDARG);return;}
        const LONG seq=header.sequence+1;
        auto& slot=tape->images[(seq-1)%slots];
        auto& m=slot.stamp;
        InterlockedExchange(&m.complete,0);
        m.pitch=stride;m.width=d.Width;m.height=d.Height;m.time100ns=instant;
        m.present=header.presents;m.epoch=header.epoch;m.draws=drawCount;m.format=d.Format;
        m.pid=header.pid;m.thread=header.renderThread;
        if(stride==static_cast<unsigned>(area.Pitch))memcpy(slot.bytes,area.pBits,stride*d.Height);
        else for(unsigned j=0;j<d.Height;j++)memcpy(slot.bytes+stride*j,static_cast<unsigned char*>(area.pBits)+j*area.Pitch,stride);
        result=cpu->UnlockRect();
        if(FAILED(result)){error(result);return;}
        header.width=d.Width;header.height=d.Height;
        InterlockedExchange(&m.complete,seq);
        InterlockedExchange(&header.sequence,seq);
    }
};
}
