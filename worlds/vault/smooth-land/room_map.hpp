#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <string>
#include <unordered_map>
#include <vector>

// Which things stand in which room, for every room of every loaded plugin. It is read from the plugin files themselves, so it knows a room
// that the player has never seen, and a mod that changes a room is in it. What the player moves or drops is not. The game loads that as ever.
// Record layout: https://tes5edit.github.io/fopdoc/FalloutNV/Records.html
namespace rooms {
constexpr uint32_t tag(const char (&t)[5]) { return uint32_t(uint8_t(t[0])) | uint8_t(t[1])<<8 | uint8_t(t[2])<<16 | uint32_t(uint8_t(t[3]))<<24; }
constexpr uint32_t Group = tag("GRUP"), Cell = tag("CELL"), Thing = tag("REFR"), Base = tag("NAME"), Master = tag("MAST");
constexpr uint32_t Deleted = 0x20, Disabled = 0x800, Packed = 0x40000;

struct Record { uint32_t type, size, flags, id, more[2]; };
static_assert(sizeof(Record) == 24);

inline bool sameName(const std::string& a, const std::string& b) { return !_stricmp(a.c_str(), b.c_str()); }

class Map {
    std::unordered_map<uint32_t, std::vector<uint32_t>> held;
    std::vector<uint8_t> body;

    // The first field of this kind in a record that is not packed.
    const uint8_t* field(uint32_t type, size_t& place, uint16_t& size) const {
        while (place+6 <= body.size()) {
            uint32_t found;
            std::memcpy(&found, &body[place], 4);
            std::memcpy(&size, &body[place+4], 2);
            const uint8_t* data = body.data()+place+6;
            place += 6+size;
            if (place > body.size()) return nullptr;
            if (found == type) return data;
        }
        return nullptr;
    }

    bool load(std::FILE* file, uint32_t size) {
        body.resize(size);
        return size <= 1u<<20 && std::fread(body.data(), 1, size, file) == size;
    }

public:
    // One plugin. `order` has the names of all loaded plugins, this one included, in load order.
    bool add(const char* path, const std::string& name, const std::vector<std::string>& order) {
        std::FILE* file = nullptr;
        if (fopen_s(&file, path, "rb") || !file) return false;
        std::setvbuf(file, nullptr, _IOFBF, 1<<18);
        const bool read = walk(file, name, order);
        std::fclose(file);
        return read;
    }

    const std::vector<uint32_t>* things(uint32_t room) const {
        const auto found = held.find(room);
        return found == held.end() ? nullptr : &found->second;
    }
    size_t size() const { return held.size(); }

    // Each thing once.
    void finish() {
        for (auto& [room, things] : held) {
            std::sort(things.begin(), things.end());
            things.erase(std::unique(things.begin(), things.end()), things.end());
            things.shrink_to_fit();
        }
    }

private:
    bool walk(std::FILE* file, const std::string& name, const std::vector<std::string>& order) {
        Record head;
        if (std::fread(&head, sizeof head, 1, file) != 1 || head.type != tag("TES4") || !load(file, head.size)) return false;
        std::vector<uint32_t> first;            // the first byte of this file's numbers, and what it is in the game
        auto known = [&](const std::string& plugin) {
            const auto at = std::find_if(order.begin(), order.end(), [&](const auto& n) { return sameName(n, plugin); });
            first.push_back(at == order.end() ? UINT32_MAX : uint32_t(at-order.begin())<<24);
        };
        size_t place = 0;
        uint16_t size = 0;
        while (const uint8_t* text = field(Master, place, size)) known(std::string(reinterpret_cast<const char*>(text), strnlen(reinterpret_cast<const char*>(text), size)));
        known(name);
        auto number = [&](uint32_t local) {
            const uint32_t top = first[std::min<size_t>(local>>24, first.size()-1)];
            return top == UINT32_MAX ? 0 : top | (local & 0xffffff);
        };
        uint32_t room = 0;
        // Groups nest. Their headers are stepped into, only whole other kinds of records are passed over.
        while (std::fread(&head, sizeof head, 1, file) == 1) {
            if (head.type == Group) {
                if (head.size < sizeof head) return false;
                if (head.id == 0 && head.flags != Cell && _fseeki64(file, int64_t(head.size)-int64_t(sizeof head), SEEK_CUR)) return false;
                continue;
            }
            if (head.type == Cell) room = number(head.id);
            if (head.type == Thing && room && !(head.flags & (Deleted | Disabled | Packed))) {
                if (!load(file, head.size)) return false;
                place = 0;
                const uint8_t* base = field(Base, place, size);
                uint32_t local;
                if (base && size == 4) {
                    std::memcpy(&local, base, 4);
                    if (const uint32_t thing = number(local)) held[room].push_back(thing);
                }
            } else if (_fseeki64(file, head.size, SEEK_CUR)) return false;
        }
        return std::feof(file) != 0;
    }
};
}
