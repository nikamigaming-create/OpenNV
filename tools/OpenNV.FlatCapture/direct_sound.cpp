// An output-only DirectSound adapter for the isolated non-input profile.
// Observe the game's submitted PCM and Play time *before* Windows background
// attenuation. Does not set focus, change a volume or open an input endpoint.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define DIRECTSOUND_VERSION 0x0800
#include <windows.h>
#include <mmsystem.h>
#include <dsound.h>
#include "frame_sink.hpp"
#include <atomic>
#include <mutex>
#include <unordered_map>
#include <memory>
#pragma comment(lib,"user32.lib")
#pragma comment(lib,"dxguid.lib")
namespace {
HMODULE systemSound(){
    static HMODULE module=[](){
        wchar_t root[MAX_PATH]{};
        const UINT n=GetSystemDirectoryW(root,MAX_PATH);
        if(!n||n>MAX_PATH-15)return HMODULE(nullptr);
        wcscat_s(root,L"\\dsound.dll");
        return LoadLibraryExW(root,nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    }();
    return module;
}
constexpr unsigned bytes=12*1024*1024;
struct Header { DWORD signature,pid; volatile LONG used,dropped,sequence; DWORD fields[11]; };
struct Event {
    std::uint64_t clock;
    DWORD type,id,rate,channels,bits,capacity,position,amount,extra,hz;
};
static_assert(sizeof(Header)==64&&sizeof(Event)==48);
struct Bin { Header h;unsigned char body[bytes];};
struct SoundBus {
    HANDLE memory=nullptr,record=nullptr;
    std::mutex lock;
    Bin* bin=nullptr;
    LONG last=0;
    std::atomic<DWORD> serial{};
    std::uint64_t began=0;
    bool open(){
        std::wstring station;
        if(!projection::privateDesktop(station))return false;
        const auto name=std::wstring(L"Local\\")+station;
        memory=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Bin),(name+L"_Sound").c_str());
        if(!memory||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        bin=static_cast<Bin*>(MapViewOfFile(memory,FILE_MAP_WRITE,0,0,sizeof(Bin)));
        if(!bin)return false;
        record=CreateEventW(nullptr,TRUE,FALSE,(name+L"_ReadSound").c_str());
        if(!record||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        bin->h.pid=GetCurrentProcessId();
        bin->h.signature=0x31435541;
        return true;
    }
    void submit(Event item,const void* samples){
        if(!record||!bin)return;
        const DWORD interval=WaitForSingleObject(record,0);
        if(interval!=WAIT_OBJECT_0)return;
        std::lock_guard<std::mutex> held(lock);
        if(WaitForSingleObject(record,0)!=WAIT_OBJECT_0)return;
        const auto clock=projection::timestamp();
        if(!began||last!=bin->h.sequence){
            began=clock;
            last=bin->h.sequence;
        }
        if(clock>began+930000000ull){ResetEvent(record);return;}
        const auto tail=static_cast<unsigned>(bin->h.used);
        if(tail>bytes-sizeof(Event)||item.amount>bytes-sizeof(Event)-tail){InterlockedIncrement(&bin->h.dropped);return;}
        memcpy(bin->body+tail,&item,sizeof(item));
        if(item.amount&&samples)memcpy(bin->body+tail+sizeof(item),samples,item.amount);
        InterlockedExchange(&bin->h.used,static_cast<LONG>(tail+sizeof(item)+item.amount));
    }
    ~SoundBus(){
        if(bin)UnmapViewOfFile(bin);
        if(record)CloseHandle(record);
        if(memory)CloseHandle(memory);
    }
};
struct Track;
struct Context {
    SoundBus bus;
    std::mutex guard;
    std::unordered_map<IDirectSoundBuffer*,Track*> buffers;
};
struct Track final:IDirectSoundBuffer8 {
    LONG refs=1;
    IDirectSoundBuffer8* driver;
    std::shared_ptr<Context> ctx;
    DWORD id,rate,bits,channels,capacity;
    std::atomic<DWORD> off{},frequency{};
    Track(IDirectSoundBuffer8* native,const std::shared_ptr<Context>& context,
          DWORD size,DWORD hz,DWORD depth,DWORD chans):driver(native),ctx(context),
          id(++ctx->bus.serial),rate(hz),bits(depth),channels(chans),capacity(size){
        frequency=rate;
        std::lock_guard<std::mutex> held(ctx->guard);
        ctx->buffers[this]=this;
    }
    void event(DWORD type,DWORD pos=0,DWORD aux=0,const void* data=nullptr,DWORD size=0,std::uint64_t when=0){
        Event rec{when?when:projection::timestamp(),type,id,rate,channels,bits,capacity,pos,size,aux,frequency.load()};
        ctx->bus.submit(rec,data);
    }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iden,void** pp)override{
        if(!pp)return E_POINTER;
        if(iden==__uuidof(IUnknown)||iden==IID_IDirectSoundBuffer||iden==IID_IDirectSoundBuffer8){
            *pp=static_cast<IDirectSoundBuffer8*>(this);AddRef();return S_OK;
        }
        return driver->QueryInterface(iden,pp);
    }
    ULONG STDMETHODCALLTYPE AddRef()override{return InterlockedIncrement(&refs);}
    ULONG STDMETHODCALLTYPE Release()override{
        const LONG count=InterlockedDecrement(&refs);
        if(!count){
            {std::lock_guard<std::mutex> held(ctx->guard);ctx->buffers.erase(this);}
            driver->Release();delete this;
        }
        return count;
    }
    HRESULT STDMETHODCALLTYPE GetCaps(LPDSBCAPS p)override{return driver->GetCaps(p);}
    HRESULT STDMETHODCALLTYPE GetCurrentPosition(LPDWORD p,LPDWORD w)override{return driver->GetCurrentPosition(p,w);}
    HRESULT STDMETHODCALLTYPE GetFormat(LPWAVEFORMATEX f,DWORD bytesAvailable,LPDWORD written)override{return driver->GetFormat(f,bytesAvailable,written);}
    HRESULT STDMETHODCALLTYPE GetVolume(LPLONG v)override{return driver->GetVolume(v);}
    HRESULT STDMETHODCALLTYPE GetPan(LPLONG v)override{return driver->GetPan(v);}
    HRESULT STDMETHODCALLTYPE GetFrequency(LPDWORD v)override{return driver->GetFrequency(v);}
    HRESULT STDMETHODCALLTYPE GetStatus(LPDWORD p)override{return driver->GetStatus(p);}
    HRESULT STDMETHODCALLTYPE Initialize(LPDIRECTSOUND s,LPCDSBUFFERDESC d)override{return driver->Initialize(s,d);}
    HRESULT STDMETHODCALLTYPE Lock(DWORD offset,DWORD n,LPVOID* a,LPDWORD na,LPVOID* b,LPDWORD nb,DWORD flags)override{
        DWORD at=offset;
        if(flags&DSBLOCK_FROMWRITECURSOR)driver->GetCurrentPosition(nullptr,&at);
        HRESULT hr=driver->Lock(offset,n,a,na,b,nb,flags);
        if(SUCCEEDED(hr))off=at;
        return hr;
    }
    HRESULT STDMETHODCALLTYPE Unlock(void* a,DWORD n,void* b,DWORD m)override{
        // Copy only submitted mono speech samples, while the caller still
        // owns both spans. Colour and audio have the same precise time base.
        if(channels==1&&bits==16&&rate==22050){
            if(a&&n&&n<=capacity)event(1,off.load(),0,a,n);
            if(b&&m&&m<=capacity)event(1,0,0,b,m);
        }
        return driver->Unlock(a,n,b,m);
    }
    HRESULT STDMETHODCALLTYPE Play(DWORD reserved,DWORD priority,DWORD flags)override{
        DWORD pos=0;
        driver->GetCurrentPosition(&pos,nullptr);
        const auto now=projection::timestamp();
        auto hr=driver->Play(reserved,priority,flags);
        if(SUCCEEDED(hr))event(2,pos,flags,nullptr,0,now);
        return hr;
    }
    HRESULT STDMETHODCALLTYPE Stop()override{
        DWORD p=0;
        driver->GetCurrentPosition(&p,nullptr);
        const auto hr=driver->Stop();
        if(SUCCEEDED(hr))event(3,p);
        return hr;
    }
    HRESULT STDMETHODCALLTYPE SetCurrentPosition(DWORD pos)override{
        auto hr=driver->SetCurrentPosition(pos);
        if(SUCCEEDED(hr))event(4,pos);
        return hr;
    }
    HRESULT STDMETHODCALLTYPE SetFormat(LPCWAVEFORMATEX f)override{return driver->SetFormat(f);}
    HRESULT STDMETHODCALLTYPE SetVolume(LONG v)override{return driver->SetVolume(v);}
    HRESULT STDMETHODCALLTYPE SetPan(LONG v)override{return driver->SetPan(v);}
    HRESULT STDMETHODCALLTYPE SetFrequency(DWORD hz)override{
        auto hr=driver->SetFrequency(hz);if(SUCCEEDED(hr)){frequency=hz?hz:rate;event(5);}return hr;
    }
    HRESULT STDMETHODCALLTYPE Restore()override{return driver->Restore();}
    HRESULT STDMETHODCALLTYPE SetFX(DWORD n,LPDSEFFECTDESC a,LPDWORD b)override{return driver->SetFX(n,a,b);}
    HRESULT STDMETHODCALLTYPE AcquireResources(DWORD flags,DWORD n,LPDWORD a)override{return driver->AcquireResources(flags,n,a);}
    HRESULT STDMETHODCALLTYPE GetObjectInPath(REFGUID object,DWORD ix,REFGUID api,LPVOID* dst)override{return driver->GetObjectInPath(object,ix,api,dst);}
};
struct Output final:IDirectSound8 {
    LONG refs=1;
    IDirectSound8* driver;
    std::shared_ptr<Context> ctx;
    explicit Output(IDirectSound8* native):driver(native),ctx(std::make_shared<Context>()){}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid,void** p)override{
        if(!p)return E_POINTER;
        if(iid==__uuidof(IUnknown)||iid==IID_IDirectSound||iid==IID_IDirectSound8){
            *p=static_cast<IDirectSound8*>(this);AddRef();return S_OK;
        }
        return driver->QueryInterface(iid,p);
    }
    ULONG STDMETHODCALLTYPE AddRef()override{return InterlockedIncrement(&refs);}
    ULONG STDMETHODCALLTYPE Release()override{
        const LONG n=InterlockedDecrement(&refs);
        if(!n){driver->Release();delete this;}
        return n;
    }
    HRESULT wrap(HRESULT hr,IDirectSoundBuffer** dst,DWORD source=0){
        if(FAILED(hr)||!dst||!*dst)return hr;
        auto* old=*dst;
        DSBCAPS caps{sizeof(DSBCAPS)};
        WAVEFORMATEX form{};
        IDirectSoundBuffer8* b=nullptr;
        if(FAILED(old->GetCaps(&caps))||(caps.dwFlags&DSBCAPS_PRIMARYBUFFER)||
           FAILED(old->GetFormat(&form,sizeof(form),nullptr))||form.wFormatTag!=WAVE_FORMAT_PCM||
           FAILED(old->QueryInterface(IID_IDirectSoundBuffer8,reinterpret_cast<void**>(&b))))return hr;
        auto* result=new(std::nothrow)Track(b,ctx,caps.dwBufferBytes,form.nSamplesPerSec,form.wBitsPerSample,form.nChannels);
        if(!result){b->Release();return hr;}
        result->event(source?7:6,source,caps.dwFlags);
        *dst=result;
        old->Release();
        return hr;
    }
    HRESULT STDMETHODCALLTYPE CreateSoundBuffer(LPCDSBUFFERDESC desc,LPDIRECTSOUNDBUFFER* p,LPUNKNOWN outer) override {
        return wrap(driver->CreateSoundBuffer(desc,p,outer),p);
    }
    HRESULT STDMETHODCALLTYPE DuplicateSoundBuffer(LPDIRECTSOUNDBUFFER src,LPDIRECTSOUNDBUFFER* dst) override {
        DWORD source=0;
        {
            std::lock_guard<std::mutex> held(ctx->guard);
            auto it=ctx->buffers.find(src);
            if(it!=ctx->buffers.end()){source=it->second->id;src=it->second->driver;}
        }
        return wrap(driver->DuplicateSoundBuffer(src,dst),dst,source);
    }
    HRESULT STDMETHODCALLTYPE GetCaps(LPDSCAPS p)override{return driver->GetCaps(p);}
    HRESULT STDMETHODCALLTYPE SetCooperativeLevel(HWND w,DWORD level)override{return driver->SetCooperativeLevel(w,level);}
    HRESULT STDMETHODCALLTYPE Compact()override{return driver->Compact();}
    HRESULT STDMETHODCALLTYPE GetSpeakerConfig(LPDWORD p)override{return driver->GetSpeakerConfig(p);}
    HRESULT STDMETHODCALLTYPE SetSpeakerConfig(DWORD p)override{return driver->SetSpeakerConfig(p);}
    HRESULT STDMETHODCALLTYPE Initialize(LPCGUID g)override{return driver->Initialize(g);}
    HRESULT STDMETHODCALLTYPE VerifyCertification(LPDWORD ok)override{return driver->VerifyCertification(ok);}
};
}

extern "C" HRESULT WINAPI DirectSoundCreate8(LPCGUID device,LPDIRECTSOUND8* dst,LPUNKNOWN outer){
    if(!dst||outer)return E_INVALIDARG;
    *dst=nullptr;
    std::wstring label;
    if(!projection::privateDesktop(label))return E_ACCESSDENIED;
    auto mod=systemSound();
    if(!mod)return E_FAIL;
    auto create=reinterpret_cast<decltype(&DirectSoundCreate8)>(GetProcAddress(mod,"DirectSoundCreate8"));
    if(!create)return E_FAIL;
    IDirectSound8* driver=nullptr;
    auto hr=create(device,&driver,nullptr);
    if(FAILED(hr)||!driver)return hr;
    auto* audio=new(std::nothrow)Output(driver);
    if(!audio){driver->Release();return E_OUTOFMEMORY;}
    if(!audio->ctx->bus.open()){audio->Release();return E_FAIL;}
    *dst=audio;
    return hr;
}
