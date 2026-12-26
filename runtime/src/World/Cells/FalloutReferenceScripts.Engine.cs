using System.Globalization;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>What a running game answers and does for scripts beyond the state of the world: menus, bodies, weapons, the player's own process.</summary>
internal interface IFalloutScriptEngine
{
    /// <summary>Answers a question about somebody or something, or null where this game has no such question.</summary>
    double? Ask(string question, FalloutFormKey target, FalloutFormKey? form, double number);
    /// <summary>Carries out a command, or says false where this game has no such command.</summary>
    bool Do(string operation, FalloutFormKey target, IReadOnlyList<FalloutFormKey> forms, IReadOnlyList<double> numbers);
}

// The part of the script language that is about the state of the world: reputations, alarms, lasting effects, ownership, names,
// placing and turning things. What needs a body, a menu or the player's own process goes on to the running game.
internal sealed partial class FalloutReferenceScripts
{
    private sealed record EngineCall(FalloutFormKey Source, FalloutScriptBindings Bindings, Func<string, double> Number, Func<string, FalloutFormKey> Reference)
    {
        internal int Whole(string argument) => Number(argument) is var value && double.IsFinite(value) && value == Math.Truncate(value) && Math.Abs(value) <= int.MaxValue
            ? (int)value : throw new InvalidDataException("Script argument is not a whole number.");
        internal bool Flag(IReadOnlyList<string> arguments, int index, bool other = false) => arguments.Count > index ? Number(arguments[index]) != 0 : other;
    }

    private FalloutFormKey FormOf(string argument, Func<string, double> number, FalloutScriptBindings bindings)
    {
        if (bindings.TryForm(argument) is { } named) return named.FormKey;
        double value;
        try { value = number(argument); }
        // A few scripts name a form by the bare digits the editor shows for it.
        catch (Exception) when (argument.Length is >= 4 and <= 8 && uint.TryParse(argument, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out _))
        { value = uint.Parse(argument, NumberStyles.HexNumber, CultureInfo.InvariantCulture); }
        return value is > 0 and <= uint.MaxValue && value == Math.Truncate(value) ? records.RuntimeFormKey((uint)value) :
            throw new InvalidDataException($"Script argument {argument} names no form.");
    }

    /// <summary>What a script tells a blast it has placed. One that has gone out hears nothing.</summary>
    private void TellBlast(double blast, string operation, IReadOnlyList<string> arguments, FalloutFormKey source, Func<string, double> number)
    {
        if (operation == "setscale" && arguments.Count == 1) world.TransientExplosions.Change(blast, -1, number(arguments[0]));
        else if (operation == "setpos" && arguments.Count == 2) world.TransientExplosions.Change(blast, Axis(arguments[0]), number(arguments[1]));
        else Diverges(source, operation, "is told to a blast, which goes out by itself");
    }

    private static int Axis(string name) => name.Trim('"').ToUpperInvariant() switch
    { "X" => 0, "Y" => 1, "Z" => 2, _ => throw new InvalidDataException("Script axis is not X, Y or Z.") };

    private bool IsPlacedActor(FalloutFormKey reference) => records.RuntimeFormId(reference) == 0x14 || records.GetEffective(reference).Signature is "ACHR" or "ACRE";

