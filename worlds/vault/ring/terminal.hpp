// The committee's terminal. It comes up before the eyes, asks something, and waits for one of the answers.
#pragma once
#include "hands.hpp"
#include "machines.hpp"
#include <functional>
#include <memory>

namespace ring {
class Terminal {
    static constexpr float Capital = 2.75f, Step = 4.05f, Left = -51, Top = 33.5f, Glass = -3, HalfTall = 47;
    static constexpr std::size_t Wide = 46;
    static constexpr int Pace = 6;                      // letters in one picture
    Machine machine;
    std::vector<std::unique_ptr<Line>> lines;
    std::vector<int> rows;                              // on which line each answer stands
    std::vector<std::string> answers;
    Line mark;
    int chosen = 0;
    bool held = true;                                   // the key that rang the bell is still down
    Pad before;

    void add(const std::string& text) {
        const float z = Top - Step * float(lines.size());
        lines.push_back(std::make_unique<Line>());
        lines.back()->say(text, {Left, Glass, z}, Capital);
    }
    void point() { mark.end(), mark.say(">", {Left, Glass, Top - Step * float(rows[std::size_t(chosen)])}, Capital); }

public:
    bool open() const { return bool(machine); }
    void ask(Models& models, const std::string& text, const std::vector<std::string>& answers_) {
        close();
        if (!machine.hang(models, "Terminal", TerminalParts)) return;
        add("ROBCO ARBITRATION SERVICE 2.1");
        add("");
        for (const std::string& line : broken(text, Wide)) add(line);
        add("");
        answers = answers_;
        chosen = 0;
        held = true;
        for (const std::string& answer : answers) {
            rows.push_back(int(lines.size()));
            add("  " + answer);
        }
        point();
    }
    void close() {
        for (const auto& line : lines) line->end();
        lines.clear();
        rows.clear();
        mark.end();
        machine.drop();
    }
    // Which answer was given in this picture, or -1. The last one is always the way out.
    int pass(Models& models, const Lens& lens, const Pad& now, const std::function<void(int)>& sounds) {
        int left = Pace;
        for (const auto& line : lines) if (left > 0) left = line->type(models, machine, left);
        mark.type(models, machine, 1);
        machine.inTheMiddle(lens, HalfTall);
        constexpr int Moves = 0x014F2A, Takes = 0x01BA99;
        const bool any = now.up || now.down || now.punch || now.heavy || now.guard;
        const auto fresh = [&](bool Pad::* key) { return !held && now.*key && !(before.*key); };
        const int many = int(answers.size()), was = chosen;
        if (fresh(&Pad::up)) chosen = (chosen + many - 1) % many;
        if (fresh(&Pad::down)) chosen = (chosen + 1) % many;
        if (chosen != was) {
            point();
            sounds(Moves);
        }
        const int answer = fresh(&Pad::punch) || fresh(&Pad::heavy) ? chosen : fresh(&Pad::guard) ? many - 1 : -1;
        before = now;
        held = held && any;
        if (answer >= 0) sounds(Takes);
        return answer;
    }
    const std::vector<std::string>& offers() const { return answers; }
};
}
