// What the game's main thread was doing in the frames that ran long, or in every frame when a whole place is slow.
//
// While it runs, a thread of our own stops the game's thread about a thousand times a second for a moment, notes where it stands and who
// called it, and lets it go. If it waits for something, the busiest other threads are noted too: one of them holds what it waits for.
// Only the notes from long frames are written. This costs some speed, so its flights are not the measured ones.
#pragma once

struct Hitches {
    static constexpr int DEPTH = 40;
    static constexpr DWORD CODE = 0x401000, CODE_END = 0xFDF000;
    static constexpr DWORD LOADERS = 0xC3E115;                        // IOManager::LoadQueuedPriority, each time around
    static constexpr double LONG_FRAME = .025;
    static constexpr int OTHERS = 12, CHOOSE_AFTER = 2000;             // the busiest threads of the first two seconds
    struct Note { double when; DWORD who; int depth; DWORD at[DEPTH]; };             // who: 0 is the game's main thread
    struct Other { HANDLE thread; DWORD id; ULONGLONG used; };
    struct Frame { double from, to; };
    std::vector<Note> notes;
    std::vector<Frame> slow;
    std::atomic<bool> running = false;
    HANDLE thread = nullptr, watched = nullptr;
    size_t count = 0;
    double threshold = LONG_FRAME;
    std::vector<Other> others;
    int chooseAfter = CHOOSE_AFTER;                       // none: the busiest since the game began, for a wait shorter than those two seconds
    DWORD waitsFrom = 0, waitsTo = 0;                     // ntdll, where every wait ends

    static bool calledFrom(DWORD address) {
        if (address < CODE + 8 || address >= CODE_END) return false;
        const BYTE* code = reinterpret_cast<const BYTE*>(address);
        return code[-5] == 0xE8 || code[-2] == 0xFF || code[-3] == 0xFF || code[-6] == 0xFF || code[-7] == 0xFF;
    }

    // The callers, by the chain of saved frame pointers inside a copy of the stack that begins at base.
    static int follow(const DWORD* stack, DWORD base, DWORD size, DWORD frame, DWORD* found, int room) {
        int depth = 0;
        while (depth < room && frame >= base && frame + 8 <= base + size && !(frame & 3)) {
            const DWORD next = stack[(frame - base) / 4], from = stack[(frame - base) / 4 + 1];
            if (from < 0x10000 || (from >= CODE && from < CODE_END && !calledFrom(from))) break;
            found[depth++] = from;
            if (next <= frame) break;
            frame = next;
        }
        return depth;
    }

    static ULONGLONG used(HANDLE it) {
        FILETIME made, ended, kernel, user;
        if (!GetThreadTimes(it, &made, &ended, &kernel, &user)) return 0;
        return (ULONGLONG(kernel.dwHighDateTime + user.dwHighDateTime) << 32) + kernel.dwLowDateTime + user.dwLowDateTime;
    }

    void findOthers() {
        MODULEINFO module{};
        GetModuleInformation(GetCurrentProcess(), GetModuleHandleA("ntdll.dll"), &module, sizeof module);
        waitsFrom = DWORD(module.lpBaseOfDll), waitsTo = waitsFrom + module.SizeOfImage;
        HANDLE all = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
        THREADENTRY32 entry{sizeof entry};
        const DWORD player = GetThreadId(watched), own = GetCurrentThreadId();
        for (BOOL more = Thread32First(all, &entry); more; more = Thread32Next(all, &entry)) {
            if (entry.th32OwnerProcessID != GetCurrentProcessId() || entry.th32ThreadID == player || entry.th32ThreadID == own) continue;
            HANDLE it = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, entry.th32ThreadID);
            if (it) others.push_back({it, entry.th32ThreadID, used(it)});
        }
        CloseHandle(all);
    }

    void keepBusiest() {
        if (chooseAfter) for (auto& it : others) it.used = used(it.thread) - it.used;
        std::sort(others.begin(), others.end(), [](const Other& a, const Other& b) { return a.used > b.used; });
        for (size_t k = OTHERS; k < others.size(); ++k) CloseHandle(others[k].thread);
        if (others.size() > OTHERS) others.resize(OTHERS);
    }

    // Asleep, or in the game's wait for its loaders, which goes through their tables again and again instead of sleeping.
    bool waits(const Note& note) const {
        return (note.at[0] >= waitsFrom && note.at[0] < waitsTo) || std::find(note.at, note.at + note.depth, LOADERS) != note.at + note.depth;
    }

    void look() {
        const size_t before = count;
        look(watched, 0, seconds());
        if (count == before || others.size() > OTHERS || !waits(notes[before])) return;
        for (auto& it : others) look(it.thread, it.id, notes[before].when);
    }

    void look(HANDLE it, DWORD who, double when) {
        static DWORD stack[4096];
        CONTEXT at = {};
        at.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        SIZE_T size = 0;
        if (SuspendThread(it) == DWORD(-1)) return;
        GetThreadContext(it, &at);
        for (SIZE_T want = sizeof stack; want >= 1024 && !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(at.Esp), stack, want, &size); want /= 2) size = 0;
        ResumeThread(it);
        if (count >= notes.size()) return;
        Note& note = notes[count];
        note.when = when, note.who = who, note.at[0] = at.Eip;
        int depth = follow(stack, at.Esp, DWORD(size), at.Ebp, note.at + 1, DEPTH - 1);
        // Drivers and some system code keep no frame pointer. Begin at the first frame on the stack that has a real chain above it.
        for (DWORD k = 0; depth < 4 && k + 1 < size / 4; ++k)
            if (calledFrom(stack[k + 1])) depth = follow(stack, at.Esp, DWORD(size), at.Esp + k * 4, note.at + 1, DEPTH - 1);
        note.depth = depth + 1;
        ++count;
    }

    std::string start(HANDLE player, int choose = CHOOSE_AFTER, double longer = LONG_FRAME) {
        if (running) return "hitches already active";
        chooseAfter = choose, threshold = longer;
        notes.resize(90000), slow.clear(), count = 0, watched = player, running = true;
        thread = CreateThread(nullptr, 0, [](void* self) -> DWORD {
            timeBeginPeriod(1);
            SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
            auto& me = *static_cast<Hitches*>(self);
            me.findOthers();
            for (int turn = 0; me.running; ++turn, Sleep(1)) {
                if (turn == me.chooseAfter) me.keepBusiest();
                me.look();
            }
            for (auto& it : me.others) CloseHandle(it.thread);
            me.others.clear();
            timeEndPeriod(1);
            return 0;
        }, this, 0, nullptr);
        return "timing";
    }

    void frame(double from, double to) { if (running && to - from > threshold) slow.push_back({from, to}); }

    template <class Name> void finish(const fs::path& target, Name name) {
        if (!running) return;
        running = false;
        WaitForSingleObject(thread, INFINITE), CloseHandle(thread);
        std::ostringstream text;
        size_t k = 0;
        for (auto& frame : slow) {
            text << "frame " << (frame.to - frame.from) * 1000 << "\n";
            for (; k < count && notes[k].when < frame.to; ++k) {
                if (notes[k].when < frame.from) continue;
                if (notes[k].who) text << '~' << notes[k].who << ' ';
                for (int d = 0; d < notes[k].depth; ++d) text << (d ? " " : "") << name(notes[k].at[d]);
                text << "\n";
            }
        }
        put(target, text.str());
        notes.clear(), notes.shrink_to_fit();
    }
};
