// rehearse <Ground.bin> <play> <out>: plays a story without the game and writes down who was where, ten times a second.
#include "play.hpp"
int main(int count, char** words) {
    if (count < 4) return 2;
    stage::Ground ground;
    if (!ground.read(words[1])) { puts("no ground"); return 1; }
    stage::War war(ground);
    stage::Play play(ground);
    if (!play.read(words[2], war)) { puts("no play"); return 1; }
    FILE* out = nullptr;
    if (fopen_s(&out, words[3], "w")) return 1;
    int most[stage::Picture::KindCount]{};
    for (int frame = 0; !play.over() && frame < 60 * 600; ++frame) {
        play.tick(1.f / 60, war);
        war.sounds.clear();
        int seen[stage::Picture::KindCount]{};
        const auto pictures = war.clouds.pictures();
        for (const auto& p : pictures) most[p.kind] = std::max(most[p.kind], ++seen[p.kind]);
        if (frame % 6) continue;
        const auto view = play.view();
        fprintf(out, "t %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.1f\n", play.time(), view.at.x, view.at.y, view.at.z, view.to.x, view.to.y, view.to.z, view.wide);
        for (const auto& p : war.people) fprintf(out, "p %d %d %.2f %.2f %.2f %.2f\n", war.armies[std::size_t(p.army)].side, int(p.doing), p.at.x, p.at.y, p.at.z, p.facing);
        for (const auto& t : play.scenery.things) if (t.seen) fprintf(out, "o %s %.4f %.2f %.2f %.2f %.3f\n", t.model.c_str(), t.size, t.at.x, t.at.y, t.at.z, t.facing);
        for (const auto& p : pictures) fprintf(out, "c %d %.2f %.2f %.2f %.2f\n", int(p.kind), p.at.x, p.at.y, p.at.z, p.width);
    }
    fclose(out);
    for (const auto& fault : play.faults) puts(fault.c_str());
    printf("left: side 1 %d, side 2 %d. Most pictures: fire %d smoke %d dust %d flash %d tracer %d\n", war.living(1), war.living(2), most[0], most[1], most[2], most[3], most[4]);
}
