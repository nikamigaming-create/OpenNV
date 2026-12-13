#pragma once
#include <cstdint>

// Public xNVSE 6.4.9 PluginAPI.h query ABI. All pointers stay in the x86 child.
namespace opennv_nvse {
using Word = std::uint32_t;
struct Host {
    Word extender, runtime, editor, editing;
    bool (__cdecl* command)(void*);
    void (__cdecl* opcode)(Word);
    void* (__cdecl* interface_by_id)(Word);
    Word (__cdecl* handle)();
    bool (__cdecl* typed)(void*, Word);
    const char* (__cdecl* directory)();
    Word no_gore;
    void (__cdecl* expressions)(void*);
    bool (__cdecl* versioned)(void*, Word, Word);
};
struct Metadata {
    Word format;
    const char* name;
    Word version;
};
struct Console {
    Word version;
    bool (__cdecl* run)(const char*, void*);
    bool (__cdecl* run_ex)(const char*, void*, bool);
};
struct Data {
    Word version;
    void* (__cdecl* singleton)(Word);
    void* (__cdecl* function)(Word);
    void* (__cdecl* data)(Word);
    void (__cdecl* clear_script_cache)();
};
static_assert(sizeof(Console) == 12 && sizeof(Data) == 20);
struct Command {
    const char* name;
    const char* alias;
    Word opcode;
    const char* help;
    std::uint16_t reference, parameter_count;
    void* parameters;
    void* execute;
    void* parse;
    void* evaluate;
    Word flags;
};
struct CommandTable {
    Word version;
    const Command* (__cdecl* start)();
    const Command* (__cdecl* end)();
    const Command* (__cdecl* by_opcode)(Word);
    const Command* (__cdecl* by_name)(const char*);
    Word (__cdecl* return_type)(const Command*);
    Word (__cdecl* required_version)(const Command*);
    const Metadata* (__cdecl* parent)(const Command*);
    const Metadata* (__cdecl* by_plugin)(const char*);
    const Metadata* (__cdecl* by_dll)(const char*);
};
static_assert(sizeof(Command) == 40 && sizeof(CommandTable) == 40);
struct Message {
    const char* sender;
    Word type, length;
    void* data;
};
using Listener = void (__cdecl*)(Message*);
struct Messaging {
    Word version;
    bool (__cdecl* subscribe)(Word, const char*, Listener);
    bool (__cdecl* dispatch)(Word, Word, void*, Word, const char*);
};
static_assert(sizeof(Message) == 16 && sizeof(Messaging) == 12);
static_assert(sizeof(Host) == 52 && sizeof(Metadata) == 12);
}
