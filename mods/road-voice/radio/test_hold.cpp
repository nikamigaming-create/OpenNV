// The menu, another window and a lost device, on the real sound engine with its master at zero. Without a sound device it says so and passes.
#include "radio.cpp"
#include <cstdio>
#include <objbase.h>

namespace {
unsigned long long heardSoFar() {
    XAUDIO2_VOICE_STATE state{};
    radio.source->GetState(&state);
    return state.SamplesPlayed;
}

int wrong(const char* what) {
    std::printf("wrong: %s\n", what);
    return 1;
}
}

int main() {
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return wrong("COM");     // the game has done that already
    muted = true;
    if (!activate()) {
        std::puts("no sound device, hold not tested");
        return 0;
    }
    radio.wave.channels = 1;
    radio.wave.sampleRate = 48000;
    radio.wave.offset = 0;
    radio.wave.size = 48000 * 2 * 2;
    radio.wave.file.resize(radio.wave.size);
    radio.name = "silence";
    if (radio.start(false, 1.f, 1.f) != 1) return wrong("start");
    Sleep(200);
    if (!heardSoFar()) return wrong("nothing plays");

    radio.hold(true);
    Sleep(60);
    const auto stood = heardSoFar();
    const auto before = radio.deadline;
    Sleep(300);
    if (heardSoFar() != stood || radio.poll() != 1) return wrong("goes on behind the menu");
    radio.hold(false);
    Sleep(200);
    if (heardSoFar() <= stood) return wrong("does not go on after the menu");
    if (radio.deadline < before + 300) return wrong("menu time counts");

    // This console never owns the window in front when a build runs it. If it does, there is nothing to hush.
    Sleep(450);
    if (Watch::elsewhere() != watch.hushed) return wrong("another window");
    watch.beat = GetTickCount64();
    attend();
    if (watch.hushed) return wrong("stays quiet");

    watch.OnCriticalError(E_FAIL);
    halt();
    if (output || device || radio.source) return wrong("keeps a lost device");
    if (!activate() || watch.lost) return wrong("does not come back");
    halt();
    std::puts("menu, other window and lost device");
    return 0;
}
