// What the player carries, asked of the game, and what can be done with it.
#pragma once
#include <algorithm>
#include <string>
#include <vector>
#include "../map-world/stage/script.hpp"

namespace pack {
enum Kind { Armour = 24, Book = 25, Misc = 31, Weapon = 40, Ammunition = 41, Key = 46, Aid = 47, Note = 49 };

struct Thing {
    Form* form;
    int count;
    bool worn;
    std::string name, model;
    bool operator==(const Thing& other) const { return form == other.form && count == other.count && worn == other.worn; }
};

class Contents {
    Script *many{}, *nth{}, *count{}, *worn{}, *playable{}, *name{}, *model{}, *use{}, *off{}, *drop{};

    // Clothes have one model on a body and another on the ground.
    static std::string onTheGround(Form* armour) {
        const char* const path = *reinterpret_cast<const char**>(reinterpret_cast<char*>(armour) + 0x70 + 0x4C + 4);
        return path ? path : "";
    }
    static bool isModel(const std::string& path) { return path.size() > 4 && !_stricmp(path.c_str() + path.size() - 4, ".nif"); }
    static int order(const Thing& t) { return t.form->type == Weapon ? 0 : t.form->type == Aid ? 1 : t.form->type == Ammunition ? 2 : t.form->type == Armour ? 4 : 3; }

public:
    void compile() {
        const auto asked = [](const char* what, const std::string& answer) { return script::compile(what, ("ref rItem\nbegin function {rItem}\nSetFunctionValue (" + answer + ")\nend").c_str()); };
        const auto done = [](const char* what, const std::string& line) { return script::compile(what, ("ref rItem\nbegin function {rItem}\n" + line + "\nend").c_str()); };
        many = script::scripts->expression("player.GetNumItems");
        nth = script::compile("nth", "int iNumber\nbegin function {iNumber}\nSetFunctionValue (player.GetInventoryObject iNumber)\nend");
        count = asked("count", "player.GetItemCount rItem"), worn = asked("worn", "player.GetEquipped rItem"), playable = asked("playable", "IsPlayable rItem");
        name = asked("name", "GetName rItem"), model = asked("model", "GetModelPath rItem");
        use = done("use", "player.EquipItem rItem 0 0"), off = done("take off", "player.UnequipItem rItem 0 0"), drop = done("drop", "player.Drop rItem 1");
    }
    std::vector<Thing> all() const {
        std::vector<Thing> things;
        for (int k = 0, n = int(script::number(many)); k < n; ++k) {
            Form* const form = script::form(nth, k);
            if (!form || form->type == Note || form->type == Key) continue;
            if (form->type == Armour && !script::number(playable, form)) continue;
            Thing one{form, int(script::number(count, form)), script::number(worn, form) != 0, script::text(name, form), form->type == Armour ? onTheGround(form) : script::text(model, form)};
            if (one.count > 0 && !one.name.empty() && isModel(one.model)) things.push_back(std::move(one));
        }
        std::stable_sort(things.begin(), things.end(), [](const Thing& a, const Thing& b) { return order(a) != order(b) ? order(a) < order(b) : a.name < b.name; });
        return things;
    }
    static std::string offer(const Thing& t) {
        switch (t.form->type) {
        case Weapon: return t.worn ? "Click: put away" : "Click: take in hand";
        case Armour: return t.worn ? "Click: take off" : "Click: put on";
        case Aid: return "Click: use";
        case Ammunition: return "Click: load";
        default: return "";
        }
    }
    void click(const Thing& t) const {
        if (offer(t).empty()) return;
        script::number(t.worn && t.form->type != Ammunition ? off : use, t.form);
    }
    void leave(const Thing& t) const { script::number(drop, t.form); }
};
}
