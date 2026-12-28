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
    struct Model { std::string path; V at; };
    std::string name, when, lost;
    bool ending = false;
    V at;
    float size = 1, facing = 0, tilt = 0;
    std::vector<Model> models;
    float out = 0, to = 0;                                          // 0 under the table, 1 where it belongs

    // It starts and stops softly.
    float risen() const { return out * out * (3 - 2 * out); }
};

class Tale {
public:
    static constexpr float Gone = 0, Lost = .3f, Next = .5f, There = 1, Seconds = 5;      // for the whole way up
    std::vector<Beat> beats;
    std::string fault;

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
            if (what == "beat" || what == "ending") {
                Beat b;
                b.ending = what == "ending", right = bool(in >> b.name >> b.at.x >> b.at.y >> b.size >> b.facing);
                in >> b.tilt;
                beats.push_back(b);
            } else if (right && what == "when") std::getline(in >> std::ws, beats.back().when);
            else if (right && what == "lost") std::getline(in >> std::ws, beats.back().lost);
            else if (right && what == "model") {
                Beat::Model m;
                right = bool(in >> m.path >> m.at.x >> m.at.y >> m.at.z), beats.back().models.push_back(m);
            } else right = false;
            if (!right) { fault = path + ", line " + std::to_string(number) + ": " + line; return false; }
        }
        return !beats.empty();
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
    // As it was when the player last looked: "goodsprings=1 primm=0.5".
    void recall(const std::string& seen) {
        std::istringstream in(seen);
        for (Beat& b : beats) b.out = 0;
        for (std::string word; in >> word;) {
            const auto cut = word.find('=');
            if (cut == word.npos) continue;
            for (Beat& b : beats) if (b.name == word.substr(0, cut)) b.out = std::clamp(std::strtof(word.c_str() + cut + 1, nullptr), 0.f, 1.f);
        }
    }
    std::string remember() const {
        std::string all;
        for (const Beat& b : beats) if (b.to > 0) all += (all.empty() ? "" : " ") + b.name + "=" + std::to_string(b.to).substr(0, 4);
        return all;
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
