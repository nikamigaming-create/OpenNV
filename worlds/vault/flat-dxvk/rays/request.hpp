#pragma once
#include <cstdint>

namespace opennv_light {
// Leave room below each worker signal for a single emergency signal.
// The game waits for either. Only the worker can mark a turn complete.
constexpr uint64_t complete(uint64_t turn) { return 4*turn; }
constexpr uint64_t postedValue(uint64_t turn) { return complete(turn)-3; }
constexpr uint64_t resumeValue(uint64_t turn) { return complete(turn)-2; }
constexpr uint32_t turnProtocol = 0x10000;

// After the worker exits, drain queued turns one by one. Never jump
// over the game's own signal, including one still waiting for submission.
constexpr uint64_t rescue(uint64_t current, uint64_t armed) {
  return current%4 == 1 && current < complete(armed) ? current+1 : 0;
}

// A frame behind a heavy door can take the graphics card very long, and the
// light must not go out for that. Only a worker that hangs is stopped.
struct Deadline {
  static constexpr uint64_t patience = 3000;
  uint64_t waiting = 0, since = 0;
  bool expired(uint64_t current, uint64_t armed, uint64_t now) {
    const auto value = rescue(current,armed);
    if (waiting != value) {
      waiting = value;
      since = now;
    }
    return value && now-since >= patience;
  }
};

template<typename Wait>
bool drained(uint64_t last, Wait wait) noexcept {
  if (!last) return true;
  try { return wait(last); }
  catch (...) { return false; }
}
}

#ifndef OPENNV_TURNS_ONLY
#include <atomic>
#include <thread>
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
  Handle stop;
  std::thread watch;
  std::atomic<uint32_t> armed{0};
  std::atomic<bool> failed{false};
  Handle mapping, posted, taken;
  Peer() = default;
  Peer(const Peer&) = delete;
  Peer& operator=(const Peer&) = delete;
  ~Peer() {
    join();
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
    packet->revision = version | turnProtocol;
    stop.value = CreateEventW(nullptr,TRUE,FALSE,nullptr);
    require(stop.valid(),"lighting watchdog event");
    posted.value = CreateEventW(nullptr,FALSE,FALSE,nullptr);
    taken.value = CreateEventW(nullptr,FALSE,FALSE,nullptr);
    require(posted.valid() && taken.valid(),"lighting events");
  }

  void join() {
    if (!watch.joinable()) return;
    SetEvent(stop.value);
    watch.join();
  }

  // Check for progress occasionally, even when the game is stuck in Present.
  // Never signal alongside a live worker. A timeout alone proves nothing.
  template<typename Read, typename Release>
  void monitor(Read read, Release release) {
    watch = std::thread([this,read,release] {
      const HANDLE events[] = {stop.value,child.value};
      Deadline deadline;
      uint64_t released = 0;
      for (;;) {
        const DWORD woke = WaitForMultipleObjects(2,events,FALSE,50);
        if (woke == WAIT_OBJECT_0) return;
        const auto last = armed.load();
        uint64_t current = 0;
        if (!read(current)) {
          failed = true;
          if (WaitForSingleObject(stop.value,10) != WAIT_TIMEOUT) return;
          continue;
        }
        if (woke == WAIT_TIMEOUT) {
          if (!deadline.expired(current,last,GetTickCount64())) continue;
          failed = true;
          TerminateProcess(child.value,7);
          continue;
        }
        failed = true;
        if (woke != WAIT_OBJECT_0+1) return;
        // The process handle was signalled before this counter read.
        // A late real completion needs no signal and no change to its draw.
        const auto value = rescue(current,last);
        if (value > released && release(value)) released = value;
        if (WaitForSingleObject(stop.value,value ? 1 : 10) != WAIT_TIMEOUT) return;
      }
    });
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
    require(!failed,"lighting worker stopped or stalled");
    if (InterlockedCompareExchange(&packet->ready,0,0) != 1)
      throw std::runtime_error(std::string(packet->status,strnlen(packet->status,sizeof(packet->status))));
    require(WaitForSingleObject(child.value,0) == WAIT_TIMEOUT, "lighting worker exited");
  }
};
} // namespace dxvk::flat_light
#endif
