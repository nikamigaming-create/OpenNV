// Draw two exact colours through the same x86 display path as the game.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "frame_sink.hpp"
#pragma comment(lib,"user32.lib")
#pragma comment(lib,"d3d9.lib")
#define DIRECTSOUND_VERSION 0x0800
#include <mmsystem.h>
#include <dsound.h>
#pragma comment(lib,"dsound.lib")
// Only the test buffer itself has zero gain. No mixer or device settings.
IDirectSound8* device=nullptr;
bool prepareSound(HWND w){
    if(FAILED(DirectSoundCreate8(nullptr,&device,nullptr)))return false;
    if(FAILED(device->SetCooperativeLevel(w,DSSCL_NORMAL)))return false;
    return true;
}
bool silence(){
    WAVEFORMATEX form{WAVE_FORMAT_PCM,1,22050,44100,2,16,0};
    DSBUFFERDESC desc{};
    desc.dwSize=sizeof(desc);desc.dwFlags=DSBCAPS_CTRLVOLUME|DSBCAPS_LOCSOFTWARE;
    desc.lpwfxFormat=&form;desc.dwBufferBytes=4410;
    IDirectSoundBuffer* buffer=nullptr;
    if(FAILED(device->CreateSoundBuffer(&desc,&buffer,nullptr)))return false;
    if(FAILED(buffer->SetVolume(DSBVOLUME_MIN)))return false;
    void* data=nullptr;
    DWORD size=0;
    if(FAILED(buffer->Lock(0,4410,&data,&size,nullptr,nullptr,0))||size!=4410)return false;
    for(unsigned i=0;i<2205;i++)static_cast<short*>(data)[i]=static_cast<short>(i%17-8);
    if(FAILED(buffer->Unlock(data,size,nullptr,0)))return false;
    auto clock=projection::timestamp();
    if(FAILED(buffer->Play(0,0,0)))return false;
    printf("Pulse %llu\n",clock);
    Sleep(160);
    if(FAILED(buffer->Stop()))return false;
    buffer->Release();
    return true;
}
int main(){
    std::wstring desktop;
    if(!projection::privateDesktop(desktop))return 2;
    WNDCLASSW wc{};
    wc.hInstance=GetModuleHandleW(nullptr);
    wc.lpfnWndProc=DefWindowProcW;
    wc.lpszClassName=L"OpenNVPrivatePreview";
    if(!RegisterClassW(&wc))return 3;
    HWND w=CreateWindowW(wc.lpszClassName,L"Private display check",WS_POPUP|WS_VISIBLE,0,0,640,360,nullptr,nullptr,wc.hInstance,nullptr);
    if(!w||!projection::privateDesktop(desktop))return 4;
    if(!prepareSound(w))return 12;
    auto api=Direct3DCreate9(D3D_SDK_VERSION);
    if(!api)return 5;
    D3DPRESENT_PARAMETERS settings{};
    settings.BackBufferWidth=640;settings.BackBufferHeight=360;
    settings.BackBufferFormat=D3DFMT_X8R8G8B8;settings.BackBufferCount=1;
    settings.Windowed=TRUE;settings.hDeviceWindow=w;
    settings.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
    settings.SwapEffect=D3DSWAPEFFECT_DISCARD;
    IDirect3DDevice9* dev=nullptr;
    HRESULT hr=api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&settings,&dev);
    if(FAILED(hr))return 6;
    IDirect3DTexture9* tex=nullptr;
    if(FAILED(dev->CreateTexture(128,128,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&tex,nullptr)))return 7;
    D3DLOCKED_RECT locked{};
    if(FAILED(tex->LockRect(0,&locked,nullptr,0)))return 8;
    tex->UnlockRect(0);
    tex->Release();
    MSG msg{};
    auto start=GetTickCount64();
    unsigned count=0;
    bool sounded=false;
    while(GetTickCount64()-start<4550){
        if(!sounded&&GetTickCount64()-start>=740){if(!silence())return 13;sounded=true;}
        while(PeekMessageW(&msg,w,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessageW(&msg);}
        auto shade=((GetTickCount64()-start)/315)%2?D3DCOLOR_XRGB(223,95,55):D3DCOLOR_XRGB(37,196,88);
        if(FAILED(dev->Clear(0,nullptr,D3DCLEAR_TARGET,shade,1,0)))return 9;
        if(FAILED(dev->Present(nullptr,nullptr,nullptr,nullptr)))return 10;
        if(count++==0){printf("hwnd=%u\n",static_cast<unsigned>(reinterpret_cast<uintptr_t>(w)));fflush(stdout);}
        Sleep(10);
    }
    device->Release();dev->Release();api->Release();
    DestroyWindow(w);
    printf("Direct3D presents %u\n",count);
    return count>=82?0:11;
}
