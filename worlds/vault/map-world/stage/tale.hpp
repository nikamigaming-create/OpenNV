// The story of a land on the map: its places rise out of the table as they are reached, the next one looks out halfway, and at the
// end the land keeps the ending it got. This part knows no game: it reads the file, and says how far out each place is.
#pragma once
#include "figure.hpp"
#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace stage {
using figure::V;

struct Beat {
    struct Model { std::string path; V at; float turn = 0; std::string only; };     // only: how the names of the shapes begin that one wants of it
    std::string name, when, lost;
    bool ending = false;
    V at;
    float size = 1, facing = 0, tilt = 0;
    float light = .2f;                                              // how much its own colours shine
    std::vector<Model> models;
    float out = 0, to = 0;                                          // 0 under the table, 1 where it belongs

    // It starts and stops softly.
    float risen() const { return out * out * (3 - 2 * out); }
};

class Tale {
public:
    static constexpr float Gone = 0, Lost = .3f, Next = .5f, There = 1, Seconds = 5;      // for the whole way up
    std::vector<Beat> beats;
    std::string from, fault;                                        // the game's file that the numbers of the quests belong to

    bool read(const std::string& path) {
        std::ifstream file(path);
        std::string line;
        beats.clear();
        for (int number = 1; std::getline(file, line); ++number) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            std::istringstream in(line);
            std::string what;
            if (!(in >> what) || what[0] == '#') continue;
            bool right = !beats.empty();
            if (what == "from") right = bool(in >> from);
            else if (what == "beat" || what == "ending") {
                Beat b;
                b.ending = what == "ending", right = bool(in >> b.name >> b.at.x >> b.at.y >> b.size >> b.facing);
                in >> b.tilt;
                beats.push_back(b);
            } else if (right && what == "when") std::getline(in >> std::ws, beats.back().when);
            else if (right && what == "lost") std::getline(in >> std::ws, beats.back().lost);
            else if (right && what == "model") {
                Beat::Model m;
                right = bool(in >> m.path >> m.at.x >> m.at.y >> m.at.z);
                if (std::string word; in >> m.turn >> word) right = word == "only" && in >> m.only;
                beats.back().models.push_back(m);
            } else if (right && what == "light") right = bool(in >> beats.back().light);
            else right = false;
            if (!right) { fault = path + ", line " + std::to_string(number) + ": " + line; return false; }
        }
        return !beats.empty();
    }
    // A question in words, "done 0842DD or aim 0842DD 50", as a script of New Vegas that answers 1. Nothing when it is not understood.
    std::string asked(const std::string& words) const {
        std::istringstream in(words);
        std::string script = "ref rQuest\nbegin function {}\n", what, number, more;
        while (in >> what) {
            if (what == "or") continue;
            const bool unless = what == "unless";                   // the next one says no
            if (unless && !(in >> what)) return {};
            std::string test;
            if (what == "is") {
                std::string sign;
                if (!(in >> number >> sign >> more)) return {};
                test = number + " " + sign + " " + more;
            } else {
                if (!(in >> number) || (what != "done" && !(in >> more))) return {};
                script += "let rQuest := GetFormFromMod \"" + from + "\" \"" + number + "\"\n";
                if (what == "done") test = "GetQuestCompleted rQuest";
                else if (what == "aim") test = "GetObjectiveDisplayed rQuest " + more;
                else if (what == "stage") test = "GetStageDone rQuest " + more;
                else return {};
            }
            script += "if " + test + (unless ? "\nreturn\nendif\n" : "\nSetFunctionValue 1\nreturn\nendif\n");
        }
        return script + "end";
    }
    // What has come about: one entry for each beat, 0 not yet, 1 reached, 2 lost again. An ending stands for the whole story.
    void know(const std::vector<int>& now, const std::string& ending) {
        bool begun = false, waits = true;
        for (std::size_t k = 0; k < beats.size(); ++k) begun = begun || now[k] != 0;
        for (std::size_t k = 0; k < beats.size(); ++k) {
            Beat& b = beats[k];
            if (b.ending) { b.to = b.name == ending ? There : Gone; continue; }
            if (now[k] == 2) b.to = Lost;
            else if (now[k] == 1 || !ending.empty()) b.to = There;
            else b.to = begun && waits ? Next : Gone, waits = false;
        }
    }
    // One after the other, in the order of the story. Says which one is on its way, or -1.
    int tick(float seconds) {
        for (std::size_t k = 0; k < beats.size(); ++k) {
            Beat& b = beats[k];
            if (b.out == b.to) continue;
            const float step = seconds / Seconds;
            b.out += std::clamp(b.to - b.out, -step, step);
            return int(k);
        }
        return -1;
    }
    bool still() const { return std::all_of(beats.begin(), beats.end(), [](const Beat& b) { return b.out == b.to; }); }
};
}
