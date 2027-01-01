#pragma once
#include <windows.h>
#include <atomic>
#include <cmath>
#include <deque>
#include <memory>
#include <thread>
#include "room_map.hpp"
#include "streaming_api.hpp"

// The models of the room behind a door are loaded while the player walks up to it, by the game's own loader in the background. At the door
// they are already there. Nothing is placed and nothing is copied ahead: that stays with the game, and so does every decision about a room.
// New Vegas 1.4.0.525. Layouts from CommonLibNV febc19fa (TESObjectREFR, TESObjectCELL, ExtraTeleport, ModelLoader).
namespace rooms {
constexpr float Near = 2200;                  // about 31 metres, five seconds on foot
constexpr size_t AtOnce = 6, Kept = 2;        // models asked for in one picture, and rooms held ready
constexpr DWORD Watch = 3000;                 // for so long after the first one the longest picture is noted
constexpr DWORD Settle = 15000;               // a room that is let go was asked for at least so long ago
constexpr DWORDLONG Spare = 700ull<<20;       // free address space below which nothing is loaded ahead

template<class T> T at(const void* object, size_t offset) {
    T value;
    std::memcpy(&value, static_cast<const char*>(object)+offset, sizeof value);
    return value;
}

struct Model {
    static void* of(void* form) { return reinterpret_cast<void*(__thiscall*)(void*, void*, void*)>(0x446A60)(loader(), form, nullptr); }
    static void* loader() { return *reinterpret_cast<void**>(0x11C3B3C); }
    static const char* path(void* model) { return (*reinterpret_cast<const char*(__thiscall***)(void*)>(model))[5](model); }
    // As the game asks for a thing's model, in the last of its queues, and with one more hold on it, which release() gives back.
    static void ask(void* form, void* model) {
        const int fade = reinterpret_cast<int(__cdecl*)(void*)>(0x45C6B0)(form);
        reinterpret_cast<void(__thiscall*)(void*, void*, int, void*, int, bool, bool, bool)>(0x443D30)(loader(), model, 5, nullptr, fade, true, true, false);
    }
    static void release(const char* path) {
        reinterpret_cast<void(__thiscall*)(void*, const char*, bool, int)>(0x445300)(loader(), path, true, 1);
    }
};

class Ahead {
    struct Room {
        uint32_t id;
        DWORD asked;
        size_t next = 0;                      // of its things
        std::vector<std::string> models;
        double longest = 0;                   // picture while they load, in ms
        bool told = false;
    };
    Map map;
    std::thread reader;
    std::atomic<bool> ready{false};
    std::deque<Room> held;
    unsigned picture = 0;
    LARGE_INTEGER rate{}, last{};

    // Loading ahead must not cost what it saves, so each room says what the pictures took meanwhile.
    void watch() {
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        const double took = 1000.*double(now.QuadPart-last.QuadPart)/double(rate.QuadPart);
        last = now;
        if (held.empty() || held.back().told) return;
        auto& room = held.back();
        if (GetTickCount()-room.asked < Watch) { room.longest = std::max(room.longest, took); return; }
        room.told = true;
        note("room %08X ahead: %u models, longest picture %.1f ms\n", room.id, uint32_t(room.models.size()), room.longest);
    }

    static void* form(uint32_t id) { return reinterpret_cast<void*(__cdecl*)(uint32_t)>(0x4839C0)(id); }

    // The room behind the nearest door of this cell that leads inside.
    static void look(void* cell, const float* eye, float& nearest, uint32_t& room) {
        struct Node { void* thing; Node* next; };
        for (const auto* node = reinterpret_cast<const Node*>(static_cast<char*>(cell)+0xAC); node; node = node->next) {
            auto* thing = node->thing;
            if (!thing || at<uint32_t>(thing, 8) & (Deleted | Disabled)) continue;
            auto* base = at<void*>(thing, 0x20);
            if (!base || at<uint8_t>(base, 4) != 0x1C) continue;      // a door
            const float away = std::hypot(at<float>(thing, 0x30)-eye[0], at<float>(thing, 0x34)-eye[1], at<float>(thing, 0x38)-eye[2]);
            if (away >= nearest) continue;
            auto* leads = reinterpret_cast<void*(__thiscall*)(void*)>(0x568E50)(thing);
            auto* other = leads ? at<void*>(leads, 0) : nullptr;
            auto* behind = other ? at<void*>(other, 0x40) : nullptr;
            if (!behind || behind == cell || !(at<uint8_t>(behind, 0x24) & 1)) continue;
            nearest = away;
            room = at<uint32_t>(behind, 0xC);
        }
    }

