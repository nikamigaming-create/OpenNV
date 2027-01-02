// The kept light of one small patch of the world. Points add to the sums all
// through a picture, in any order. What is shown changes only in settle.comp,
// in between, so that red, green, blue and their number always belong together.
struct Cell { uint key, count, r, g, b, seen, shown, worth; };
layout(set=0, binding=10, std430) buffer Cells { Cell cell[]; };
const uint Total = 1 << 19;
const float Fine = 256.;
