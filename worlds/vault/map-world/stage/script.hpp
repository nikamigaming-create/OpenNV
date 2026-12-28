// What the plugin needs of New Vegas's script engine: a log, and small functions written in the game's own language.
#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <share.h>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <string>
#include "nvse_api.hpp"

namespace script {
inline Scripts* scripts = nullptr;
inline FILE* logfile = nullptr;

inline void log(const char* format, ...) {
    if (!logfile) return;
    va_list args;
    va_start(args, format);
    vfprintf(logfile, format, args);
    va_end(args);
    fputc('\n', logfile), fflush(logfile);
}
inline Script* compile(const char* label, const char* text) {
    Script* const made = scripts->compile(text);
    if (!made) log("compile %s: FAILED", label);
    return made;
}
// A script takes every number as four bytes; a float given as it is would arrive as eight.
inline int bits(float value) {
    int out;
    std::memcpy(&out, &value, sizeof out);
    return out;
}
inline void release(Element& e) {
    if (e.type == 3 && e.value.string) reinterpret_cast<void(__cdecl*)(void*)>(0x401030)(e.value.string);
    e = {};
}
template <typename... Args> double number(Script* script, Args... args) {
    Element e;
    const double value = script && scripts->call(script, nullptr, nullptr, &e, sizeof...(args), args...) && e.type == 1 ? e.value.number : 0;
    release(e);
    return value;
}
template <typename... Args> std::string text(Script* script, Args... args) {
    Element e;
    std::string value;
    if (script && scripts->call(script, nullptr, nullptr, &e, sizeof...(args), args...) && e.type == 3 && e.value.string) value = e.value.string;
    release(e);
    return value;
}
template <typename... Args> Form* form(Script* script, Args... args) {
    Element e;
    return script && scripts->call(script, nullptr, nullptr, &e, sizeof...(args), args...) && e.type == 2 ? e.value.form : nullptr;
}
}
