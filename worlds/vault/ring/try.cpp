// Tries the rules of the ring without the game: single moves by hand, and then many fights of rivals against each other.
#include "caller.hpp"
#include "fighters.hpp"
#include <cstdio>
#include <cstring>
#include <future>
#include <map>
using namespace ring;

static int faults = 0;
static void expect(bool good, const char* what) { if (!good) ++faults, printf("WRONG: %s\n", what); }

// Somebody at the keys who presses one after the other.
struct Hands {
    Match match;
    std::vector<Event> seen;
    explicit Hands(Person one = {"One"}) : match(std::move(one), {"Two"}) {}
    void wait(float time, Pad a = {}, Pad b = {}) {
        for (float t = 0; t < time; t += Match::Step) match.pass(Match::Step * 1.0001f, {a, b});
        seen.insert(seen.end(), match.events.begin(), match.events.end());
        match.events.clear();
    }
    static Pad key(char k) {                            // the first fighter looks to the right
        Pad p;
        (k == 'f' ? p.right : k == 'b' ? p.left : k == 'u' ? p.up : k == 'd' ? p.down : k == 'p' ? p.punch : k == 'h' ? p.heavy : p.guard) = true;
        return p;
    }
    void press(const char* run, Pad b = {}) { for (; *run; ++run) wait(.05f, key(*run), b), wait(.05f, {}, b); }
    bool happened(Event::Kind kind, const char* move = nullptr) const {
        for (const Event& e : seen) if (e.kind == kind && (!move || (e.move && !strcmp(e.move->name, move)))) return true;
        return false;
    }
    void close() { wait(2), stand(80); }
    void stand(float apart) { match.two[0].at = -apart / 2, match.two[1].at = apart / 2, seen.clear(); }
    void end() { close(), match.two[1].health = 1, match.two[0].wins = 1, press("p"), wait(1); }
};

// How many of so many fights the first one wins.
static int won(const Person& a, const Person& b, unsigned fights) {
    int first = 0;
    for (unsigned seed = 1; seed <= fights; ++seed) {
        Match match(a, b);
        Rival left(seed * 2), right(seed * 2 + 1);
        constexpr float Frame = 1 / 47.f;
        for (float time = 0; match.phase != Match::Phase::Over && time < 400; time += Frame) {
            match.pass(Frame, {left.play(match, 0, Frame), right.play(match, 1, Frame)});
            match.events.clear();
        }
        first += match.winner == 0;
    }
    return first;
}

// Neither a place in the ring nor a loved move may decide a fight by itself.
static void balance() {
    constexpr unsigned Fights = 300;
    const Person plain{"Plain", .65f, .6f, .22f, "Jab"};
    std::vector<std::future<int>> all;
    for (const Move& m : everybodysMoves()) {
        Person lover = plain;
        lover.likes = m.name;
        all.push_back(std::async(std::launch::async, [=] { return won(lover, plain, Fights); }));
    }
    for (std::size_t k = 0; k < all.size(); ++k) {
        const int share = all[k].get() * 100 / int(Fights);
        const char* const name = everybodysMoves()[k].name;
        printf("  who loves %-16s wins %d in a hundred\n", name, share);
        if (share < 35 || share > 65) {
            printf("WRONG: %s decides too much\n", name);
            ++faults;
        }
    }
}

// Each of the four against each other one: anybody can win, and nobody is only there to lose.
static void theFour() {
    static constexpr unsigned Fights = 200;
    const auto& all = characters();
    std::array<std::array<std::future<int>, 4>, 4> wins;
    std::array<int, 4> total{};
    for (std::size_t a = 0; a < 4; ++a) {
        for (std::size_t b = 0; b < 4; ++b) {
            if (a != b) wins[a][b] = std::async(std::launch::async, [&all, a, b] { return won(all[a].person, all[b].person, Fights); });
        }
    }
    for (std::size_t a = 0; a < 4; ++a) for (std::size_t b = 0; b < 4; ++b) if (a != b) { const int first = wins[a][b].get(); total[a] += first, total[b] += int(Fights) - first; }
    for (std::size_t k = 0; k < 4; ++k) {
        const int share = total[k] * 100 / int(Fights * 6);
        printf("  %-16s wins %d in a hundred against the others\n", all[k].person.name.c_str(), share);
        if (share < 35 || share > 65) {
            printf("WRONG: %s is no match for the others, or they are none\n", all[k].person.name.c_str());
            ++faults;
        }
    }
}

