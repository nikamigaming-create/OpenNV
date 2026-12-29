#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <iterator>
#include <string>
#include <vector>

// Native Say works for whole, side-effect-free topics. Some other responses
// share a topic with scripted choices. Read just the requested audio from
// the game's existing archive so the player's other quests never run.
namespace lines {
struct Cue {
    const char* name;
    const char* ending;
};
constexpr Cue clinic[] = {
    {"Awake", "_00104bee_1.ogg"}, {"Easy", "_00104bef_1.ogg"},
    {"Name", "_00104bf1_1.ogg"}, {"Wry", "_00104bf2_1.ogg"},
    {"Bearings", "_00104bf0_1.ogg"}, {"Welcome", "_00104bf3_1.ogg"},
    {"Surgery", "_00104bf6_1.ogg"}, {"Look", "_0010559d_1.ogg"},
    {"Delivery", "_0010721e_1.ogg"}, {"Slow", "_00104bfc_1.ogg"},
    {"Enough", "_001057ee_1.ogg"}, {"Outside", "_001057ef_1.ogg"},
    {"Holding", "_0015e13d_1.ogg"}, {"Another", "_00105575_1.ogg"},
    {"Help", "_001674ab_1.ogg"}, {"Gratitude", "_0015e139_1.ogg"},
    {"History", "_0010586b_1.ogg"}, {"Formality", "_0010586c_1.ogg"},
    {"Care", "_0015e13a_1.ogg"}
};

struct Span { unsigned offset = 0, bytes = 0; };
using Index = std::array<Span, std::size(clinic)>;
constexpr char speaker[] = "sound\\voice\\falloutnv.esm\\maleuniquedocmitchell";

inline std::string key(const char* ptr, size_t length) {
    std::string value(ptr, length);
    for (char& c : value) {
        if (c == '/') c = '\\';
        if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    }
    return value;
}

// BSA v104, explicit folder and name tables, individually addressable Ogg.
// Only locate the selected responses. Never keep archived files or derive a
// loose-file fallback. Each lookup checks the current worker's own archive.
template<class Reader>
bool lookup(Reader& reader, Index& result) {
    unsigned header[9]{};
    if (!reader.read(header, sizeof(header)) || header[0] != 0x00415342 || header[1] != 104 ||
        header[2] != sizeof(header) || header[3] != 3 || !header[4] || header[4] > 65536 ||
        !header[5] || header[5] > 1000000 || !header[7] || header[7] > 64 * 1024 * 1024)
        return false;
    struct Row { unsigned low, high, size, position; };
    static_assert(sizeof(Row) == 16);
    std::vector<Row> dirs(header[4]);
    if (!reader.read(dirs.data(), unsigned(dirs.size() * sizeof(Row)))) return false;
    unsigned count = 0, first = 0;
    std::vector<Row> files;
    for (const auto& dir : dirs) {
        unsigned char bytes = 0;
        char name[256]{};
        if (!reader.read(&bytes, 1) || !bytes || !reader.read(name, bytes) || name[bytes-1] ||
            std::memchr(name, 0, bytes-1) || dir.size > header[5] - count) return false;
        if (key(name, bytes-1) == speaker) {
            if (!files.empty() || !dir.size) return false;
            first = count;
            files.resize(dir.size);
            if (!reader.read(files.data(), dir.size * sizeof(Row))) return false;
        } else if (!reader.skip(dir.size * sizeof(Row))) return false;
        count += dir.size;
    }
    if (count != header[5] || files.empty()) return false;
    std::vector<char> listing(header[7]);
    if (!reader.read(listing.data(), header[7])) return false;
    const char* p = listing.data();
    const char* end = p + listing.size();
    Index index{};
    for (unsigned i = 0; i < count; ++i) {
        const auto* nul = static_cast<const char*>(std::memchr(p, 0, size_t(end - p)));
        if (!nul || nul == p || nul - p > 255) return false;
        if (i >= first && i - first < files.size()) {
            const auto leaf = key(p, size_t(nul - p));
            for (size_t n = 0; n < index.size(); ++n) {
                const char* suffix = clinic[n].ending;
                const size_t len = std::strlen(suffix);
                if (leaf.size() <= len || leaf.compare(leaf.size() - len, len, suffix)) continue;
                const auto& file = files[i-first];
                if (index[n].bytes || file.size < 64 || file.size > 2 * 1024 * 1024 ||
                    file.position < reader.pos || file.position > reader.size ||
                    file.size > reader.size - file.position) return false;
                index[n] = {file.position, file.size};
            }
        }
        p = nul + 1;
    }
    if (!std::all_of(p, end, [](char c) { return c == 0; })) return false;
    result = index;
    return true;
}

struct Memory {
    const unsigned char* data;
    unsigned size, pos;

    bool skip(unsigned bytes) {
        if (pos > size || bytes > size - pos) return false;
        pos += bytes;
        return true;
    }
    bool read(void* out, unsigned bytes) {
        if (!skip(bytes)) return false;
        std::memcpy(out, data + pos - bytes, bytes);
        return true;
    }
};
}
