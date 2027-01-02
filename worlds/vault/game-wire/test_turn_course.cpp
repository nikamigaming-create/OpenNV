#include "turn_course.hpp"
#include "corner_course.hpp"
#include "door_course.hpp"
#include <sstream>
#include <cassert>

void checkCorner(int turn, int radius, bool obstructed, double gain) {
    using namespace corner;
    double x = -5 * 4096 + 2048, y = 4 * 4096 - 2048, yaw = 157.;
    for (int lap = 0; lap < 3; ++lap) {
        Guide driver;
        driver.site = {-5, 4, radius, 1, -1, turn, lap > 0};
        course::Mouse mouse;
        int dx = 0;
        unsigned quadrants = 0;
        double now = 0;
        for (int i = 0; i < 2400 && driver.ok && !driver.complete; ++i) {
            const double dt = i % 83 == 28 ? .053 : .0167;
            now += dt;
            auto target = driver.sample(now, x, y, yaw);
            dx = mouse.next(target.heading, yaw, dx);
            yaw = std::remainder(yaw + gain * dx, 360.);
            if (!obstructed && target.control == 0) {
                x += std::sin(yaw / degrees) * dt * 330.;
                y += std::cos(yaw / degrees) * dt * 330.;
            }
            quadrants |= 1u << (unsigned(x > -5*4096) + unsigned(y > 4*4096)*2);
        }
        if (obstructed) {
            assert(!driver.ok && !driver.complete && now < 3.);
            return;
        }
        assert(driver.ok && driver.complete);
        if (lap) assert(quadrants == 15 && driver.travel > 345. && driver.travel < 375.);
    }
}

int main() {
    using namespace course;
    {
        using namespace doorway;
        Guide portal;
        std::istringstream spec("10 20 0 100 200 300");
        assert(portal.link.read(spec));
        auto step = [&](double t, unsigned keys, unsigned aim, unsigned cell, double x, bool menu, unsigned flags) {
            return portal.step(t, keys, aim, cell, 0, x, 200., 300., !menu, flags, true);
        };
        assert(step(.1, 0, 10, 3, 0., false, 0) == Aim);
        assert(step(.5, 0, 10, 3, 0., false, 0) == Use);
        assert(step(.52, 1, 0, 3, 0., true, 0) == Wait);
        assert(step(1.1, 1, 0, 20, 100., true, 0) == Wait);
        assert(step(1.2, 1, 0, 20, 100., false, 0) == Forward);
        assert(step(1.3, 3, 0, 20, 112., false, 1) == Stop);
        assert(step(2.1, 3, 0, 20, 114., false, 0) == Arrived);
        portal.phase = Aim;
        assert(step(.1, 0, 11, 3, 0., false, 0) == Blocked);
        portal.phase = Use;
        assert(step(.5, 0, 10, 3, 0., false, 0) == Blocked);
        portal.link.world = 2;
        assert(portal.link.there(7, 2, 100., 210., 300.));
        assert(!portal.link.there(7, 3, 100., 210., 300.));
        assert(!portal.link.there(7, 2, 95., -260., 300.));
    }
    for (const char* line : {"-5 6 360 1 -1 1 1", "0 0 0 0 1 1 1", "1 1 401 0 1 1 1", "1 1 400 1 1 1 1 x"}) {
        std::istringstream in(line);
        corner::Site site;
        assert(site.read(in) == (line[0] == '-'));
    }
    for (int way : {1, -1})
        for (int radius : {360, 440, 680})
            for (double gain : {.08, .115, .6}) checkCorner(way, radius, false, gain);
    checkCorner(1, 440, true, .115);
    unsigned last = 0;
    for (auto& leg : legs) {
        assert(leg.endMs > last && leg.control <= neutral);
        last = leg.endMs;
    }
    assert(target(0.).control == neutral);
    assert(target(1.5).control == 0);
    assert(target(4.5).heading == 45.);
    assert(target(10.8).control == neutral);
    assert(target(length).control == neutral);
    for (double gain : {.015, .08, .2, .6, 1.4}) {
        Mouse mouse;
        double yaw = 350.;
        int dx = 0;
        for (unsigned i = 0; i < 1320; ++i) {
            const auto t = i / 60.;
            const auto sample = target(t);
            dx = mouse.next(sample.heading, yaw, dx);
            assert(std::abs(dx) <= 96);
            yaw = std::fmod(yaw + gain * dx + 360., 360.);
            if (i == 400 || i == 850 || i == 1318)
                assert(std::abs(std::remainder(yaw - 350. - sample.heading, 360.)) < 4.);
        }
    }
    Input input;
    input.offer(17, 20, 100);
    assert(input.live(599, true));
    assert(input.keyboard() == 17 && input.keyboard() == 17);
    assert(input.mouse() == 20 && input.mouse() == 0 && input.delivered == 20);
    assert(!input.live(600, true) && !input.keyboard() && !input.mouse());
    input.offer(31, -33, 700);
    assert(!input.live(701, false) && !input.keyboard() && !input.mouse());
}
