// RobCo's machines before the player's eyes, and what glows on their screens. Every letter is a thing of its own in the room, made of the dots of the
// game's own terminal font.
#pragma once
#include "machines_parts.hpp"
#include "props.hpp"
#include "view.hpp"

namespace ring {
class Machine {
    static constexpr float Near = 60, Drawn = 150, Fits = .5933f;     // how far off it hangs, how far off it was photographed, and how much it was made to fill
    Prop prop;

public:
    bool hang(Models& models, const char* file, std::span<const Part> parts) { return prop.hang(models, file, parts); }
    void drop() { prop.drop(); }
    void* root() const { return prop.root(); }
    explicit operator bool() const { return bool(prop); }
    void light(std::string_view part, bool on) { prop.hide(part, !on); }
    // Its middle so many of its own units over the upper edge of the picture (if above) or the lower one. Larger fills more of the picture.
    void atTheEdge(const Lens& lens, float inside, bool above, float larger = 1) {
        const float size = lens.wide / Fits * larger, edge = lens.tall * Drawn * (above ? 1.f : -1.f);
        prop.hangAt(lens.before({0, Near, (edge + (above ? -inside : inside) * size) * Near / Drawn}, size * Near / Drawn));
    }
    void inTheMiddle(const Lens& lens, float halfTall) {
        const float size = std::min(lens.tall * Drawn / halfTall, lens.wide / Fits * 1.3f);
        prop.hangAt(lens.before({0, Near, 0}, size * Near / Drawn));
    }
};

// One line on a screen. It is typed a few letters at a time, as RobCo's machines do.
class Line {
    std::vector<void*> letters;
    std::string text;
    std::size_t typed = 0;
    Vec at{};                                           // where its first letter stands, in the machine's own units
    float high = 1;

    void clear() {
        for (void*& letter : letters) Models::drop(letter);
        letters.clear();
        typed = 0;
    }

public:
    enum class Side { Left, Middle, Right };
    float wide() const { return float(text.size()) * LetterWide * high; }
    void say(const std::string& words, Vec where, float high_, Side side = Side::Left) {
        if (words == text && !letters.empty()) return;
        clear();
        text = words;
        at = where;
        high = high_;
        at.x -= side == Side::Left ? 0 : side == Side::Right ? wide() : wide() / 2;
    }
    // Types so many letters more, and says how many of them it did not need.
    int type(Models& models, const Machine& machine, int many) {
        while (many > 0 && typed < text.size()) {
            const int letter = static_cast<unsigned char>(text[typed]);
            const float x = at.x + float(typed) * LetterWide * high;
            ++typed;
            if (letter <= ' ' || letter > '~') continue;
            void* const made = models.hang("FCRing\\Letters\\" + std::to_string(letter) + ".nif");
            if (!made) continue;
            Transform t = still(high);
            t.p = {x, at.y, at.z};
            scene::moveParent(made, machine.root());
            scene::local(made) = t;
            letters.push_back(made);
            --many;
        }
        return many;
    }
    bool whole() const { return typed >= text.size(); }
    void end() { clear(), text.clear(); }
};

// Breaks a text into lines that are no longer than a screen is wide.
inline std::vector<std::string> broken(const std::string& text, std::size_t wide) {
    std::vector<std::string> lines(1);
    std::string word;
    for (const char c : text + " ") {
        if (c != ' ' && c != '\n') { word += c; continue; }
        if (!lines.back().empty() && lines.back().size() + 1 + word.size() > wide) lines.emplace_back();
        lines.back() += (lines.back().empty() ? "" : " ") + word;
        word.clear();
        if (c == '\n') lines.emplace_back();
    }
    return lines;
}
}
