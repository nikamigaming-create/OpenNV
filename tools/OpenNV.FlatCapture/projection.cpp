// Private flat-game display backend, restricted to our test desktop.
// Uses public Win32/D3D9 interfaces. No process attachment, code patches,
// input handling, scene edits or game-specific memory layouts.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "frame_sink.hpp"
#include <new>
#include <atomic>
#include <share.h>
#include <mmsystem.h>
#pragma comment(lib,"winmm.lib")
#pragma comment(lib,"user32.lib")
namespace {
HMODULE library(){
    static HMODULE system=[](){
        wchar_t root[MAX_PATH]{};
        // A comparison run may put another Direct3D 9 beside the disposable game. Its own folder is searched for nothing else.
        const DWORD chosen=GetEnvironmentVariableW(L"FC_DIRECT3D",root,MAX_PATH);
        std::wstring desktop;
        if(chosen){
            if(chosen>=MAX_PATH||!projection::privateDesktop(desktop))return HMODULE(nullptr);
            return LoadLibraryExW(root,nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
        }
        const UINT n=GetSystemDirectoryW(root,MAX_PATH);
        if(!n||n>MAX_PATH-15)return HMODULE(nullptr);
        wcscat_s(root,L"\\d3d9.dll");
        return LoadLibraryExW(root,nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    }();
    return system;
}
template<class T>T systemFunction(const char* name){
    const auto lib=library();
    return lib?reinterpret_cast<T>(GetProcAddress(lib,name)):nullptr;
}
void diagnostic(const char* what,HRESULT hr){
    std::wstring desktop;
    if(!projection::privateDesktop(desktop))return;
    wchar_t path[MAX_PATH]{};
    auto n=GetEnvironmentVariableW(L"FC_FLAT_LOG",path,MAX_PATH);
    if(!n||n>=MAX_PATH||n<14||wcscmp(path+n-14,L"projection.log"))return;
    if(auto file=_wfsopen(path,L"a",_SH_DENYNO)){
        fprintf(file,"%lu %s %08X\n",GetCurrentProcessId(),what,static_cast<unsigned>(hr));
        fclose(file);
    }
}
void warn(const char* op,HRESULT hr){
    static std::atomic<unsigned> failures{};
    if(failures++<30)diagnostic(op,hr);
}
void warn(const char* op,HRESULT hr,UINT length){
    MEMORYSTATUSEX stat{sizeof(MEMORYSTATUSEX)};
    GlobalMemoryStatusEx(&stat);
    char text[144]{};
    sprintf_s(text,"%s %u bytes %llu MiB VA free",op,length,stat.ullAvailVirtual>>20);
    warn(text,hr);
}
template<class T> struct Interface : T {
    LONG refs=1;
    T* inner;
    explicit Interface(T* instance):inner(instance){}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id,void** result) override {
        if(!result)return E_POINTER;
        if(id==__uuidof(IUnknown)||id==__uuidof(T)){*result=static_cast<T*>(this);AddRef();return S_OK;}
        *result=nullptr;return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override {return InterlockedIncrement(&refs);}
    ULONG STDMETHODCALLTYPE Release() override {
        LONG count=InterlockedDecrement(&refs);
        if(!count)delete this;
        return count;
    }
protected:
    virtual ~Interface(){inner->Release();}
};
// On Windows 11 a fully occluded process can lose its own timer requests.
// Keep a 1 ms period on this device's private process for its lifetime.
struct DeviceClock {
    bool requested=false;
    DeviceClock(){
        PROCESS_POWER_THROTTLING_STATE state{};
        state.Version=PROCESS_POWER_THROTTLING_CURRENT_VERSION;
        state.ControlMask=PROCESS_POWER_THROTTLING_IGNORE_TIMER_RESOLUTION;
        state.StateMask=0;
        if(SetProcessInformation(GetCurrentProcess(),ProcessPowerThrottling,&state,sizeof(state))){
            requested=timeBeginPeriod(1)==TIMERR_NOERROR;
        }
        diagnostic("application clock",requested?S_OK:S_FALSE);
    }
    ~DeviceClock(){if(requested)timeEndPeriod(1);}
};
// Windows needs Ex for the private desktop. An explicit comparison backend
// can run ordinary D3D9 there, preserving the game's managed resources.
enum class Pools { Ex, Managed, Textures, Buffers, Both };
Pools pools(){
    if(!GetEnvironmentVariableW(L"FC_DIRECT3D",nullptr,0))return Pools::Ex;
    wchar_t value[24]{};
    auto n=GetEnvironmentVariableW(L"FC_PROJECTION_POOLS",value,24);
    if(n&&n<24){
        if(!wcscmp(value,L"ex"))return Pools::Ex;
        if(!wcscmp(value,L"textures"))return Pools::Textures;
        if(!wcscmp(value,L"buffers"))return Pools::Buffers;
        if(!wcscmp(value,L"both"))return Pools::Both;
    }
    return Pools::Managed;
}
struct Device final: Interface<IDirect3DDevice9> {
    const Pools policy=pools();
    void texturePool(D3DPOOL& pool,DWORD& usage){
        if(pool==D3DPOOL_MANAGED&&policy!=Pools::Managed&&policy!=Pools::Buffers){
            pool=D3DPOOL_DEFAULT;
            usage|=D3DUSAGE_DYNAMIC;
        }
    }
    void bufferPool(D3DPOOL& pool,DWORD& usage,UINT length){
        created+=length;
        if(pool==D3DPOOL_MANAGED&&policy!=Pools::Managed&&policy!=Pools::Textures){
            pool=D3DPOOL_DEFAULT;
            if(length<3000000)usage|=D3DUSAGE_DYNAMIC;
        }
    }
    DeviceClock clock;
    IDirect3D9* owner;
    projection::FrameSink frames;
    DWORD draws=0;
    DWORD framesSince=0,drawn=0;
    std::uint64_t interval=0,readClock=0,presentClock=0;
    std::atomic<UINT> created{0};
    void reportTiming(std::uint64_t end){
        ++framesSince;drawn+=draws;
        if(!interval)interval=end;
        if(end<interval+20000000ull)return;
        MEMORYSTATUSEX mem{sizeof(MEMORYSTATUSEX)};
        GlobalMemoryStatusEx(&mem);
        char text[196]{};
        sprintf_s(text,"%llu present %u in %u ms, %u draws, %u read ms, %u flip ms, %u MiB buffers, free %llu MiB",
                   GetTickCount64(),framesSince,static_cast<unsigned>((end-interval)/10000),drawn,
                   static_cast<unsigned>(readClock/10000),static_cast<unsigned>(presentClock/10000),
                   created.exchange(0)>>20,mem.ullAvailVirtual>>20);
        diagnostic(text,S_OK);
        framesSince=drawn=0;
        readClock=presentClock=0;interval=end;
    }
    HANDLE timer=nullptr;
    std::uint64_t lastFrame=0;
    void releaseTiming(){
        if(timer){CloseHandle(timer);timer=nullptr;}
        lastFrame=0;
    }
    void pace(){
        // A speed comparison lets the game draw as fast as it can.
        static const bool free=GetEnvironmentVariableW(L"FC_UNPACED",nullptr,0)>0;
        if(free)return;
        const auto t=projection::timestamp();
        // Ordinary frames target 60 Hz. Keep loading-screen work responsive.
        const std::uint64_t cadence=draws>18?166666ull:41666ull;
        if(lastFrame&&t>=lastFrame&&t<lastFrame+cadence){
            if(!timer)timer=CreateWaitableTimerExW(nullptr,nullptr,0x00000002,TIMER_MODIFY_STATE|SYNCHRONIZE);
            LARGE_INTEGER due{};
            due.QuadPart=-static_cast<LONGLONG>(lastFrame+cadence-t);
            if(timer&&SetWaitableTimer(timer,&due,0,nullptr,nullptr,FALSE))WaitForSingleObject(timer,30);
            else Sleep(static_cast<DWORD>((lastFrame+cadence-t)/10000));
        }
        lastFrame=projection::timestamp();
    }
    Device(IDirect3DDevice9* d,IDirect3D9* parent):Interface(d),owner(parent){owner->AddRef();}
    ~Device()override{releaseTiming();frames.release();owner->Release();}
    HRESULT STDMETHODCALLTYPE GetDirect3D(IDirect3D9** value) override {
        if(!value)return D3DERR_INVALIDCALL;
        owner->AddRef();*value=owner;return D3D_OK;
    }
    HRESULT STDMETHODCALLTYPE Reset(D3DPRESENT_PARAMETERS* pp) override {
        if(!pp||!pp->Windowed)return D3DERR_INVALIDCALL;
        releaseTiming();
        frames.reset();
        pp->PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
        const auto result=inner->Reset(pp);
        diagnostic("reset",result);
        return result;
    }
    HRESULT STDMETHODCALLTYPE Present(const RECT* source,const RECT* dest,HWND target,const RGNDATA* dirty) override {
        auto t0=projection::timestamp();
        frames.present(inner,draws);
        auto t1=projection::timestamp();
        HRESULT hr=inner->Present(source,dest,target,dirty);
        auto end=projection::timestamp();
        readClock+=t1-t0;presentClock+=end-t1;
        reportTiming(end);
        pace();
        draws=0;
        if(frames.tape)frames.tape->info.presentStatus=hr;
        return hr;
    }
    #include "IDirect3DDevice9.inc"
};
struct Output final: Interface<IDirect3D9> {
    explicit Output(IDirect3D9* api):Interface(api){}
    HRESULT STDMETHODCALLTYPE CreateDevice(UINT adapter,D3DDEVTYPE type,HWND h,DWORD flags,D3DPRESENT_PARAMETERS* pp,IDirect3DDevice9** target) override {
        std::wstring desktop;
        if(!target||!pp||!pp->Windowed||!projection::privateDesktop(desktop))return D3DERR_INVALIDCALL;
        *target=nullptr;
        IDirect3DDevice9* native=nullptr;
        pp->PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
        const auto hr=inner->CreateDevice(adapter,type,h,flags,pp,&native);
        diagnostic(pools()==Pools::Ex?"D3D9Ex windowed":"D3D9 windowed",hr);
        if(FAILED(hr)||!native)return hr;
        auto result=new(std::nothrow)Device(native,this);
        if(!result){native->Release();return E_OUTOFMEMORY;}
        if(!result->frames.attach()){
            result->Release();diagnostic("private camera",E_FAIL);return E_FAIL;
        }
        result->frames.tape->info.configuration=1;
        *target=result;
        return S_OK;
    }
    #include "IDirect3D9.inc"
};
}

extern "C" IDirect3D9* WINAPI Direct3DCreate9(UINT version){
    std::wstring desk;
    if(!projection::privateDesktop(desk))return nullptr;
    IDirect3D9* api=nullptr;
    if(pools()==Pools::Ex){
        auto create=systemFunction<decltype(&Direct3DCreate9Ex)>("Direct3DCreate9Ex");
        IDirect3D9Ex* extended=nullptr;
        if(!create)return nullptr;
        const auto result=create(version,&extended);
        diagnostic("creating display",result);
        if(FAILED(result)||!extended)return nullptr;
        api=extended;
    }else{
        auto create=systemFunction<decltype(&Direct3DCreate9)>("Direct3DCreate9");
        if(!create||!(api=create(version)))return nullptr;
        diagnostic("creating managed display",S_OK);
    }
    auto screen=new(std::nothrow)Output(api);
    if(!screen)api->Release();
    return screen;
}
extern "C" void WINAPI D3DPERF_SetOptions(DWORD options){
    auto perf=systemFunction<decltype(&D3DPERF_SetOptions)>("D3DPERF_SetOptions");
    if(perf)perf(options);
}
extern "C" DWORD WINAPI D3DPERF_GetStatus(){
    auto perf=systemFunction<decltype(&D3DPERF_GetStatus)>("D3DPERF_GetStatus");
    return perf?perf():0;
}
extern "C" int WINAPI D3DPERF_BeginEvent(D3DCOLOR color,LPCWSTR name){
    auto perf=systemFunction<decltype(&D3DPERF_BeginEvent)>("D3DPERF_BeginEvent");
    return perf?perf(color,name):-1;
}
extern "C" int WINAPI D3DPERF_EndEvent(){
    auto perf=systemFunction<decltype(&D3DPERF_EndEvent)>("D3DPERF_EndEvent");
    return perf?perf():-1;
}
extern "C" void WINAPI D3DPERF_SetMarker(D3DCOLOR color,LPCWSTR name){
    auto perf=systemFunction<decltype(&D3DPERF_SetMarker)>("D3DPERF_SetMarker");
    if(perf)perf(color,name);
}
extern "C" void WINAPI D3DPERF_SetRegion(D3DCOLOR color,LPCWSTR name){
    auto perf=systemFunction<decltype(&D3DPERF_SetRegion)>("D3DPERF_SetRegion");
    if(perf)perf(color,name);
}
extern "C" BOOL WINAPI D3DPERF_QueryRepeatFrame(){
    auto perf=systemFunction<decltype(&D3DPERF_QueryRepeatFrame)>("D3DPERF_QueryRepeatFrame");
    return perf&&perf();
}
