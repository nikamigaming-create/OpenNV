// All that a scene needs around a fight: the introduction before it, and the endings.
#pragma once
#include "board.hpp"
#include "fighters.hpp"
#include "people.hpp"
#include "puffs.hpp"
#include "view.hpp"
#include "voices.hpp"

namespace ring {
struct Stage { People& people; Board& board; Models& models; View& view; Words& words; Puffs& puffs; Voices& voices; };
}
