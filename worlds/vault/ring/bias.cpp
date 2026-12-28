#include "fight.hpp"
#include <cstdio>
using namespace ring;
static int wins(Person a, Person b) {
    int first = 0;
    for (unsigned seed = 1; seed <= 1000; ++seed) {
        Match m(a, b); Rival x(seed * 2), y(seed * 2 + 1); float t = 0; constexpr float F = 1 / 47.f;
        while (m.phase != Match::Phase::Over && t < 400) { m.pass(F, {x.play(m, 0, F), y.play(m, 1, F)}), t += F; m.events.clear(); }
        first += m.winner == 0;
    }
    return first;
}
int main() {
    Person one{"One", .75f, .55f, .24f, "Khan Trick"}, two{"Two", .6f, .7f, .2f, "Ranger Takedown"}, same{"Same", .65f, .6f, .22f, "Jab"};
    printf("same/same %d  one/two %d  two/one %d of 1000\n", wins(same, same), wins(one, two), wins(two, one));
    for (const Move& mv : everybodysMoves()) { Person p = same; p.likes = mv.name; printf("%-16s against Jab: %d\n", mv.name, wins(p, same)); }
    Person e = same; e.eager = .75f; Person c = same; c.careful = .75f; Person q = same; q.quick = .16f;
    printf("eager %d careful %d quick %d\n", wins(e, same), wins(c, same), wins(q, same));
}
