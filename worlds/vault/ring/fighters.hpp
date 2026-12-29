// The four who settle things in the Conflict Resolution Room, in the order of FIGHTERS in cast.py: how each fights, and what each has to say.
// The committee has been gone for years. Its loudspeaker has not, and these four still come in every day, because the notice says so.
#pragma once
#include "fight.hpp"

namespace ring {
struct Character {
    const char* key;                                    // how the sounds call this one
    Act greets;                                         // what this one does when the announcer names them
    Person person;
    std::vector<const char*> sorry;                     // how this one apologises; % is the blow. The first two are spoken, the others only read
    const char* enough;                                 // what this one cries when there have been too many apologies
};

inline const std::array<Character, 4>& characters() {
    static const std::array<Character, 4> all = {{
        // Took the committee's minutes for thirty years, and still does. Waits, notes the mistake, and corrects it.
        {"agnes", Act::Slap, {"Agnes Marrow", .62f, .72f, .20f, "Khan Trick", "fdp", "dug", "bbg", 110, 9.4f,
          // The committee kept a Stealth Boy for leaving long meetings. She knows where.
          Move{"Point of Order", "dbp", Act::FromBehind, .91f, 1.32f, 1.68f, 80, 14, 34, Height::High, 14, false, false, 0, false, nullptr, Trick::Vanishes, .58f}},
         {"Item: the %. The secretary regrets it.", "Item: the %. Regretted. Noted.", "Item: a further %. So noted.", "The minutes also show a %. I am ashamed of the handwriting."},
         "Motion to stop! Motion to STOP! Seconded!"},
        // The vault's butcher. Slow, heavy, and gentle with anything that is still alive outside of working hours.
        {"deacon", Act::Cheers, {"Deacon Ham", .60f, .45f, .28f, "Haymaker", "ddh", "dug", "bbg", 82, 11.8f,
          // The gas bottle from the cold store, for fires. There has never been a fire in the cold store.
          Move{"Cold Cut", "dfp", Act::ColdBlast, .55f, 1.15f, 1.40f, 58, 4, 0, Height::High, 0, false, false, 0, false, nullptr, Trick::Sends, 0, 430, 1.5f}},
         {"Sorry about the %, friend.", "That % was meant for a brahmin.", "I didn't care for that % either.", "And the %. My hand slipped. It does that."},
         "All right! ALL RIGHT! I forgive the ham too!"},
        // Kept the boiler on level nine, where the ceiling is low. Fast, near the floor, and tired of being called little.
        {"wick", Act::Points, {"Wick", .76f, .28f, .20f, "Low kick", "dfp", "dug", "bbg", 110, 10.4f,
          // A pressure valve from level nine, on the belt. It has one setting.
          Move{"Full Steam", "bfh", Act::FullSteam, .78f, 1.35f, 1.65f, 70, 11, 90, Height::Middle, 270, true, true, 0, true, "FWOOSH", Trick::Rides, .30f}},
         {"Sorry for the %. You were in the way.", "Fine. The % too.", "The %? You walked into it. Sorry.", "Sorry! The %! Happy?"},
         "Stop being nice! It's HORRIBLE!"},
        // Sold insurance in a sealed vault, and sold out. Is never rude, and never stops.
        {"pleasant", Act::Heart, {"Mister Pleasant", .78f, .64f, .20f, "Ranger Takedown", "bfh", "dug", "bbg", 72, 12.8f,
          // Every sample case has a false bottom, and every policy has small print.
          Move{"Small Print", "dfp", Act::Shoots, .56f, 1.10f, 1.35f, 52, 14, 22, Height::High, 0, false, false, 0, false, nullptr, Trick::Sends, 0, 1900}},
         {"My sincerest apologies for the %.", "The % was not covered. How embarrassing.", "May I say you took the % beautifully?", "Do forgive the %. It came with the policy."},
         "I'll sign! Whatever it is, I'LL SIGN!"},
    }};
    return all;
}
}