    static uint32_t nearby() {
        auto* player = *reinterpret_cast<void**>(0x11DEA3C);
        auto* cell = player ? at<void*>(player, 0x40) : nullptr;
        if (!cell) return 0;
        const float eye[] = {at<float>(player, 0x30), at<float>(player, 0x34), at<float>(player, 0x38)};
        float nearest = Near;
        uint32_t room = 0;
        if (at<uint8_t>(cell, 0x24) & 1) {
            look(cell, eye, nearest, room);
            return room;
        }
        auto* game = streaming::game();
        auto* grid = game ? at<const int*>(game, 8) : nullptr;
        if (!grid) return 0;
        const int x = int(std::floor(eye[0]/4096)), y = int(std::floor(eye[1]/4096));
        for (int j=-1; j<=1; ++j) for (int i=-1; i<=1; ++i)
            if (auto* next = reinterpret_cast<streaming::CellAt>(0x451900)(game, x+i, y+j)) look(next, eye, nearest, room);
        return room;
    }

    static bool roomLeft() {
        MEMORYSTATUSEX memory{sizeof memory};
        return GlobalMemoryStatusEx(&memory) && memory.ullAvailVirtual > Spare;
    }

    void letGo() {
        for (const auto& path : held.front().models) Model::release(path.c_str());
        held.pop_front();
    }

    static void note(const char* format, uint32_t a, uint32_t b, double c) {
        std::FILE* file = nullptr;
        if (!fopen_s(&file, "OpenNVSmoothLand.log", "a") && file) std::fprintf(file, format, a, b, c), std::fclose(file);
    }

public:
    ~Ahead() { if (reader.joinable()) reader.detach(); }      // the process ends, and its loader lock must not wait for a thread

    // Every plugin is loaded by now. Read their rooms on a thread of our own, which touches nothing of the game.
    void start() {
        auto* handler = *reinterpret_cast<char**>(0x11C3F2C);
        if (!handler || reader.joinable()) return;
        QueryPerformanceFrequency(&rate);
        std::vector<std::string> order;
        for (uint32_t i=0; i<std::min(at<uint32_t>(handler, 0x218), 255u); ++i)
            order.emplace_back(at<const char*>(handler, 0x21C+4*i)+0x20);
        reader = std::thread([this, order] {
            SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
            const DWORD began = GetTickCount();
            uint32_t unread = 0;
            for (const auto& name : order) unread += !map.add(("Data\\"+name).c_str(), name, order);
            map.finish();
            note("rooms known: %u, plugins not read: %u, after %.1f s\n", uint32_t(map.size()), unread, (GetTickCount()-began)/1000.);
            ready = true;
        });
    }

    // Another game is loaded, and the game throws its models out itself. Holds on them stay until their rooms are let go.
    void nextPicture() {
        if (!ready || !Model::loader()) return;
        watch();
        if (++picture%15 == 0) {
            const uint32_t room = nearby();
            const bool known = std::any_of(held.begin(), held.end(), [&](const Room& r) { return r.id == room; });
            if (room && !known && map.things(room) && roomLeft()) {
                if (held.size() == Kept) {
                    if (GetTickCount()-held.front().asked < Settle) return;
                    letGo();
                }
                held.push_back({room, GetTickCount()});
            }
        }
        if (held.empty()) return;
        auto& room = held.back();
        const auto& things = *map.things(room.id);
        if (room.next == things.size()) return;
        for (size_t asked=0; asked<AtOnce && room.next<things.size(); ++room.next) {
            auto* thing = form(things[room.next]);
            auto* model = thing ? Model::of(thing) : nullptr;
            const char* path = model ? Model::path(model) : nullptr;
            const size_t length = path ? std::strlen(path) : 0;
            if (length < 5 || _stricmp(path+length-4, ".nif")) continue;      // trees have a loader of their own
            Model::ask(thing, model);
            room.models.emplace_back(path);
            ++asked;
        }
    }
};
}
