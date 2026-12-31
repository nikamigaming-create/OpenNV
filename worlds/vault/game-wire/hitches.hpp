// What the game's main thread was doing in the frames that ran long.
//
// While it runs, a thread of our own stops the game's thread about a thousand times a second for a moment, notes where it stands and who
// called it, and lets it go. Only the notes from long frames are written. This costs some speed, so its flights are not the measured ones.
#pragma once

struct Hitches {
    static constexpr int DEPTH = 40;
    static constexpr DWORD CODE = 0x401000, CODE_END = 0xFDF000;
    static constexpr double LONG_FRAME = .025;
    struct Note { double when; int depth; DWORD at[DEPTH]; };
    struct Frame { double from, to; };
    std::vector<Note> notes;
    std::vector<Frame> slow;
    std::atomic<bool> running = false;
    HANDLE thread = nullptr, watched = nullptr;
    size_t count = 0;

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

    void look() {
        static DWORD stack[4096];
        CONTEXT at = {};
        at.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        SIZE_T size = 0;
        const double when = seconds();
        if (SuspendThread(watched) == DWORD(-1)) return;
        GetThreadContext(watched, &at);
        for (SIZE_T want = sizeof stack; want >= 1024 && !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(at.Esp), stack, want, &size); want /= 2) size = 0;
        ResumeThread(watched);
        if (count >= notes.size()) return;
        Note& note = notes[count];
        note.when = when, note.at[0] = at.Eip;
        int depth = follow(stack, at.Esp, DWORD(size), at.Ebp, note.at + 1, DEPTH - 1);
        // Drivers and some system code keep no frame pointer. Begin at the first frame on the stack that has a real chain above it.
        for (DWORD k = 0; depth < 4 && k + 1 < size / 4; ++k)
            if (calledFrom(stack[k + 1])) depth = follow(stack, at.Esp, DWORD(size), at.Esp + k * 4, note.at + 1, DEPTH - 1);
        note.depth = depth + 1;
        ++count;
    }

    std::string start(HANDLE player) {
        if (running) return "hitches already active";
        notes.resize(40000), slow.clear(), count = 0, watched = player, running = true;
        thread = CreateThread(nullptr, 0, [](void* self) -> DWORD {
            timeBeginPeriod(1);
            SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
            for (auto& me = *static_cast<Hitches*>(self); me.running; Sleep(1)) me.look();
            timeEndPeriod(1);
            return 0;
        }, this, 0, nullptr);
        return "timing";
    }

    void frame(double from, double to) { if (running && to - from > LONG_FRAME) slow.push_back({from, to}); }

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
                for (int d = 0; d < notes[k].depth; ++d) text << (d ? " " : "") << name(notes[k].at[d]);
                text << "\n";
            }
        }
        put(target, text.str());
        notes.clear(), notes.shrink_to_fit();
    }
};
