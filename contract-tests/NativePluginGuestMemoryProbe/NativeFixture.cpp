#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstdlib>
#include <cstring>
#include "../../runtime/native/plugins/opennv_plugin_domain.h"
#include "../../runtime/native/plugins/nvse_query.h"

using namespace opennv_domain;
extern "C" bool __cdecl NVSEPlugin_Query(const opennv_nvse::Host* host, opennv_nvse::Metadata* info) {
    *info = {1, "OpenNV query fixture", 73};
    return host->extender == 0x06040090 && host->runtime == 0x040020d0 && !host->editor &&
        !host->editing && !host->no_gore && host->handle() == 1;
}
static const opennv_nvse::Host* fixture_host = nullptr;
static unsigned received = 0;
static bool report_layout_fault = false;
static opennv_nvse::Console* console = nullptr;
static opennv_nvse::Data* data = nullptr;
static opennv_nvse::CommandTable* table = nullptr;
static const opennv_nvse::Command* first_command = nullptr;
static bool fixture_handler() { return true; }
static void event(opennv_nvse::Message* message) {
    if (report_layout_fault) {
        // Simulate a read at this authored companion's preferred entry point.
        // No actual access to the preferred address is attempted.
        wchar_t path[MAX_PATH]{};
        if (!GetModuleFileNameW(nullptr, path, MAX_PATH)) std::abort();
        auto file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
        IMAGE_DOS_HEADER dos{};
        IMAGE_NT_HEADERS nt{};
        DWORD bytes{};
        if (file == INVALID_HANDLE_VALUE || !ReadFile(file, &dos, sizeof(dos), &bytes, nullptr) ||
            bytes != sizeof(dos) || SetFilePointer(file, dos.e_lfanew, nullptr, FILE_BEGIN) == INVALID_SET_FILE_POINTER ||
            !ReadFile(file, &nt, sizeof(nt), &bytes, nullptr) || bytes != sizeof(nt)) std::abort();
        CloseHandle(file);
        const auto& image = nt.OptionalHeader;
        const ULONG_PTR fields[]{0, image.ImageBase + image.AddressOfEntryPoint};
        RaiseException(EXCEPTION_ACCESS_VIOLATION, 0, 2, fields);
    }
    if (fixture_host->handle() != UINT32_MAX || std::strcmp(message->sender, "NVSE") || message->length || message->data ||
        message->type != (received == 0 ? 0U : 9U)) std::abort();
    const auto* parent = table->parent(first_command);
    if (!parent || parent->version != 73 || parent != table->by_plugin("OPENNV query fixture") ||
        parent != table->by_dll("opennv_domain_fixture.dll")) std::abort();
    if (++received == 2 && (data->function(11) || data->singleton(2) || data->data(2) ||
        console->run("GetNVSEBeta", message) || console->run_ex("unknown", nullptr, true) ||
        fixture_host->interface_by_id(9) ||
        fixture_host->command(nullptr) || table->by_name("gEtDiStAnCe"))) std::abort();
}
extern "C" bool __cdecl NVSEPlugin_Load(const opennv_nvse::Host* host) {
    char path[MAX_PATH]{};
    if (!GetModuleFileNameA(nullptr, path, MAX_PATH)) std::abort();
    std::strrchr(path, '\\')[1] = '\0';
    if (std::strcmp(host->directory(), path) != 0) std::abort();
    fixture_host = host;
    console = static_cast<opennv_nvse::Console*>(host->interface_by_id(1));
    data = static_cast<opennv_nvse::Data*>(host->interface_by_id(7));
    if (!console || !data || console->version != 3 || data->version != 4 ||
        !console->run(" GetNVSEversion ", nullptr) || !console->run_ex("GetNVSERevision", nullptr, true) ||
        !console->run_ex("GetNVSEBeta", nullptr, false)) return false;
    auto* preload = static_cast<std::uint8_t*>(data->data(1));
    if (!preload || *preload || preload != data->data(1)) return false;
    struct InputView { void* methods; struct Key { bool raw, game, inserted, hold, tap, user, script; } keys[266]; };
    auto* input = static_cast<InputView*>(data->singleton(1));
    if (!input || input != data->singleton(1) || !input->methods ||
        !input->keys[42].raw || !input->keys[42].game || input->keys[42].inserted) return false;
    input->keys[42].user = true;
    report_layout_fault = input->keys[43].raw;
    input->keys[256].hold = true;
    input->keys[265].tap = true;
    input->keys[264].script = input->keys[264].hold = true;
    table = static_cast<opennv_nvse::CommandTable*>(host->interface_by_id(3));
    if (!table || table->version != 2) return false;
    host->opcode(0x2345);
    opennv_nvse::Command cmd{};
    cmd.name = "FixtureOne";
    cmd.alias = "FOne";
    cmd.execute = cmd.parse = reinterpret_cast<void*>(fixture_handler);
    if (!host->typed(&cmd, 3) || cmd.opcode) return false;
    first_command = table->by_name("fone");
    cmd.name = "FixtureTwo";
    cmd.alias = nullptr;
    if (!host->command(&cmd) || !first_command || first_command->opcode != 0x2345 || table->by_opcode(0x2345) != first_command ||
        table->parent(first_command) || table->return_type(first_command) != 3 || table->required_version(first_command) != UINT32_MAX ||
        table->by_plugin("OpenNV query fixture")) return false;
    const auto* second = table->by_name("fixturetwo");
    if (!second || second->opcode != 0x2346 || table->return_type(second) || *second->alias) return false;
    auto* bus = static_cast<opennv_nvse::Messaging*>(host->interface_by_id(2));
    return host->handle() == 1 && bus && bus->version == 4 && !host->interface_by_id(6) &&
        !bus->subscribe(1, "missing", event) && !bus->subscribe(2, "NVSE", event) &&
        !bus->dispatch(1, 0, nullptr, 0, nullptr) &&
        bus->subscribe(1, "NVSE", event) && bus->subscribe(1, "nvse", [](opennv_nvse::Message*) { std::abort(); });
}
extern "C" __declspec(dllimport) std::uint32_t __cdecl OpenNvDependencyAdd(std::uint32_t, std::uint32_t);

