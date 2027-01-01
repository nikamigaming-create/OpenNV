#pragma once
#include <cstdint>
#include <cstring>

// Which picture files can do without the smaller sizes that New Vegas makes for every picture that comes without them.
// The game makes them on its main thread: 20 ms for one picture of a loading screen, and a door shows four or five.
namespace pictures {
constexpr size_t Header = 128;             // a DDS file: "DDS ", its description, then the picture
constexpr uint32_t InterfaceLines = 960;   // the game lays its interface out for these and scales it to the screen

// Has the file only its full size?
inline bool single(const uint8_t* file, size_t size) {
    uint32_t sizes;
    if (size <= Header || std::memcmp(file, "DDS ", 4)) return false;
    std::memcpy(&sizes, file + 28, sizeof sizes);
    return sizes <= 1;
}

// A loading screen is shown at its own size or larger, as soon as the screen has the lines it was laid out for.
inline bool ofLoadingScreen(const char* path, uint32_t lines) {
    constexpr char Folder[] = "\\interface\\loading\\";
    if (lines < InterfaceLines) return false;
    for (; *path; ++path) if (!_strnicmp(path, Folder, sizeof Folder - 1)) return true;
    return false;
}
}
