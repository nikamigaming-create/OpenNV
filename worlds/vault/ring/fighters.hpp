// The four who settle things in the Conflict Resolution Room, in the order of FIGHTERS in cast.py: how each fights, and what each has to say.
// The committee has been gone for years. Its loudspeaker has not, and these four still come in every day, because the notice says so.
#pragma once
#include "fight.hpp"

namespace ring {
struct Character {
    Person person;
    std::vector<const char*> sorry;                     // how this one apologises; % is the blow
    const char* enough;                                 // what this one cries when there have been too many apologies
};

inline const std::array<Character, 4>& characters() {
    static const std::array<Character, 4> all = {{
        // Took the committee's minutes for thirty years, and still does. Waits, notes the mistake, and corrects it.
        {{"Agnes Marrow", .62f, .72f, .20f, "Khan Trick", "fdp"},
         {"Item: the %. The secretary regrets it.", "Item: the %. Regretted. Noted.", "Item: a further %. So noted.", "The minutes also show a %. I am ashamed of the handwriting."},
         "Motion to stop! Motion to STOP! Seconded!"},
        // The vault's butcher. Slow, heavy, and gentle with anything that is still alive outside of working hours.
        {{"Deacon Ham", .60f, .45f, .28f, "Haymaker", "ddh"},
         {"Sorry about the %, friend.", "That % was meant for a brahmin.", "I didn't care for that % either.", "And the %. My hand slipped. It does that."},
         "All right! ALL RIGHT! I forgive the ham too!"},
        // Kept the boiler on level nine, where the ceiling is low. Fast, near the floor, and tired of being called little.
        {{"Wick", .80f, .30f, .18f, "Low kick", "dfp"},
         {"Sorry for the %. You were in the way.", "Fine. The % too.", "The %? You walked into it. Sorry.", "Sorry! The %! Happy?"},
         "Stop being nice! It's HORRIBLE!"},
        // Sold insurance in a sealed vault, and sold out. Is never rude, and never stops.
        {{"Mister Pleasant", .66f, .60f, .22f, "Ranger Takedown", "bfh"},
         {"My sincerest apologies for the %.", "The % was not covered. How embarrassing.", "May I say you took the % beautifully?", "Do forgive the %. It came with the policy."},
         "I'll sign! Whatever it is, I'LL SIGN!"},
    }};
    return all;
}
}