namespace {
__declspec(thread) std::uint32_t tls_scalar = 0x746c7301;
std::uint32_t tls_attach = 0, dll_attach = 0, order = 0, tls_order = 0, dll_order = 0;
std::uint32_t receiver = 0x1234;
HostCallbacks callbacks{};
ModuleLifetime* receipt = nullptr;
void entered() { if (receipt) ++receipt->calls; }
}

extern "C" void NTAPI OpenNvTlsCallback(PVOID, DWORD reason, PVOID) {
    if (reason == DLL_PROCESS_ATTACH) { ++tls_attach; tls_order = ++order; }
    else if (reason == DLL_PROCESS_DETACH && receipt) ++receipt->tls_detach;
}
#pragma section(".CRT$XLB", read)
extern "C" __declspec(allocate(".CRT$XLB")) PIMAGE_TLS_CALLBACK opennv_fixture_tls = OpenNvTlsCallback;
#pragma comment(linker, "/INCLUDE:__tls_used")
#pragma comment(linker, "/INCLUDE:_opennv_fixture_tls")

BOOL WINAPI DllMain(HINSTANCE, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        ++dll_attach; dll_order = ++order;
#ifdef OPENNV_FIXTURE_REJECT_ENTRY
        return FALSE;
#endif
    }
    else if (reason == DLL_PROCESS_DETACH && receipt) ++receipt->dll_detach;
    return TRUE;
}

