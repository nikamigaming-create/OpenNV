using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

// The questions and commands about the player's own process: the quests' clocks, what they have taken, their level and their menus.
internal partial class RuntimeNativeOpeningStageDriver
{
    internal IFalloutScriptEngine? ScriptEngine { get; init; }

    // How much longer somebody keeps to what they are doing, where a script has said so.
    private readonly Dictionary<FalloutFormKey, double> _packageEnds = [];
    private void AdvancePackageEnds(double seconds)
    {
        if (_packageEnds.Count == 0) return;
        foreach (var (actor, left) in _packageEnds.ToArray())
            if (left > seconds) _packageEnds[actor] = left - seconds;
            else
            {
                _packageEnds.Remove(actor);
                EvaluateActorPackages(actor, true);
            }
    }

    internal double? AskScriptQuestion(string question, FalloutFormKey target, FalloutFormKey? form, double number)
    {
        var player = _pluginStack.RuntimeFormId(target) == 0x14;
        return question switch
        {
            "isimagespaceactive" => _imageSpaceState.Active.Any(active => active.Source.Form == form) ? 1 : 0,
            "getxpfornextlevel" => Math.Max(0, _vitals.State.NextLevelExperiencePoints - _vitals.State.ExperiencePoints),
            "hasmagiceffect" => player && _ingestibles.Holds(form!.Value, effect: true) || !player && _scripts.References!.ActorHolds(target, form!.Value, effect: true) || _deliveredEffects.Holds(target, form!.Value, effect: true) ? 1 : 0,
            "isspelltarget" => player && _ingestibles.Holds(form!.Value, effect: false) || !player && _scripts.References!.ActorHolds(target, form!.Value, effect: false) || _deliveredEffects.Holds(target, form!.Value, effect: false) ? 1 : 0,
            "getiscurrentweather" => _skyLighting?.ActiveWeather.Form == form ? 1 : 0,
            // Held back by a script (1), heard (2) or neither.
            "ismusicplaying" => _scriptMusic?.Held == true ? 1 : _scriptMusic?.Playing == true ? 2 : 0,
            "israining" => _skyLighting?.ActiveWeather.Rains == true ? 1 : 0,
            _ => null,
        };
    }

    internal bool DoScriptCommand(string operation, FalloutFormKey target, IReadOnlyList<FalloutFormKey> forms, IReadOnlyList<double> numbers)
    {
        var player = _pluginStack.RuntimeFormId(target) == 0x14;
        switch (operation)
        {
            case "setquestdelay":
                _scripts.SetDelay(forms[0], numbers[0]);
                return true;
            case "dispel":
                if (player) _ingestibles.Dispel(forms[0]);
                _deliveredEffects.Dispel(target, forms[0]);
                if (_scripts.References!.LastingSpells(target).Contains(forms[0])) _scripts.References.GrantSpell(target, forms[0], false);
                return true;
            case "dispelallspells":
                if (player) _ingestibles.Dispel(null);
                _deliveredEffects.Dispel(target, null);
                return true;
            // The chair's menu is the race menu with everything but the hair, or the face, left alone. Nothing here narrows it yet.
            case "showbarbermenu" or "showplasticsurgeonmenu":
                SynchronizeRaceSexEntry(sourceRequested: true, sourceCommand: "showracemenu");
                return true;
            case "showrepairmenu":
                OpenRepairServices(target);
                return true;
            case "showblackjackmenuparams" or "sbjmp":
                OpenCasinoGame("blackjack", forms[0], (int)numbers[0], (int)numbers[1], (int)numbers[2]);
                return true;
            case "showroulettemenuparams" or "srmp":
                OpenCasinoGame("roulette", forms[0], (int)numbers[0], (int)numbers[1], (int)numbers[2]);
                return true;
            case "showslotmachinemenuparams" or "sslmp":
                OpenCasinoGame("slots", forms[0], (int)numbers[0], (int)numbers[1], (int)numbers[2]);
                return true;
            case "setcasinowinningslevel":
                _scripts.CasinoWinnings.SetLevel(Casino(forms[0]), (int)numbers[0]);
                return true;
            // Only the player sees it.
            case "triggerhitshader":
                if (player) Look(HitLook);
                return true;
            case "modweaponhealthperc" or "setweaponhealthperc" when player:
                _inventory.SetEquippedWeaponHealthPercentage(_pluginStack, operation == "setweaponhealthperc" ? numbers[0] :
                    Math.Clamp(_inventory.EquippedWeaponHealthPercentage(_pluginStack) + numbers[0], 0, 100));
                return true;
            case "setmusicstate":
                if (numbers[0] is 0 or 1) _scriptMusic?.Hold(numbers[0] == 1); else _scriptMusic?.End();
                return true;
            case "castimmediate":
                try
                {
                    PrepareReceivedEffects(target, forms.Count > 1 ? forms[1] : target, _pluginStack.GetEffective(forms[0]).Signature == "ENCH"
                        ? FalloutIngestible.ReadWeaponEnchantment(_pluginStack, forms[0]) : FalloutIngestible.ReadActorEffect(_pluginStack, forms[0]))();
                }
                catch (NotSupportedException error)
                {
                    GD.PushWarning($"OPENNV_SCRIPT_EFFECT_UNBOUND target={target} effect={forms[0]} reason={error.Message}");
                }
                return true;
            case "castimmediateonself":
                try
                {
                    if (player) _ = _ingestibles.PrepareActorEffect(forms[0]).Commit();
                    else PrepareReceivedEffects(target, target, FalloutIngestible.ReadActorEffect(_pluginStack, forms[0]))();
                }
                catch (NotSupportedException error)
                {
                    // The effect itself is refused, and the rest of the script goes on.
                    GD.PushWarning($"OPENNV_SCRIPT_EFFECT_UNBOUND target={target} effect={forms[0]} reason={error.Message}");
                }
                return true;
            case "addspecialpoints" or "setspecialpoints":
                OpenSpecialBookMenu(checked((int)numbers[0]));
                return true;
            case "addtagskills":
                if (_tagSkillEntry is not null) return false;
                _tagMenuRequest = new(Math.Clamp(_tagSkills.Selection.Count + (int)numbers[0], 1, FalloutPlayerTagSkills.SlotCount), true);
                SynchronizeTagSkillEntry(sourceRequested: true);
                return true;
            case "setlevel":
                _experience.SetLevel(checked((int)numbers[0]));
                return true;
            case "resetxp":
                _experience.SetLevel(1);
                return true;
            case "killplayer":
                _vitals.Publish(Vitals with { HitPoints = 0 });
                return true;
            case "setpackduration":
                _packageEnds[target] = Math.Max(0, numbers[0]);
                return true;
            case "setweather" when _skyLighting is not null:
                _skyLighting.ForceWeather(forms[0], numbers.Count > 0 && numbers[0] != 0, atOnce: false);
                return true;
            case "pipboyradio":
                if (forms.Count == 1) Radio.SelectPipBoy(forms[0]);
                else if (numbers[0] == 0) _scripts.References!.PipBoyRadio.Off();
                else if (_scripts.References!.PipBoyRadio.LastStation is { } last) Radio.SelectPipBoy(last);
                return true;
            case "systemsave":
                RequestWorldSave();
                return true;
            default: return false;
        }
    }
}
