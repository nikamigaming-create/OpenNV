// Included inside nvse. Command pointers belong only to this child and module.
namespace commands {
struct Row { Command descriptor; Word kind; };
struct IgnoreCase {
    bool operator()(const std::string& a, const std::string& b) const {
        return _stricmp(a.c_str(), b.c_str()) < 0;
    }
};
std::map<std::string, Word, IgnoreCase> names;
std::map<Word, Row> rows;
Word cursor = 0, registered = 0, requests = 0, unbound = 0;
bool registering = false;
Metadata plugin{};
HMODULE image = nullptr;

void read_core(Reader& reader) {
    const auto size = reader.get<Word>();
    if (!size || size > 0x400) throw Fatal(ERROR_INVALID_DATA, "Invalid script catalog size.");
    for (Word i = 0; i < size; ++i) {
        const auto opcode = reader.get<std::uint16_t>();
        const auto name = reader.text();
        const auto alias = reader.text();
        if (opcode != 0x1000 + i || name.empty()) throw Fatal(ERROR_INVALID_DATA, "Invalid script catalog entry.");
        names.emplace(name, opcode);
        if (!alias.empty()) names.emplace(alias, opcode);
    }
}
void set_base(Word base) {
    if (!owner_thread()) return;
    if (!registering || base < 0x2000 || base >= 0x8000) {
        cursor = 0;
        unavailable.fetch_or(2);
        return;
    }
    cursor = base;
}
bool add(void* descriptor, Word kind) {
    if (!owner_thread()) return false;
    const auto reject = [kind]() { unavailable.fetch_or(kind ? 4 : 1); return false; };
    if (!registering || !descriptor || !cursor || cursor >= 0x8000 || rows.count(cursor)) return reject();
    Command cmd = *static_cast<const Command*>(descriptor);
    // Null parse requires the game's default parser, which has no native binding yet.
    if (!cmd.name || !*cmd.name || !cmd.execute || !cmd.parse || (cmd.parameter_count && !cmd.parameters) ||
        names.count(cmd.name) || (cmd.alias && *cmd.alias && names.count(cmd.alias))) return reject();
    if (!cmd.alias) cmd.alias = "";
    if (!cmd.help) cmd.help = "";
    cmd.opcode = cursor;
    rows.emplace(cursor, Row{cmd, kind < 6 ? kind : 0});
    names.emplace(cmd.name, cursor);
    if (*cmd.alias) names.emplace(cmd.alias, cursor);
    ++cursor;
    ++registered;
    return true;
}
bool request() {
    if (!owner_thread()) return false;
    ++requests;
    return true;
}
const Command* lookup(Word opcode) {
    const auto it = rows.find(opcode);
    if (it != rows.end()) return &it->second.descriptor;
    // SCDA identifies the command but cannot supply callable native handlers.
    if (!unbound) unbound = opcode;
    unavailable.fetch_or(8);
    return nullptr;
}
const Command* enumerate() {
    if (request()) unavailable.fetch_or(8); // No contiguous native table yet.
    return nullptr;
}
const Row* owned(const Command* cmd) {
    if (!request()) return nullptr;
    for (const auto& entry : rows)
        if (&entry.second.descriptor == cmd) return &entry.second;
    unavailable.fetch_or(8);
    return nullptr;
}
CommandTable table{
    2, enumerate, enumerate,
    [](Word opcode) { return request() ? lookup(opcode) : nullptr; },
    [](const char* name) -> const Command* {
        if (!request()) return nullptr;
        const auto it = names.find(name ? name : "");
        return lookup(it == names.end() ? 0 : it->second);
    },
    [](const Command* cmd) { const auto* row = owned(cmd); return row ? row->kind : 0U; },
    [](const Command* cmd) { return owned(cmd) ? UINT32_MAX : 0U; },
    [](const Command* cmd) -> const Metadata* { return owned(cmd) && image ? &plugin : nullptr; },
    [](const char* name) -> const Metadata* {
        return request() && image && name && !_stricmp(name, plugin.name) ? &plugin : nullptr;
    },
    [](const char* name) -> const Metadata* {
        return request() && image && name && GetModuleHandleA(name) == image ? &plugin : nullptr;
    }
};
void publish_plugin(const Metadata& metadata, HMODULE module) {
    plugin = metadata;
    image = module;
}
void retire() {
    image = nullptr;
    plugin = {};
    rows.clear();
    names.clear();
}
}