    /// <summary>Carries out a command about the state of the world. False when it is none of these.</summary>
    private bool EngineCommand(string operation, FalloutFormKey target, IReadOnlyList<string> arguments, EngineCall call)
    {
        FalloutFormKey Form(int index) => FormOf(arguments[index], call.Number, call.Bindings);
        FalloutInventoryCommands Inventory() => host.Inventory ?? throw new NotSupportedException($"{operation} has no shared inventory owner.");
        switch (operation)
        {
            case "addreputation" or "removereputation" when arguments.Count == 3:
                if (call.Number(arguments[1]) is not (0 or 1))
                {
                    Diverges(call.Source, operation, "names a side that is neither fame nor infamy, and changes nothing");
                    return true;
                }
                world.StepReputation(Form(0), call.Number(arguments[1]), call.Number(arguments[2]), operation == "addreputation");
                return true;
            case "addreputationexact" or "removereputationexact" when arguments.Count == 3:
                world.MoveReputation(Form(0), call.Number(arguments[1]), call.Number(arguments[2]) * (operation == "addreputationexact" ? 1 : -1));
                return true;
            // One is eaten once. Whoever sleeps through it does not wake again.
            case "startcannibal" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.Eaten, target, 1);
                return true;
            case "startmistersandman" when arguments.Count == 1:
                _ = world.KillActor(target, call.Reference(arguments[0]), host.PlayerLevel?.Invoke() ?? 1, host.Globals);
                return true;
            case "stopcombat" when arguments.Count == 0:
                world.StopCombat(target);
                return true;
            case "sendassaultalarm" or "sendtrespassalarm" when arguments.Count <= 2:
                world.RaiseAlarm(target, arguments.Count == 0 ? records.RuntimeFormKey(0x14) : call.Reference(arguments[0]),
                    arguments.Count == 2 ? Form(1) : null, operation == "sendassaultalarm");
                return true;
            case "entertrigger" when arguments.Count == 1:
                var visitor = call.Reference(arguments[0]);
                _ = DispatchFrameCore(world.Get(target), [new("OnTriggerEnter", visitor), new("OnTrigger", TriggerReferences: new HashSet<FalloutFormKey> { visitor })], 0);
                return true;
            case "addspell" or "removespell" when arguments.Count == 1:
                world.GrantSpell(target, Form(0), operation == "addspell");
                return true;
            case "setpcenemyoffaction" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.PlayerEnemy, Form(0), call.Flag(arguments, 1) ? 1 : 0);
                return true;
            case "clearfactionplayerenemyflag" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.PlayerEnemy, Form(0), 0);
                return true;
            case "clearactorsfactionsplayerenemyflag" when arguments.Count == 0:
                foreach (var faction in world.ActorFactions(target).Keys.ToArray()) world.SetScriptFact(FalloutScriptFactKind.PlayerEnemy, faction, 0);
                return true;
            case "removefromallfactions" when arguments.Count == 0:
                world.LeaveAllFactions(target);
                return true;
            case "setactorfullname" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.ActorName, target, 0, Form(0));
                return true;
            case "setcellfullname" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.CellName, Form(0), 0, Form(1));
                return true;
            case "setcellimagespace" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.CellImageSpace, Form(0), 0, Form(1));
                return true;
            case "setcellownership" when arguments.Count is 1 or 2:
                world.SetScriptFact(FalloutScriptFactKind.CellOwner, Form(0), 0, arguments.Count == 2 ? Form(1) : records.RuntimeFormKey(7));
                return true;
            case "clearownership" when arguments.Count == 0:
                world.SetScriptFact(FalloutScriptFactKind.OwnerCleared, target, 1);
                return true;
            case "setmerchantcontainer" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.MerchantContainer, target, 0, call.Reference(arguments[0]));
                return true;
            case "setitemvalue" when arguments.Count == 1:
                world.SetItemValue(target, call.Number(arguments[0]));
                return true;
            case "moddisposition" when arguments.Count == 2:
                world.ModDisposition(target, call.Reference(arguments[0]), call.Number(arguments[1]));
                return true;
            case "setfactionreaction" when arguments.Count == 3:
                world.SetScriptFact(FalloutScriptFactKind.FactionReaction, Form(0), call.Number(arguments[2]), other: Form(1));
                return true;
            case "setzonerespawns" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.ZoneRespawns, Form(0), call.Flag(arguments, 1) ? 1 : 0);
                return true;
            case "resetinterior" when arguments.Count == 1:
                world.ResetWhenVisited(Form(0));
                return true;
            case "enablenavmesh" or "disablenavmesh" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.NavMeshClosed, Form(0), operation == "disablenavmesh" ? 1 : 0);
                return true;
            case "setactorsai" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.ActorStopped, target, call.Flag(arguments, 0) ? 0 : 1);
                return true;
            case "setforcesneak" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.ForceSneak, target, call.Flag(arguments, 0) ? 1 : 0);
                return true;
            case "setpccanusepowerarmor" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.PowerArmorTraining, records.RuntimeFormKey(0x14), call.Flag(arguments, 0) ? 1 : 0);
                return true;
            case "setangle" when arguments.Count == 2:
                world.SetAngle(target, Axis(arguments[0]), call.Number(arguments[1]));
                return true;
            case "placeleveledactoratme" when arguments.Count is 1 or 2:
                _ = PlaceLeveled(target, Form(0), arguments.Count == 2 ? call.Number(arguments[1]) : null);
                return true;
            case "additemhealthpercent" when arguments.Count is 3 or 4:
                var count = call.Whole(arguments[1]);
                if (count <= 0) return true;
                Inventory().Execute(new(FalloutInventoryCommandKind.Add, target, Item: Form(0), Count: count, Silent: call.Flag(arguments, 3),
                    Condition: (float)Share(call.Number(arguments[2]))));
                return true;
            case "removealltypeditems" when arguments.Count <= 5:
                Inventory().Execute(new(FalloutInventoryCommandKind.RemoveAll, target,
                    Destination: arguments.Count == 0 || arguments[0] == "0" ? null : call.Reference(arguments[0]),
                    RetainOwnership: call.Flag(arguments, 1), Silent: call.Flag(arguments, 2),
                    Only: TypedItems(arguments.Count > 3 ? call.Whole(arguments[3]) : -1, arguments.Count > 4 && arguments[4] != "0" ? Form(4) : null)));
                return true;
            // A note to the people who made the game, shown in their editor and never in play.
            case "showwarning" or "showwarn":
                Console.WriteLine($"OPENNV_SCRIPT_WARNING source={call.Source} text={string.Join(' ', arguments)}");
                return true;
            case "forceterminalback" or "dropme" or "dispelallspells" or "showbarbermenu" or "showplasticsurgeonmenu" or "systemsave" or "showrepairmenu" or "wakeuppc" when arguments.Count == 0:
                return Do([], operation == "dropme" ? [world.Get(target).Base] : []);
            // The casino, the least and the most that may be bet, and what must have been won there before.
            case "showblackjackmenuparams" or "sbjmp" or "showroulettemenuparams" or "srmp" or "showslotmachinemenuparams" or "sslmp" when arguments.Count == 4:
                return Do(arguments.Skip(1), [Form(0)]);
            case "setcasinowinningslevel" when arguments.Count == 2: return Do(arguments.Skip(1), [Form(0)]);
            case "openteammatecontainer" or "attachashpile" when arguments.Count <= 1: return Do(arguments);
            case "setpcsleephours" when arguments.Count == 1: return Do(arguments);
            case "setrumble" when arguments.Count == 3: return Do(arguments);
            case "modweaponhealthperc" or "setweaponhealthperc" when arguments.Count == 1: return Do(arguments);
            case "setquestdelay" or "drop" when arguments.Count == 2: return Do(arguments.Skip(1), [Form(0)]);
            case "dispel" or "fireweapon" when arguments.Count == 1: return Do([], [Form(0)]);
            case "pushactoraway" when arguments.Count == 2: return Do(arguments.Skip(1), [call.Reference(arguments[0])]);
            case "useweapon" when arguments.Count >= 4: return Do(arguments.Skip(3), [Form(0), call.Reference(arguments[1]), call.Reference(arguments[2])]);
            case "setcriticalstage" when arguments.Count == 1:
                return (host.Engine ?? throw new NotSupportedException("SetCriticalStage has no running game.")).Do(operation, target, [], [CriticalStage(arguments[0])]);
            // Moves something round one of its axes, by so many degrees.
            case "rotate" when arguments.Count == 2:
                world.SetAngle(target, Axis(arguments[0]), world.Angle(target, Axis(arguments[0]), Conditions.PlayerPlacement?.Invoke(), Conditions.UnitsToMetres()) +
                    call.Number(arguments[1]));
                return true;
            case "showtutorialmenu" when arguments.Count == 1:
                host.Apply(new(FalloutReferenceEffectKind.Message, call.Source, Form(0)));
                return true;
            case "resurrectactor" when arguments.Count <= 1:
                if (world.Resurrect(target)) _ = host.Engine?.Do(operation, target, [], []);
                return true;
            case "damageobject" when arguments.Count == 1:
                // The blow that a function is just being told of has already done its damage to the thing.
                if (world.BlowInHand == target) return true;
                if (host.Engine?.Do(operation, target, [], [call.Number(arguments[0])]) != true) world.DamageObject(target, (float)call.Number(arguments[0]));
                return true;
            case "cleardestruction" when arguments.Count == 0:
                world.ClearDestruction(target);
                _ = host.Engine?.Do("redraw", target, [], []);
                return true;
            case "setdisposition" when arguments.Count == 2:
                var liked = call.Reference(arguments[0]);
                world.ModDisposition(target, liked, call.Number(arguments[1]) - world.Disposition(target, liked));
                return true;
            case "forceflee" when arguments.Count <= 2:
                world.SetScriptFact(FalloutScriptFactKind.ForceFlee, target, 1);
                if (!world.IsDead(target) && world.IsEnabled(target) && world.Get(target).Engagement is null) world.StartCombat(target, records.RuntimeFormKey(0x14));
                return true;
            case "setcellpublicflag" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.CellPublic, Form(0), call.Flag(arguments, 1) ? 1 : 0);
                return true;
            case "removerecurringfromchallenge" when arguments.Count == 1:
                (host.Challenges ?? throw new NotSupportedException("RemoveRecurringFromChallenge has no challenge owner.")).StopRecurring(Form(0));
                return true;
            case "showallmapmarkers" when arguments.Count <= 3:
                foreach (var marker in records.EffectiveRecords("REFR").Where(record => record.ReadSubrecords().Any(field => field.Signature == "XMRK")))
                    world.ShowMap(marker.FormKey, call.Flag(arguments, 1));
                return true;
            case "modpcmiscstat" when arguments.Count == 2:
                for (var left = call.Whole(arguments[1]); left > 0; left--)
                    (host.CountStatistic ?? throw new NotSupportedException("ModPCMiscStat has no statistics owner."))(StringArgument(arguments[0]));
                return true;
            case "castimmediateonself" when arguments.Count == 1: return Do([], [Form(0)]);
            case "playmagicshadervisuals" or "triggerhitshader" when arguments.Count <= 2:
                return operation == "triggerhitshader" ? Do(arguments) : Do(arguments.Skip(1), [Form(0)]);
            case "stopmagicshadervisuals" when arguments.Count == 1: return Do([], [Form(0)]);
            case "setactoralpha" or "setpackduration" when arguments.Count == 1: return Do(arguments);
            case "setweather" when arguments.Count is 1 or 2: return Do(arguments.Skip(1), [Form(0)]);
            case "setglobaltimemultiplier" when arguments.Count is 1 or 2: return Do(arguments);
            case "pipboyradio" when arguments.Count == 1: return Do(arguments);
            case "pipboyradio" when arguments.Count == 2 && arguments[0].Equals("tune", StringComparison.OrdinalIgnoreCase): return Do([], [call.Reference(arguments[1])]);
            case "triggerscreensplatter" or "setscreensplatterfade":
                Diverges(call.Source, operation, "draws no blood on the screen yet");
                return true;
            case "exitgame" when arguments.Count == 0: return Do([]);
            case "setscale" when arguments.Count == 1:
                world.SetScriptFact(FalloutScriptFactKind.Scale, target, Math.Clamp(call.Number(arguments[0]), .01, 10));
                _ = host.Engine?.Do(operation, target, [], [call.Number(arguments[0])]);
                return true;
            case "disableallmines" when arguments.Count == 0:
                foreach (var mine in records.EffectiveRecords("PGRE")) if (world.IsResident(mine.FormKey) && world.IsEnabled(mine.FormKey)) world.SetEnabled(mine.FormKey, false);
                return true;
            case "addspecialpoints" or "setspecialpoints" when arguments.Count == 1: return Do(arguments);
            case "addtagskills" when arguments.Count == 1: return Do(arguments);
            case "setlevel" when arguments.Count is >= 1 and <= 4: return Do(arguments.Take(1));
            case "resetxp" when arguments.Count == 0: return Do([]);
            case "wakeuppc" when arguments.Count == 0: return Do([]);
            case "setpcsleephours" when arguments.Count == 1: return Do(arguments);
            case "resetquest" when arguments.Count == 1:
                quests.Reset(Form(0));
                return true;
            case "setsecuritronexpression" when arguments.Count == 3:
                world.SetScriptFact(FalloutScriptFactKind.SecuritronFace, Form(0),
                    RuntimeNativeReferencePresentation.SecuritronFace(StringArgument(arguments[1]), StringArgument(arguments[2])));
                return Do([], [Form(0)]);
            case "setvatstarget" when arguments.Count <= 1:
                if (target == records.RuntimeFormKey(0x14)) throw new InvalidDataException("The player cannot be aimed at.");
                world.SetScriptFact(FalloutScriptFactKind.VatsTarget, target, call.Flag(arguments, 0, other: true) ? 1 : 0);
                return true;
            case "pickidle" when arguments.Count == 0:
                (world.Get(target).AmbientIdle ??= new()).Hurry();
                return true;
            case "fadesfx" when arguments.Count == 1: return Do(arguments);
            case "triggerlodapocalypse" when arguments.Count == 0:
                world.SetScriptFact(FalloutScriptFactKind.DistantLandInRuins, records.RuntimeFormKey(0x14), 1);
                return true;
            case "remapwatertype" when arguments.Count == 2:
                world.SetScriptFact(FalloutScriptFactKind.WaterChanged, Form(0), 0, Form(1));
                _ = host.Engine?.Do(operation, target, [], []);
                return true;
            // Only somebody who follows by just this package at this moment can be told to wait.
            case "wait" when arguments.Count == 1:
                if (CurrentPackageOf(target) == Form(0) && FalloutPackageData.Read(records.GetEffective(Form(0))).Procedure is
                    FalloutReferenceWorld.FollowProcedure or FalloutReferenceWorld.AccompanyProcedure)
                    world.SetScriptFact(FalloutScriptFactKind.ToldToWait, target, 0, Form(0));
                return true;
            case "stopwaiting" when arguments.Count == 1:
                if (world.ToldToWait(target, Form(0))) world.ForgetScriptFact(FalloutScriptFactKind.ToldToWait, target);
                return true;
            // Advice to the original engine about what to load early or spend less on. Here everything in reach is always loaded and seen.
            case "setsceneiscomplex" or "preloadmagiceffect" or "trapupdate" or "enableloadingmenu" or "setallvisible" or "setallreachable" or
                "purgecellbuffers" or "reset3dstate" or "setnoavoidance" or "setminimaluse" or "setlastextdooractivated":
                return true;
            default: return false;
        }

        bool Do(IEnumerable<string> numbers, IReadOnlyList<FalloutFormKey>? forms = null) => (host.Engine ??
            throw new NotSupportedException($"{operation} has no running game to carry it out.")).Do(operation, target, forms ?? [], numbers.Select(call.Number).ToArray());
    }

    private uint PlaceLeveled(FalloutFormKey at, FalloutFormKey form, double? difficulty) => world.PlaceLeveledActor(form,
        world.SpatialPlacement(at, Conditions.PlayerPlacement?.Invoke(), Conditions.UnitsToMetres()), difficulty);

    // RemoveAllTypedItems names a kind of form by its number, and may spare whatever is on a list.
    private Func<FalloutPluginRecord, bool> TypedItems(int type, FalloutFormKey? spared)
    {
        var signature = type switch
        {
            -1 or 0 => null,
            24 => "ARMO",
            25 => "BOOK",
            26 => "CLOT",
            29 => "INGR",
            30 => "LIGH",
            31 => "MISC",
            40 => "WEAP",
            41 => "AMMO",
            46 => "KEYM",
            47 => "ALCH",
            49 => "NOTE",
            103 => "IMOD",
            115 => "CCRD",
            116 => "CMNY",
            // Things that nobody can carry: there is nothing to take away.
            > 0 when TypeSignature(type) is { } other => other,
            _ => throw new NotSupportedException($"RemoveAllTypedItems names form type {type}, which is no kind of item."),
        };
        var kept = spared is not { } list ? [] : records.GetEffective(list).Signature == "FLST"
            ? FalloutFormList.Entries(records, list, world.FormLists).OfType<FalloutFormKey>().ToHashSet() : new HashSet<FalloutFormKey> { list };
        return item => (signature is null || item.Signature == signature) && !kept.Contains(item.FormKey);
    }

    /// <summary>Answers a question about the state of the world, or null when it is none of these.</summary>
    private FalloutScriptFunction? EngineFunction(string operation, Func<FalloutFormKey> target, FalloutScriptBindings bindings)
    {
        const FalloutScriptArgumentKind Value = FalloutScriptArgumentKind.Value, Number = FalloutScriptArgumentKind.Number,
            Maybe = FalloutScriptArgumentKind.OptionalNumber, Name = FalloutScriptArgumentKind.Identifier;
        FalloutFormKey Key(FalloutScriptArgument argument) => argument.Value.Kind == FalloutScriptValueKind.Number
            ? records.RuntimeFormKey((uint)argument.Number) : argument.Value.FormKey(records);
        FalloutScriptFunction Asks(FalloutScriptArgumentKind[] kinds, Func<IReadOnlyList<FalloutScriptArgument>, double> answer) => new(kinds, answer) { ReadOnly = true };
        double Ask(FalloutFormKey about, FalloutFormKey? form = null, double number = 0) => (host.Engine ??
            throw new NotSupportedException($"{operation} has no running game to answer it.")).Ask(operation, about, form, number) ??
            throw new NotSupportedException($"{operation} has no owner in this game.");
        // The second argument asks for the angle that has this value, not for the value of this angle.
        FalloutScriptFunction Turn(Func<double, double> forward, Func<double, double> back) => Asks([Number, Maybe], arguments =>
        {
            var result = arguments.Count > 1 && arguments[1].Number != 0 ? back(arguments[0].Number) * 180 / Math.PI : forward(arguments[0].Number * Math.PI / 180);
            return double.IsFinite(result) ? result : 0;
        });
        var player = records.RuntimeFormKey(0x14);
        return operation switch
        {
            "getreputationthreshold" => Asks([Value, Maybe], arguments => world.ReputationStanding(Key(arguments[0]), arguments.Count > 1 ? arguments[1].Number : 0)),
            "iskiller" => Asks([Value], arguments => records.RuntimeFormId(target()) != 0x14 && world.Get(target()).Injury?.Killer == Key(arguments[0]) ? 1 : 0),
            "getkillingblowlimb" or "getfriendhit" or "getshouldattack" or "getanimaction" or "isidleplaying" or "isincriticalstage" => operation switch
            {
                "getshouldattack" => Asks([Value], arguments => IsPlacedActor(target()) && target() != player && !world.IsDead(target()) &&
                    world.WouldAttack(target(), Key(arguments[0])) ? 100 : 0),
                "isincriticalstage" => Asks([Name], arguments => Ask(target(), number: CriticalStage(arguments[0].Identifier!))),
                _ => Asks([], _ => Ask(target())),
            },
            "getlineofsight" => Asks([Value], arguments => Ask(target(), Key(arguments[0]))),
            "getiscurrentweather" => Asks([Value], arguments => Ask(player, Key(arguments[0]))),
            "ispc1stperson" => Asks([], _ => Ask(player)),
            // What the player is doing just now.
            "isplayeractionactive" => Asks([Number], arguments => Ask(player, null, arguments[0].Number)),
            // The setting that a few owners of the first release could make for themselves.
            "isalwayshardcore" => Asks([], _ => 0),
            "isdlcinstalled" => Asks([FalloutScriptArgumentKind.String], arguments => records.Plugins.Any(plugin =>
                Path.GetFileNameWithoutExtension(plugin.Plugin.Path).Equals(arguments[0].Text.Replace(" ", ""), StringComparison.OrdinalIgnoreCase)) ? 1 : 0),
            "islimbgone" => Asks([Number], arguments => world.Get(target()).Injury?.SeveredParts?.Contains((byte)arguments[0].Number) == true ? 1 : 0),
            "getfactionrelation" => Asks([Value], arguments => world.ActorRelation(target(), Key(arguments[0]))),
            "getactorfactionplayerenemy" => Asks([], _ => world.ActorFactions(target()).Any(faction => faction.Value >= 0 && world.PlayerEnemy(faction.Key)) ? 1 : 0),
            "getdayofweek" => Asks([], _ => (host.GameTime ?? throw new NotSupportedException("GetDayOfWeek has no game clock.")).ScheduleTime().Weekday),
            "isplayerinregion" => Asks([Value], arguments => world.IsInRegion(player, Key(arguments[0]), Conditions.PlayerPlacement?.Invoke(), Conditions.UnitsToMetres()) ? 1 : 0),
            "getchallengecompleted" => Asks([Value], arguments => (host.Challenges ?? throw new NotSupportedException("GetChallengeCompleted has no challenge owner."))
                .Completed(Key(arguments[0])) ? 1 : 0),
            "hasloaded3d" => Asks([], _ => target() == player || world.IsResident(target()) && world.IsEnabled(target()) ? 1 : 0),
            "isactor" => Asks([], _ => IsPlacedActor(target()) ? 1 : 0),
            "getparentref" => FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                target() != player && FalloutReferenceEnableParent.Read(records.GetEffective(target())) is { } parent ? records.RuntimeFormId(parent.Reference) : 0), readOnly: true),
            "getlevel" => Asks([], _ => target() == player ? (host.PlayerLevel ?? throw new NotSupportedException("GetLevel has no player level."))() : world.ActorLevel(target())),
            "getscale" => Asks([], _ => target() == player ? Ask(player) : FalloutCellSceneReader.ReadReferenceScale(records.GetEffective(target()))),
            "getangle" => Asks([Name], arguments => world.Angle(target(), Axis(arguments[0].Identifier!), Conditions.PlayerPlacement?.Invoke(), Conditions.UnitsToMetres())),
            "getdisposition" => Asks([Value], arguments => world.Disposition(target(), Key(arguments[0]))),
            "isowner" => Asks([Value], arguments => world.Ownership(target()).Owner == Key(arguments[0]) ? 1 : 0),
            "getforcesneak" => Asks([], _ => world.ScriptFact(FalloutScriptFactKind.ForceSneak, target()) is { Number: not 0 } ? 1 : 0),
            "hasbeeneaten" => Asks([], _ => world.ScriptFact(FalloutScriptFactKind.Eaten, target()) is not null ||
                world.ScriptFact(FalloutScriptFactKind.NotEdible, target()) is { Number: not 0 } ? 1 : 0),
            "hasmagiceffect" => Asks([Value], arguments => world.HasMagicEffect(target(), Key(arguments[0])) || host.Engine?.Ask(operation, target(), Key(arguments[0]), 0) > 0 ? 1 : 0),
            "isspelltarget" => Asks([Value], arguments => IsPlacedActor(target()) && world.LastingSpells(target()).Contains(Key(arguments[0])) ||
                host.Engine?.Ask(operation, target(), Key(arguments[0]), 0) > 0 ? 1 : 0),
            "placeleveledactoratme" => FalloutScriptFunction.Typed([Value, Maybe], arguments =>
                FalloutScriptValue.Form(PlaceLeveled(target(), Key(arguments[0]), arguments.Count > 1 ? arguments[1].Number : null))),
            "getcontainerinventorycount" => Asks([], _ => (host.Inventory ?? throw new NotSupportedException("Container count has no shared inventory owner.")).Total(target())),
            "sqrt" => Asks([Number], arguments => arguments[0].Number >= 0 ? Math.Sqrt(arguments[0].Number) : throw new InvalidDataException("Sqrt of a negative number.")),
            "sin" => Turn(Math.Sin, Math.Asin),
            "cos" => Turn(Math.Cos, Math.Acos),
            "tan" => Turn(Math.Tan, Math.Atan),
            // An effect's own clock: the seconds its script has run for.
            "scripteffectelapsedseconds" => Asks([], _ => _effectElapsed),
            // These two are settings of the player's own machine; the game here always shows everything.
            "isgoredisabled" => Asks([], _ => 0),
            "getpcisrace" => Asks([Value], arguments => world.ActorRace(player) == Key(arguments[0]) ? 1 : 0),
            "isimagespaceactive" or "getcasinowinningslevel" => Asks([Value], arguments => Ask(player, Key(arguments[0]))),
            "getxpfornextlevel" or "ispcsleeping" or "getpcsleephours" or "isplayermovingintonewspace" or "israining" or "getlastplayeraction" => Asks([], _ => Ask(player)),
            "isplayergrabbedref" => Asks([Maybe], arguments => Ask(arguments.Count == 0 ? target() : Key(arguments[0]))),
            "getislockbroken" => Asks([], _ => Ask(target())),
            "getplayercontrolsdisabled" => Asks([Maybe, Maybe, Maybe, Maybe, Maybe, Maybe, Maybe], arguments =>
            {
                // Which of moving, Pip-Boy, fighting, looking, looking over the shoulder, talking and sneaking are asked about.
                var asked = 0;
                for (var index = 0; index < arguments.Count; index++) if (arguments[index].Number != 0) asked |= 1 << index;
                return Ask(player, number: arguments.Count == 0 ? 1 : asked);
            }),
            _ => Answer(operation, target, Key),
        };
    }

    internal static int CriticalStage(string name) => name.Trim('"').ToLowerInvariant() switch
    {
        "none" or "0" => 0,
        "goostart" or "1" => 1,
        "gooend" or "2" => 2,
        "disintegratestart" or "3" => 3,
        "disintegrateend" or "4" => 4,
        _ => throw new InvalidDataException($"{name} is no stage of a critical death."),
    };
}
