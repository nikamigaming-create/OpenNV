// What somebody at the PC presses: keyboard, mouse and gamepad together. A script can press keys as well, one after the other.
#pragma once
#include "fight.hpp"
#include "../map-world/stage/script.hpp"
#include <array>
#include <string>

namespace ring {
class Hands {
    enum Key { Left = 1, Right = 2, Up = 4, Down = 8, Punch = 16, Heavy = 32, Guard = 64 };
    Script* keys = nullptr;
    struct Stick { unsigned long packet; unsigned short buttons; unsigned char left, right; short x, y, lookX, lookY; };
    using Read = unsigned long(__stdcall*)(unsigned long, Stick*);
    Read read = nullptr;

    static std::string line(int code, int key) { return "if IsKeyPressed " + std::to_string(code) + "\nlet iAll := iAll | " + std::to_string(key) + "\nendif\n"; }
    static Pad pad(int all) { return {(all & Left) != 0, (all & Right) != 0, (all & Up) != 0, (all & Down) != 0, (all & Punch) != 0, (all & Heavy) != 0, (all & Guard) != 0}; }

    int gamepad(unsigned long number) const {
        constexpr int DUp = 1, DDown = 2, DLeft = 4, DRight = 8, Shoulders = 0x100 | 0x200, A = 0x1000, B = 0x2000, X = 0x4000, Y = 0x8000, Tilted = 14000, Pulled = 60;
        Stick now{};
        if (!read || read(number, &now)) return 0;
        const auto when = [](bool is, int key) { return is ? key : 0; };
        return when(now.buttons & DLeft || now.x < -Tilted, Left) | when(now.buttons & DRight || now.x > Tilted, Right) | when(now.buttons & DUp || now.y > Tilted, Up) |
               when(now.buttons & DDown || now.y < -Tilted, Down) | when(now.buttons & (X | A), Punch) | when(now.buttons & (Y | B), Heavy) |
               when(now.buttons & Shoulders || now.left > Pulled || now.right > Pulled, Guard);
    }

public:
    void compile() {
        std::string text = "int iAll\nbegin function {}\n";
        const struct { int code, key; } all[] = {{30, Left}, {203, Left}, {32, Right}, {205, Right}, {17, Up}, {200, Up}, {31, Down}, {208, Down},      // A D W S and the arrows
                                                 {36, Punch}, {256, Punch}, {37, Heavy}, {257, Heavy}, {38, Guard}, {42, Guard}, {28, Punch}, {18, Punch}, {15, Guard}};       // J K L, the mouse and shift; enter, E and tab for the terminal
        for (const auto& [code, key] : all) text += line(code, key);
        keys = script::compile("keys", (text + "SetFunctionValue iAll\nend").c_str());
        for (const char* const file : {"xinput1_3.dll", "xinput1_4.dll"}) {
            const HMODULE library = LoadLibraryA(file);
            if (library) read = reinterpret_cast<Read>(reinterpret_cast<void*>(GetProcAddress(library, "XInputGetState")));
            if (read) break;
        }
    }
    Pad now() const { return pad(int(script::number(keys)) | gamepad(0)); }
    // Two people at one PC: with two gamepads each has one, and with only one of them the first plays at the keyboard.
    std::array<Pad, 2> ofTwo() const {
        Stick now{};
        const bool both = read && !read(0, &now) && !read(1, &now);
        const int keyboard = int(script::number(keys));
        return both ? std::array{pad(keyboard | gamepad(0)), pad(gamepad(1))} : std::array{pad(keyboard), pad(gamepad(0))};
    }
};

// Keys that a script presses for one of the two: a run, or some of them held for a while.
class Typed {
    static constexpr float Each = .05f;
    std::string run, holds;
    float left = 0;
    bool down = false;

    static void press(Pad& pad, char key, int side) {
        if (key == 'f') (side > 0 ? pad.right : pad.left) = true;
        else if (key == 'b') (side > 0 ? pad.left : pad.right) = true;
        else if (key == 'u') pad.up = true;
        else if (key == 'd') pad.down = true;
        else if (key == 'p') pad.punch = true;
        else if (key == 'h') pad.heavy = true;
        else if (key == 'g') pad.guard = true;
    }

public:
    void type(const std::string& keys) { run = keys, holds.clear(), left = 0, down = false; }
    void hold(const std::string& keys, float seconds) { holds = keys, run.clear(), left = seconds; }
    bool busy() const { return !run.empty() || !holds.empty(); }
    Pad now(int side, float passed) {
        Pad pad;
        left -= passed;
        if (!holds.empty()) {
            for (const char key : holds) press(pad, key, side);
            if (left <= 0) holds.clear();
        } else if (!run.empty()) {
            if (left <= 0) {
                if (down) run.erase(0, 1);
                down = !down;
                left = Each;
            }
            if (down && !run.empty()) press(pad, run[0], side);
        }
        return pad;
    }
};
}
