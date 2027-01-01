#include "room_map.hpp"
#include <cstdlib>

// Two small plugins of our own making: a room in the first, and the second one adds to it and brings its own.
using Bytes = std::vector<uint8_t>;
void put(Bytes& out, const void* data, size_t size) { const auto* b = static_cast<const uint8_t*>(data); out.insert(out.end(), b, b+size); }
Bytes field(const char (&type)[5], const void* data, uint16_t size) { Bytes out; put(out, type, 4); put(out, &size, 2); put(out, data, size); return out; }
Bytes operator+(Bytes a, const Bytes& b) { put(a, b.data(), b.size()); return a; }
Bytes record(const char (&type)[5], uint32_t id, const Bytes& body, uint32_t flags = 0) {
    const uint32_t head[] = {uint32_t(body.size()), flags, id, 0, 0};
    Bytes out; put(out, type, 4); put(out, head, sizeof head); return out+body;
}
Bytes group(const char (&label)[5], uint32_t kind, const Bytes& body) {
    const uint32_t size = uint32_t(body.size()+24), rest[] = {kind, 0, 0};
    Bytes out; put(out, "GRUP", 4); put(out, &size, 4); put(out, label, 4); put(out, rest, sizeof rest); return out+body;
}
Bytes thing(uint32_t id, uint32_t base, uint32_t flags = 0) { return record("REFR", id, field("EDID", "x", 2)+field("NAME", &base, 4)+field("DATA", "....", 4), flags); }
Bytes master(const char* name) { return field("MAST", name, uint16_t(strlen(name)+1))+field("DATA", "12345678", 8); }

void check(bool right, const char* what) { if (!right) std::printf("room map failed: %s\n", what), std::exit(1); }
void save(const char* path, const Bytes& bytes) {
    std::FILE* file = nullptr;
    check(!fopen_s(&file, path, "wb") && std::fwrite(bytes.data(), 1, bytes.size(), file) == bytes.size(), "write");
    std::fclose(file);
}

int main() {
    constexpr char One[] = "obj\\rooms-one.esm", Two[] = "obj\\rooms-two.esp";
    const Bytes room = record("CELL", 0x100, field("DATA", "\1", 1))+group("\0\1\0\0", 6, group("\0\1\0\0", 9,
        thing(0x200, 0x10)+thing(0x201, 0x11)+thing(0x202, 0x10)+thing(0x203, 0x12, rooms::Deleted)+thing(0x204, 0x13, rooms::Disabled)+record("ACHR", 0x205, field("NAME", "abcd", 4))));
    const Bytes first = record("TES4", 0, field("HEDR", "............", 12))+group("WEAP", 0, record("WEAP", 0x10, {}))
        +group("CELL", 0, group("\0\0\0\0", 2, group("\0\0\0\0", 3, room)))+group("WRLD", 0, record("CELL", 0x300, {})+thing(0x301, 0x14));
    save(One, first);
    // Loaded as third, with its master as second: its own numbers begin with 1 in the file and with 2 in the game.
    save(Two, record("TES4", 0, master("ONE.esm"))+group("CELL", 0, record("CELL", 0x100, {})+group("\0\1\0\0", 6, thing(0x01000200, 0x01000010))
        +record("CELL", 0x01000400, {})+group("\0\4\0\1", 6, thing(0x01000401, 0x11))));
    const std::vector<std::string> order = {"zero.esm", "one.esm", "two.esp"};
    rooms::Map map;
    check(map.add(One, "one.esm", order) && map.add(Two, "two.esp", order), "read");
    map.finish();
    check(map.size() == 2, "two rooms, and no land");
    const auto* both = map.things(0x01000100), * own = map.things(0x02000400);
    check(both && *both == std::vector<uint32_t>({0x01000010, 0x01000011, 0x02000010}), "each thing once, from both plugins, without the taken away");
    check(own && *own == std::vector<uint32_t>({0x01000011}), "a room of the second plugin");
    check(!map.things(0x100), "another plugin's number");
    Bytes cut(first.begin(), first.begin()+first.size()/2);
    save(One, cut);
    rooms::Map broken;
    check(!broken.add(One, "one.esm", order), "a plugin that ends too early");
    check(!broken.add("obj\\rooms-none.esm", "one.esm", order), "a plugin that is not there");
    std::remove(One);
    std::remove(Two);
    std::puts("room map passed");
}