// What only one of the four can do, from across the room: that it works, and what helps against it.
static void tricks() {
    Pad duck, guard;
    duck.down = guard.guard = true;
    for (const Character& who : characters()) {
        const Move& own = *who.person.own;
        const auto meets = [&](Pad other, Event::Kind kind) {
            Hands h(who.person);
            h.close();
            h.stand(200);
            h.wait(.1f, {}, other);
            h.press(own.run, other);
            h.wait(1.1f, {}, other);
            return h.happened(kind, kind == Event::Freezes ? nullptr : own.name);
        };
        if (!meets({}, Event::Hit)) {
            printf("WRONG: %s does not work from afar\n", own.name);
            ++faults;
        }
        if (!meets(guard, Event::Guarded)) {
            printf("WRONG: no guard against %s\n", own.name);
            ++faults;
        }
        if (own.height == Height::High && meets(duck, Event::Hit)) {
            printf("WRONG: nobody can duck under %s\n", own.name);
            ++faults;
        }
        if (own.freezes) expect(meets({}, Event::Freezes), "the cold freezes");
    }
    Hands h(characters()[0].person);
    h.close();
    h.stand(200);
    h.press("dbp");
    h.wait(.7f);
    expect(h.match.two[0].at > h.match.two[1].at && h.match.two[0].side == -1 && h.match.two[1].side == 1, "she comes out behind the other, and both look at each other");
}

// Everybody against everybody, with somebody who listens: whether each sound exists, whether two ever talk at once, and how much is said.
static void talk() {
    std::map<std::string, int> heard;
    float all = 0, spoken = 0, quietFrom = 0;
    int fights = 0, rounds = 0;
    Voices voices;
    float now = 0;
    voices.speaker = [&](int number, bool begins) {
        const Sound& sound = Sounds[number];
        if (sound.lasts <= 0) return;
        if (!begins) { spoken -= quietFrom - now, quietFrom = now; return; }          // broken off
        if (now < quietFrom - .02f) ++faults, printf("WRONG: %s begins while somebody else talks\n", sound.name);
        ++heard[sound.name];
        spoken += sound.lasts;
        quietFrom = now + sound.lasts;
    };
    voices.tells = [](const std::string& what) { ++faults, printf("WRONG: %s\n", what.c_str()); };
    for (unsigned seed = 1; seed <= 20; ++seed) {
        for (const Character& a : characters()) {
            for (const Character& b : characters()) {
                if (&a == &b) continue;
                Match match(a.person, b.person);
                Caller caller;
                caller.begin(a, b);
                Rival one(seed * 2), two(seed * 2 + 1);
                while (match.phase != Match::Phase::Ending && faults < 20) {
                    constexpr float Frame = 1 / 60.f;
                    match.pass(Frame, {one.play(match, 0, Frame), two.play(match, 1, Frame)});
                    for (const Event& e : match.events) rounds += e.kind == Event::Fight, caller.hear(voices, match, e);
                    match.events.clear();
                    caller.pass(voices, match);
                    voices.pass(Frame);
                    now += Frame;
                    all += Frame;
                }
                ++fights;
            }
        }
    }
    expect(heard["resolve"] == rounds, "every round is to be begun aloud");
    expect(heard["conclude"] == fights, "every fight is to be concluded aloud");
    printf("Voices: in %d fights somebody talks %.0f percent of the time.\n", fights, 100 * spoken / all);
    for (const auto& [name, times] : heard) printf("  %-20s %.2f a fight\n", name.c_str(), float(times) / float(fights));
}

