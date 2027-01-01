#include "loading_pictures.hpp"
#include <cassert>

int main() {
    using namespace pictures;
    assert(ofLoadingScreen("textures\\interface\\loading\\loading_screen01.dds", 2160));
    assert(ofLoadingScreen("Data\\Textures\\Interface\\Loading\\TTW\\loading_desktop02.dds", 960));
    assert(!ofLoadingScreen("textures\\interface\\loading\\loading_screen01.dds", 720));
    assert(!ofLoadingScreen("Data\\Textures\\Interface\\Worldmap\\Wasteland_1024_no_map.dds", 2160));
    assert(!ofLoadingScreen("textures\\architecture\\loading\\dock.dds", 2160) && !ofLoadingScreen("", 2160));

    uint8_t file[Header + 8] = {'D', 'D', 'S', ' '};
    assert(single(file, sizeof file) && !single(file, Header));
    file[28] = 1;
    assert(single(file, sizeof file));
    file[28] = 11;
    assert(!single(file, sizeof file));
    file[28] = 0, file[0] = 'B';
    assert(!single(file, sizeof file));
}
