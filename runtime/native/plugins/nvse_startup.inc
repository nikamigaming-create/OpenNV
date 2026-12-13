// Startup has no save loaded, game references or script-cache owner.
namespace startup {
constexpr Word extender = 0x06040090;
std::uint8_t preload_count = 0;
Word data_calls = 0, missing_kind = 0, missing_id = 0, console_calls = 0;
std::vector<std::string> output;

// x86 SDK input singleton. The polymorphic header and release-mode MSVC
// queue stay in the child. Only validated key states cross IPC.
struct DeviceEvent { Word offset, value, time, sequence, context; };
struct Input {
    virtual ~Input() = default;
    std::uint8_t keys[266][7]{};
    std::queue<DeviceEvent> pending;
    void read(Reader& reader) {
        for (auto& key : keys) {
            const auto bits = reader.get<std::uint8_t>();
            if (bits > 127) throw Fatal(ERROR_INVALID_DATA, "Invalid input snapshot.");
            for (unsigned i = 0; i < 7; ++i) key[i] = (bits >> i) & 1;
        }
    }
    void write(Bytes& bytes) const {
        for (const auto& key : keys) {
            std::uint8_t bits = 0;
            for (unsigned i = 0; i < 7; ++i) {
                if (key[i] > 1) throw Fatal(ERROR_INVALID_DATA, "Invalid native key field.");
                bits |= static_cast<std::uint8_t>(key[i] << i);
            }
            bytes.put(bits);
        }
    }
};
static_assert(sizeof(DeviceEvent) == 20 && _ITERATOR_DEBUG_LEVEL == 0);
static_assert(offsetof(Input, keys) == 4 && offsetof(Input, pending) == 1868);
Input input;

void* missing(Word kind, Word id) {
    if (!owner_thread()) return nullptr;
    ++data_calls;
    if (!missing_kind) { missing_kind = kind; missing_id = id; }
    unavailable.fetch_or(256);
    return nullptr;
}
Data data{
    4,
    [](Word id) -> void* {
        if (id != 1) return missing(1, id);
        if (!owner_thread()) return nullptr;
        ++data_calls;
        return &input;
    },
    [](Word id) { return missing(2, id); },
    [](Word id) -> void* {
        if (id != 1) return missing(3, id);
        if (!owner_thread()) return nullptr;
        ++data_calls;
        return &preload_count;
    },
    []() { missing(4, 0); }
};

bool run(const char* line, void* reference, bool silent) {
    if (!owner_thread()) return false;
    ++console_calls;
    const auto reject = []() { unavailable.fetch_or(512); return false; };
    if (!line || reference || console_calls > 64) return reject();
    const auto length = strnlen_s(line, 512);
    if (length == 512) return reject();
    std::string command(line, length);
    const auto begin = command.find_first_not_of(" \t");
    if (begin == std::string::npos) return reject();
    command = command.substr(begin, command.find_last_not_of(" \t") - begin + 1);
    const auto emit = [silent](const char* label, Word value) {
        if (!silent) output.push_back(std::string(label) + std::to_string(value));
        return true;
    };
    if (!_stricmp(command.c_str(), "GetNVSEVersion")) return emit("NVSE version: ", extender >> 24);
    if (!_stricmp(command.c_str(), "GetNVSERevision")) return emit("NVSE revision: ", (extender >> 16) & 255);
    if (!_stricmp(command.c_str(), "GetNVSEBeta")) return emit("NVSE beta: ", (extender >> 4) & 4095);
    return reject();
}
Console console{3, [](const char* line, void* reference) { return run(line, reference, false); }, run};

// Private comparison against the preferred PE layout. Never map the game,
// dereference the fault target or report its address.
struct Region { Word start, size, kind; };
std::vector<Region> regions;
void read_layout(Reader& reader) {
    const auto n = reader.get<Word>();
    if (n > 96) throw Fatal(ERROR_INVALID_DATA, "Excess reference sections.");
    for (Word i = 0; i < n; ++i) {
        Region region{reader.get<Word>(), reader.get<Word>(), reader.get<Word>()};
        if (!region.size || region.size - 1 > UINT32_MAX - region.start || region.kind > 2 ||
            (i && region.start - regions.back().start < regions.back().size) ||
            (i && region.start < regions.back().start))
            throw Fatal(ERROR_INVALID_DATA, "Invalid reference section.");
        regions.push_back(region);
    }
}
const char* classify(Word target) {
    for (const auto& region : regions)
        if (target >= region.start && target - region.start < region.size)
            return region.kind == 2 ? "executable" : region.kind == 1 ? "writable" : "readonly";
    return regions.empty() ? "unchecked" : "outside";
}
}
