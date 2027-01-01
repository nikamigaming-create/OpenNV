#include "free_page.hpp"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <random>
#include <thread>
#include <vector>

void check(bool right, const char* what) { if (!right) std::printf("free pages failed: %s\n", what), std::exit(1); }

// The plain walk, one number after the other. Not inlined and not made wider, as in the game.
__declspec(noinline) uint32_t plain(const uint16_t* uses, uint32_t count) {
    for (volatile uint32_t page=0; page<count; page = page+1) if (uses[page] == pages::Free) return page;
    return pages::None;
}

// Every length, every start and every place of the first free page, with full, empty and nearly free numbers around it.
void everyPlace() {
    std::vector<uint16_t> room(128);
    for (uint32_t start=0; start<8; ++start) for (uint32_t count=0; count<=100; ++count) for (uint32_t at=0; at<=count; ++at)
        for (const uint16_t other : {uint16_t(0), uint16_t(1), uint16_t(0xFF), uint16_t(0xFF00), uint16_t(0xFFFE)}) {
            std::fill(room.begin(), room.end(), pages::Free);       // free ones right before and behind the list must not count
            std::fill_n(room.begin()+start, at, other);
            const uint32_t right = at == count ? pages::None : at;
            check(pages::firstFree(&room[start], count) == right && plain(&room[start], count) == right, "every place");
        }
}

// Takes and gives of a long game, both ways side by side.
void longGame() {
    std::mt19937 dice(7);
    std::vector<uint16_t> uses(16384, pages::Free);
    std::vector<uint32_t> taken;
    for (int i=0; i<60000; ++i) {
        if (taken.empty() || dice()%5 > 1) {
            const uint32_t page = pages::firstFree(uses.data(), uint32_t(uses.size()));
            check(page == plain(uses.data(), uint32_t(uses.size())), "the same page as the plain walk");
            if (page == pages::None) continue;
            uses[page] = uint16_t(dice()%512);
            taken.push_back(page);
        } else {
            std::swap(taken[dice()%taken.size()], taken.back());
            uses[taken.back()] = pages::Free;
            taken.pop_back();
        }
    }
}

// Eight threads on one pool with one lock. No page may ever have two owners.
void threads() {
    constexpr uint32_t Count = 4096;
    std::vector<uint16_t> uses(Count, pages::Free);
    const auto owner = std::make_unique<std::atomic<int>[]>(Count);
    std::mutex lock;
    std::atomic<bool> twice{false};
    std::atomic<uint32_t> takes{0};
    std::vector<std::thread> people;
    for (int who=1; who<=8; ++who) people.emplace_back([&, who] {
        std::mt19937 dice(who);
        std::vector<uint32_t> mine;
        for (int i=0; i<60000; ++i) {
            if (mine.size() < 16 || dice()%2 && mine.size() < 600) {
                uint32_t page;
                {
                    std::lock_guard held(lock);
                    page = pages::firstFree(uses.data(), Count);
                    if (page != pages::None) uses[page] = 0;
                }
                if (page == pages::None) continue;
                int nobody = 0;
                if (!owner[page].compare_exchange_strong(nobody, who)) twice = true;
                mine.push_back(page);
                ++takes;
            } else {
                std::swap(mine[dice()%mine.size()], mine.back());
                int me = who;
                if (!owner[mine.back()].compare_exchange_strong(me, 0)) twice = true;
                std::lock_guard held(lock);
                uses[mine.back()] = pages::Free;
                mine.pop_back();
            }
        }
    });
    for (auto& one : people) one.join();
    check(!twice && takes > 200000, "a page with two owners");
}

double milliseconds(uint32_t (*find)(const uint16_t*, uint32_t), const std::vector<uint16_t>& uses) {
    uint32_t sum = 0;
    const auto began = std::chrono::steady_clock::now();
    for (int i=0; i<2000; ++i) sum += find(uses.data(), uint32_t(uses.size()));
    check(sum != 1, "timing");
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now()-began).count();
}

int main() {
    everyPlace();
    longGame();
    threads();
    std::vector<uint16_t> full(16384, 3);
    full.back() = pages::Free;
    const double before = milliseconds(plain, full), after = milliseconds([](const uint16_t* u, uint32_t n) { return pages::firstFree(u, n); }, full);
    std::printf("free pages passed: 2000 pages out of a list of 16384 took %.1f ms one by one and %.2f ms 32 at a time\n", before, after);
}