extern "C" std::uint32_t __cdecl OpenNvScalarCdecl(std::uint32_t first, std::uint32_t second) {
    entered(); return (OpenNvDependencyAdd(first, second) + first * 5) ^ 0xcdec0000U;
}
extern "C" std::uint32_t __stdcall OpenNvScalarStdcall(std::uint32_t first, std::uint32_t second) {
    entered(); return (first * 3 + second) ^ 0x5dca0000U;
}
// A genuinely ECX-owned receiver and ret 8; no C wrapper consumes "this".
// All bytes below are authored for this fixture, never copied from a game.
extern "C" __declspec(naked) std::uint32_t OpenNvThiscall() {
    __asm {
        mov edx, receipt
        test edx, edx
        jz no_receipt
        inc dword ptr [edx + 32]
    no_receipt:
        mov eax, [ecx]
        add eax, [esp + 4]
        mov edx, [esp + 8]
        lea eax, [eax + edx * 2]
        inc dword ptr [ecx]
        ret 8
    }
}
extern "C" std::uint32_t __cdecl OpenNvCallbackCdecl(std::uint32_t first, std::uint32_t second) {
    entered(); if (!receipt || !callbacks.cdecl_callback) return 0;
    ++receipt->callbacks; return callbacks.cdecl_callback(callbacks.context, 11, first, second) + 0x100;
}
extern "C" std::uint32_t __stdcall OpenNvCallbackStdcall(std::uint32_t first, std::uint32_t second) {
    entered(); if (!receipt || !callbacks.stdcall_callback) return 0;
    ++receipt->callbacks; return callbacks.stdcall_callback(callbacks.context, 12, first, second) + 0x200;
}
extern "C" __declspec(naked) std::uint32_t OpenNvBadCleanup() {
    __asm {
        mov eax, 1
        ret 8
    }
}
extern "C" __declspec(naked) std::uint32_t OpenNvBadPreservation() {
    __asm {
        xor ebx, ebx
        mov eax, 1
        ret
    }
}
extern "C" __declspec(naked) std::uint32_t OpenNvBadCalleeCleanup() {
    __asm {
        mov eax, 1
        ret
    }
}
extern "C" std::uint32_t __cdecl OpenNvRaise(std::uint32_t, std::uint32_t) {
    RaiseException(0xe04e5601U, 0, 0, nullptr); return 0;
}
extern "C" std::uint32_t __cdecl OpenNvHang(std::uint32_t, std::uint32_t) {
    Sleep(INFINITE); return 0;
}
namespace {
struct ForeignCall { std::uint32_t first, second, result; };
DWORD WINAPI foreign_call(void* context) {
    auto* call = static_cast<ForeignCall*>(context);
    call->result = callbacks.cdecl_callback(callbacks.context, 13, call->first, call->second); return 0;
}
}
extern "C" std::uint32_t __cdecl OpenNvForeignCallback(std::uint32_t first, std::uint32_t second) {
    entered(); if (!receipt || !callbacks.cdecl_callback) return 0;
    ++receipt->callbacks; ForeignCall call{first, second, 0};
    const auto thread = CreateThread(nullptr, 0, foreign_call, &call, 0, nullptr);
    if (!thread) { RaiseException(0xe04e5602U, 0, 0, nullptr); return 0; }
    WaitForSingleObject(thread, INFINITE); CloseHandle(thread); return call.result;
}

namespace {
const ExportContract exports[] = {
    {"OpenNvScalarCdecl", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvScalarCdecl)},
    {"OpenNvScalarStdcall", Abi::stdcall_call, reinterpret_cast<void*>(OpenNvScalarStdcall)},
    {"OpenNvThiscall", Abi::thiscall_call, reinterpret_cast<void*>(OpenNvThiscall)},
    {"OpenNvCallbackCdecl", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvCallbackCdecl)},
    {"OpenNvCallbackStdcall", Abi::stdcall_call, reinterpret_cast<void*>(OpenNvCallbackStdcall)},
    // Deliberate ABI violations live only in the authored fixture.
    {"OpenNvBadCleanup", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvBadCleanup)},
    {"OpenNvBadPreservation", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvBadPreservation)},
    {"OpenNvBadStdcallCleanup", Abi::stdcall_call, reinterpret_cast<void*>(OpenNvBadCalleeCleanup)},
    {"OpenNvBadThiscallCleanup", Abi::thiscall_call, reinterpret_cast<void*>(OpenNvBadCalleeCleanup)},
    {"OpenNvRaise", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvRaise)},
    {"OpenNvHang", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvHang)},
    {"OpenNvForeignCallback", Abi::cdecl_call, reinterpret_cast<void*>(OpenNvForeignCallback)},
};
const AuthoredModuleContract contract{sizeof(AuthoredModuleContract), 1, module_magic, _countof(exports), exports, &receiver};
}
extern "C" const AuthoredModuleContract* __cdecl OpenNvDomainDescribe() { return &contract; }
extern "C" bool __cdecl OpenNvDomainBind(const HostCallbacks* host, ModuleLifetime* lifetime) {
    if (!host || !lifetime || host->size != sizeof(HostCallbacks) || host->version != 1 ||
        !host->cdecl_callback || !host->stdcall_callback || receipt) return false;
    callbacks = *host; receipt = lifetime;
    *receipt = {tls_attach, dll_attach, tls_order, dll_order, OpenNvDependencyAdd(1, 2), tls_scalar, 0, 0, 0, 0};
    return true;
}
