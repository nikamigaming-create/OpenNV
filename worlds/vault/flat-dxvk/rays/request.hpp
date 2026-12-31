#pragma once
#include <vector>
#include <string>
#include "opennv_exchange.hpp"

namespace dxvk::flat_light {
using namespace opennv_light;

// The helper gets exactly seven handles. There is no named mailbox, shared
// input, game-memory access, file export or desktop interaction.
struct Peer {
  Packet* packet = nullptr;
  Handle child;
  Handle mapping, posted, taken;
  Peer() = default;
  Peer(const Peer&) = delete;
  Peer& operator=(const Peer&) = delete;
  ~Peer() {
    if (packet) {
      InterlockedExchange(&packet->finished,1);
      if (posted.valid()) SetEvent(posted.value);
      UnmapViewOfFile(packet);
    }
  }

  void allocate() {
    mapping.value = CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Packet),nullptr);
    require(mapping.valid(),"metadata mapping");
    packet = static_cast<Packet*>(MapViewOfFile(mapping.value,FILE_MAP_ALL_ACCESS,0,0,sizeof(Packet)));
    require(packet != nullptr, "metadata view");
    packet->revision = version;
    posted.value = CreateEventW(nullptr,FALSE,FALSE,nullptr);
    taken.value = CreateEventW(nullptr,FALSE,FALSE,nullptr);
    require(posted.valid() && taken.valid(),"lighting events");
  }

  void launch(HANDLE gpu, HANDLE mail, HANDLE fence) {
    Handle parent;
    require(DuplicateHandle(GetCurrentProcess(),GetCurrentProcess(),GetCurrentProcess(),&parent.value,
                            SYNCHRONIZE,TRUE,0), "parent lifetime");
    wchar_t exe[32768];
    DWORD n = GetModuleFileNameW(nullptr,exe,DWORD(std::size(exe)));
    require(n && n < std::size(exe), "game path");
    std::wstring path(exe,n);
    auto slash = path.find_last_of(L"\\/");
    require(slash != std::wstring::npos,"invalid game path");
    path.resize(slash+1);
    path += L"OpenNVRay.exe";
    const auto flags = GetFileAttributesW(path.c_str());
    require(flags != INVALID_FILE_ATTRIBUTES && !(flags & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)),
            "missing local OpenNVRay.exe");
    STARTUPINFOEXW info{};
    info.StartupInfo.cb = sizeof(info);
    info.StartupInfo.dwFlags = STARTF_USESHOWWINDOW;
    info.StartupInfo.wShowWindow = SW_HIDE;
    SIZE_T bytes = 0;
    InitializeProcThreadAttributeList(nullptr,1,0,&bytes);
    require(bytes && bytes < 65536, "handle list size");
    std::vector<uint8_t> storage(bytes);
    info.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
    require(InitializeProcThreadAttributeList(info.lpAttributeList,1,0,&bytes),"handle list");
    struct Attributes {
      LPPROC_THREAD_ATTRIBUTE_LIST list;
      ~Attributes() { DeleteProcThreadAttributeList(list); }
    } attributes{info.lpAttributeList};
    auto duplicate = [](HANDLE source, opennv_light::Handle& copy, const char* item) {
      if (!DuplicateHandle(GetCurrentProcess(),source,GetCurrentProcess(),&copy.value,0,TRUE,DUPLICATE_SAME_ACCESS)) {
        DWORD code = GetLastError();
        throw std::runtime_error(std::string(item) + " shared handle (" + std::to_string(code) + ")");
      }
    };
    opennv_light::Handle resource, signal, message, post, begin, done;
    duplicate(gpu,resource,"GPU");
    duplicate(fence,signal,"semaphore");
    duplicate(mapping.value,message,"mapping");
    duplicate(mail,post,"mail");
    duplicate(posted.value,begin,"start event");
    duplicate(taken.value,done,"answer event");
    HANDLE handles[] = {message.value,resource.value,signal.value,parent.value,post.value,begin.value,done.value};
    std::wstring line = L"\"" + path + L"\" --gpu-bridge";
    for (auto h : handles) {
      line += L" " + std::to_wstring(reinterpret_cast<uintptr_t>(h));
    }
    require(UpdateProcThreadAttribute(info.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,handles,
                                      sizeof(handles),nullptr,nullptr),"limited handle list");
    PROCESS_INFORMATION process{};
    BOOL created = CreateProcessW(path.c_str(),line.data(),nullptr,nullptr,TRUE,
      EXTENDED_STARTUPINFO_PRESENT|CREATE_NO_WINDOW,nullptr,nullptr,&info.StartupInfo,&process);
    require(created, "64-bit lighting worker launch");
    CloseHandle(process.hThread);
    child.value = process.hProcess;
    const auto began = GetTickCount64();
    while (InterlockedCompareExchange(&packet->ready,0,0) == 0) {
      require(WaitForSingleObject(child.value,2)==WAIT_TIMEOUT || packet->ready, "lighting worker stopped at startup");
      require(GetTickCount64()-began <= 5000, "lighting worker startup timeout");
    }
    check();
  }

  // Hand one turn over. The answer comes as soon as the work is queued, long
  // before the graphics card has done it.
  void post(LONG turn) {
    InterlockedExchange(&packet->posted,turn);
    SetEvent(posted.value);
    const HANDLE events[] = {taken.value,child.value};
    const auto began = GetTickCount64();
    while (InterlockedCompareExchange(&packet->taken,0,0) < turn) {
      const DWORD woke = WaitForMultipleObjects(2,events,FALSE,100);
      check();
      require(woke != WAIT_OBJECT_0+1 && GetTickCount64()-began <= (turn < 3 ? 3000u : 500u),"64-bit ray worker timed out");
    }
  }

  void check() const {
    if (InterlockedCompareExchange(&packet->ready,0,0) != 1)
      throw std::runtime_error(std::string(packet->status,strnlen(packet->status,sizeof(packet->status))));
    require(WaitForSingleObject(child.value,0) == WAIT_TIMEOUT, "lighting worker exited");
  }
};
} // namespace dxvk::flat_light
