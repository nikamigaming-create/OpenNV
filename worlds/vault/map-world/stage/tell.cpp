// Tries the stories of the lands without the game.
#include "tale.hpp"
#include <cstdio>
using namespace stage;
int faults = 0;
void check(bool right, const char* what) { if (!right) ++faults, std::printf("WRONG: %s\n", what); }

int main(int, char** names) {
    Tale t;
    if (!t.read(names[1])) return std::printf("%s\n", t.fault.empty() ? "cannot be read" : t.fault.c_str()), 1;
    for (const Beat& b : t.beats) check(!t.asked(b.when).empty() && (b.lost.empty() || !t.asked(b.lost).empty()), ("the question of " + b.name).c_str());
    const auto all = t.beats.size();
    const auto run = [&] { int moves = 0, last = -1; for (int k = 0; k < 100000; ++k) { const int now = t.tick(.016f); if (now < 0) break; if (now != last) ++moves, last = now; } return moves; };
    t.know(std::vector<int>(all, 0), "");
    check(t.still(), "before the story nothing is to be seen");
    std::vector<int> now(all, 0);
    now[0] = 1;
    t.know(now, "");
    check(run() == 2 && t.beats[0].out == 1 && t.beats[1].out == Tale::Next && t.beats[2].out == 0, "the first place stands, the second looks out");
    now[1] = 1, t.know(now, "");
    check(run() == 2 && t.beats[1].out == 1 && t.beats[2].out == Tale::Next, "only what changed moves");
    now[0] = 2, t.know(now, ""), run();
    check(t.beats[0].out == Tale::Lost, "a lost place sinks");
    int endings = 0;
    for (std::size_t k = 0; k < all; ++k) if (t.beats[k].ending) {
        t.know(now, t.beats[k].name), run(), ++endings;
        int standing = 0;
        for (const Beat& b : t.beats) standing += b.ending && b.out == 1;
        check(standing == 1 && t.beats[k].out == 1 && t.beats[k - std::size_t(endings)].out == 1, "just one ending stands, and the whole story below it");
    }
    std::printf(faults ? "%d faults\n" : "%d places, %d endings, all right\n", faults ? faults : int(all) - endings, endings);
    return faults != 0;
}
