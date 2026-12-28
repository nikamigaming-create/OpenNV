// The land of the map as its small people know it: how high it stands, what is in the way, and the way to anywhere.
// Written by ground.py. All places are in the game's units from the middle of the map.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <queue>
#include <string>
#include <vector>

namespace stage {

class Ground {
    float west = 0, south = 0, square = 1;
    int wide = 0, tall = 0;
    std::vector<float> height;
    std::vector<std::uint8_t> hard;

    int at(int column, int row) const { return std::clamp(row, 0, tall - 1) * wide + std::clamp(column, 0, wide - 1); }

public:
    enum Hardship : std::uint8_t { Open, Slow, Wall, Water };

    bool read(const std::string& path) {
        FILE* file = nullptr;
        if (fopen_s(&file, path.c_str(), "rb") || !file) return false;
        char mark[4]{};
        bool whole = fread(mark, 1, 4, file) == 4 && !std::memcmp(mark, "FCG1", 4) && fread(&west, 4, 1, file) == 1 && fread(&south, 4, 1, file) == 1 && fread(&square, 4, 1, file) == 1 &&
                     fread(&wide, 4, 1, file) == 1 && fread(&tall, 4, 1, file) == 1 && wide > 1 && tall > 1 && wide < 4096 && tall < 4096;
        if (whole) {
            const auto count = std::size_t(wide) * std::size_t(tall);
            height.resize(count), hard.resize(count);
            whole = fread(height.data(), 4, count, file) == count && fread(hard.data(), 1, count, file) == count;
        }
        fclose(file);
        return whole;
    }

    float high(float x, float y) const {
        const float across = (x - west) / square - .5f, along = (y - south) / square - .5f;
        const int column = int(std::floor(across)), row = int(std::floor(along));
        const float u = across - float(column), v = along - float(row);
        const auto h = [&](int c, int r) { return height[std::size_t(at(column + c, row + r))]; };
        return (h(0, 0) * (1 - u) + h(1, 0) * u) * (1 - v) + (h(0, 1) * (1 - u) + h(1, 1) * u) * v;
    }
    Hardship hardship(float x, float y) const {
        const int column = int(std::floor((x - west) / square)), row = int(std::floor((y - south) / square));
        if (column < 0 || row < 0 || column >= wide || row >= tall) return Water;
        return Hardship(hard[std::size_t(at(column, row))]);
    }
    bool open(float x, float y) const { return hardship(x, y) <= Slow; }

    // How far it is from everywhere to one place, by a way that people can walk.
    class Way {
        friend class Ground;
        static constexpr int Coarse = 2;       // squares to one step of the way
        const Ground* ground = nullptr;
        int columns = 0, rows = 0;
        std::vector<float> far_;
        float value(int c, int r) const { return c < 0 || r < 0 || c >= columns || r >= rows ? 1e9f : far_[std::size_t(r * columns + c)]; }

    public:
        bool known() const { return ground != nullptr; }
        // The direction that leads on from here; nothing when there is no way.
        void next(float x, float y, float& dx, float& dy) const {
            const float step = ground->square * Coarse;
            const int c = int((x - ground->west) / step), r = int((y - ground->south) / step);
            float best = value(c, r);
            dx = dy = 0;
            for (int j = -2; j <= 2; ++j)
                for (int i = -2; i <= 2; ++i) {
                    const float v = value(c + i, r + j) + .01f * float(i * i + j * j);
                    if (v < best) best = v, dx = float(i), dy = float(j);
                }
            const float size = std::sqrt(dx * dx + dy * dy);
            if (size > 0) dx /= size, dy /= size;
        }
    };
    Way way(float x, float y) const {
        Way all;
        all.ground = this, all.columns = (wide + Way::Coarse - 1) / Way::Coarse, all.rows = (tall + Way::Coarse - 1) / Way::Coarse;
        std::vector<float> cost(std::size_t(all.columns * all.rows));
        for (int r = 0; r < all.rows; ++r)
            for (int c = 0; c < all.columns; ++c) {
                int worst = Open;
                for (int j = 0; j < Way::Coarse; ++j) for (int i = 0; i < Way::Coarse; ++i) worst = std::max(worst, int(hard[std::size_t(at(c * Way::Coarse + i, r * Way::Coarse + j))]));
                constexpr float costs[] = {1, 3, 60, 4000};
                cost[std::size_t(r * all.columns + c)] = costs[worst];
            }
        all.far_.assign(cost.size(), 1e9f);
        using Spot = std::pair<float, int>;
        std::priority_queue<Spot, std::vector<Spot>, std::greater<Spot>> front;
        const float step = square * Way::Coarse;
        const int start = std::clamp(int((y - south) / step), 0, all.rows - 1) * all.columns + std::clamp(int((x - west) / step), 0, all.columns - 1);
        all.far_[std::size_t(start)] = 0, front.push({0.f, start});
        while (!front.empty()) {
            const auto [distance, here] = front.top();
            front.pop();
            if (distance > all.far_[std::size_t(here)]) continue;
            const int c = here % all.columns, r = here / all.columns;
            for (int j = -1; j <= 1; ++j)
                for (int i = -1; i <= 1; ++i) {
                    if ((!i && !j) || c + i < 0 || r + j < 0 || c + i >= all.columns || r + j >= all.rows) continue;
                    const int there = (r + j) * all.columns + c + i;
                    const float next = distance + cost[std::size_t(there)] * (i && j ? 1.414f : 1.f);
                    if (next < all.far_[std::size_t(there)]) all.far_[std::size_t(there)] = next, front.push({next, there});
                }
        }
        return all;
    }
};
}
