#pragma once
#include <algorithm>
#include <cmath>
#include <istream>
#include <string>
#include "turn_course.hpp"

// Keep the actor moving with its ordinary forward binding and relative look.
// No game pointers. A blocked route stops instead of forcing an arrival.
namespace corner {
constexpr double degrees = 57.29577951308232;
struct Site {
    int x, y, radius, east, north, turn, lap;
    bool read(std::istream& in) {
        std::string extra;
        return (in >> x >> y >> radius >> east >> north >> turn >> lap) && !(in >> extra)
            && x > -32768 && x <= 32767 && y > -32768 && y <= 32767
            && radius >= 300 && radius <= 800 && (east == -1 || east == 1)
            && (north == -1 || north == 1) && (turn == -1 || turn == 1) && (lap == 0 || lap == 1);
    }
    double start() const { return std::atan2(double(east), double(north)) * degrees; }
    double offset() const { return radius / std::sqrt(2.); }
};

struct Guide {
    Site site{};
    double travel = 0, held = 0, still = 0, old = 0, best = 1e9, yaw = 0, offset = 0;
    bool first = true, arrival = false, ok = true, complete = false;
    course::Target sample(double now, double x, double y, double angle) {
        const double a = x - site.x * 4096., b = y - site.y * 4096.;
        const double dx = site.offset() * site.east - a, dy = site.offset() * site.north - b;
        const double r = std::hypot(a, b), distance = std::hypot(dx, dy);
        const double polar = std::atan2(a, b) * degrees;
        const double tangent = site.start() + site.turn * 90.;
        if (first) {
            first = false;
            old = polar;
            yaw = angle;
            offset = std::remainder(polar - site.start(), 360.) * site.turn;
            if (site.lap && (distance > 70. || std::abs(std::remainder(tangent-angle, 360.)) > 8.)) ok = false;
        }
        const double step = std::remainder(polar - old, 360.) * site.turn;
        old = polar;
        if (site.lap) travel += step;
        if (!std::isfinite(r + angle + now) || now > (site.lap ? 23. : 34.) || distance > 7500.
                || (site.lap && (std::abs(r - site.radius) > 120. || std::abs(step) > 50. || travel < -10.))) ok = false;
        double aim = tangent;
        unsigned key = course::neutral;
        // The player coasts after releasing forward. Aim at the same world
        // mark every lap, so an approach error cannot accumulate on repeat.
        const double remaining = site.lap ? (360. - travel - offset) * site.radius / degrees : distance;
        if (!arrival && remaining < 46.) arrival = true;
        if (arrival) {
            if (distance > 70.) ok = false;
            if (std::abs(std::remainder(aim-angle, 360.)) > 2.) still = now;
            if (now - still > .48) complete = true;
        } else {
            still = now;
            if (remaining < best - 14.) { best = remaining; held = now; }
            if (now - held > 2.4) ok = false;
            if (site.lap) {
                // Aim along the tangent, with a small radial correction
                // and a short lead for the camera and movement polls.
                aim = polar + site.turn * (90. + std::atan2(r - site.radius, 120.) * degrees + 2.);
            } else aim = std::atan2(dx, dy) * degrees;
            if (std::abs(std::remainder(aim-angle, 360.)) < 23.) key = 0;
        }
        return {arrival ? 2u : unsigned(site.lap), key, aim - yaw};
    }
};
} // namespace corner