int main() {
    balance();
    theFour();
    talk();
    for (const Move& m : everybodysMoves()) {
        Hands h;
        h.close();
        h.press(m.run);
        h.wait(1);
        if (!h.happened(Event::Swing, m.name) || !h.happened(Event::Hit, m.name)) {
            printf("WRONG: %s does not land\n", m.name);
            ++faults;
        }
    }
    { Hands h; h.close(); Pad guard; guard.guard = true; h.wait(.1f, {}, guard), h.press("h", guard), h.wait(.6f, {}, guard); expect(h.happened(Event::Guarded) && !h.happened(Event::Hit), "a guard stops a blow"); }
    { Hands h; h.close(); Pad duck; duck.down = true; h.wait(.1f, {}, duck), h.press("h", duck), h.wait(.6f, {}, duck); expect(!h.happened(Event::Hit), "one ducks under a high blow"); }
    { Hands h; h.close(); Pad guard; guard.guard = true; h.wait(.1f, {}, guard), h.press("dh", guard), h.wait(.6f, {}, guard); expect(h.happened(Event::Hit, "Low kick"), "a kick at the legs gets under a guard"); }
    { Hands h; h.close(); Pad up; up.up = true; h.wait(.1f, {}, up), h.press("dh"), h.wait(.2f); expect(!h.happened(Event::Hit), "one jumps over a kick at the legs"); }
    { Hands h; h.close(); h.press("f"), h.wait(.6f), h.press("f"), h.wait(.6f), h.press("h"), h.wait(.6f); expect(!h.happened(Event::Swing, "Legion Assault"), "keys pressed slowly are no run"); }
    for (const auto& [run, finish] : {std::pair{"fdp", Finish::Brutal}, {"dug", Finish::Childhood}, {"bbg", Finish::Apology}}) {
        Hands h;
        h.end();
        h.wait(.5f);
        expect(h.match.phase == Match::Phase::Conclude, "the loser sways");
        h.press(run);
        h.wait(.2f);
        if (h.match.finish != finish) {
            printf("WRONG: %s ends as %d\n", run, int(h.match.finish));
            ++faults;
        }
        h.wait(lengthOf(finish, h.match.two[0].who) + 1);
        expect(h.match.phase == Match::Phase::Over, "an ending ends");
    }
    { Hands h; h.end(), h.wait(11); expect(h.match.finish == Finish::None && h.match.phase == Match::Phase::Over, "without keys the loser just falls"); }

    tricks();

    std::map<std::string, int> used;
    int fights = 0, first = 0, blows = 0, even = 0;
    std::array<int, 4> ends{};
    float shortest = 1e9f, longest = 0, all = 0, best = 0;
    for (unsigned seed = 1; seed <= 400; ++seed) {
        Match match({"One", .75f, .55f, .24f, "Khan Trick"}, {"Two", .6f, .7f, .2f, "Ranger Takedown"});
        Rival a(seed * 2), b(seed * 2 + 1);
        float time = 0;
        while (match.phase != Match::Phase::Over && time < 400) {
            constexpr float Frame = 1 / 47.f;           // not in step with the rules
            match.pass(Frame, {a.play(match, 0, Frame), b.play(match, 1, Frame)});
            time += Frame;
            const Fighter &l = match.two[0], &r = match.two[1];
            expect(std::abs(l.at) <= Match::Wall + .01f && std::abs(r.at) <= Match::Wall + .01f, "somebody left the line");
            expect((r.at - l.at) * float(l.side) > Match::Near - 1, "they went through each other");
            expect(l.side == -r.side, "somebody turned the back");
            for (const Event& e : match.events) {
                even += e.kind == Event::Even;
                if (e.kind == Event::Swing) ++used[e.move->name];
                if (e.kind == Event::Hit) {
                    ++blows;
                    best = std::max(best, float(e.count));
                }
                if (e.kind == Event::Ending) ++ends[std::size_t(e.count)];
            }
            match.events.clear();
        }
        expect(match.phase == Match::Phase::Over, "a fight never ends");
        ++fights;
        first += match.winner == 0;
        all += time;
        shortest = std::min(shortest, time);
        longest = std::max(longest, time);
        if (faults > 20) break;
    }
    printf("%d fights: %.0f seconds on average, %.0f to %.0f. The first won %d. %d rounds were even. %d blows, %.0f in one go at most.\n", fights, all / float(fights), shortest, longest, first, even, blows, best);
    printf("Endings: %d just fell, %d brutal, %d childhood, %d apology.\n", ends[0], ends[1], ends[2], ends[3]);
    for (const auto& [name, times] : used) printf("  %-16s %d\n", name.c_str(), times);
    puts(faults ? "NOT right" : "all right");
    return faults != 0;
}
