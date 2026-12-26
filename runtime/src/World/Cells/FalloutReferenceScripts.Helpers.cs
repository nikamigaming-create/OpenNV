using System.Buffers.Binary;
using System.Globalization;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

// Commands that no game came with. Players' own extensions of the script language brought them, and the big combined campaigns are
// written with them. What is said here follows their public descriptions; what this game has no counterpart for says so in the log.
internal sealed partial class FalloutReferenceScripts
{
    private sealed record HelperCall(FalloutFormKey Source, FalloutScriptBindings Bindings, FalloutScriptValue? Caller, Func<string, double> Read);

    // The extensions a script may ask for before it uses their commands, with the version whose commands are answered here.
    private static readonly Dictionary<string, double> Extensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ["NVSE"] = 6,
        ["JIP NVSE Plugin"] = 57.3,
        ["JIP LN NVSE Plugin"] = 57.3,
        ["jip_nvse"] = 57.3,
        ["JohnnyGuitarNVSE"] = 528,
        ["JohnnyGuitar"] = 528,
        ["lStewieAl's Tweaks"] = 1000,
        ["nvse_stewie_tweaks"] = 1000,
        ["ShowOffNVSE Plugin"] = 180,
        ["ShowOffNVSE"] = 180,
        ["ttw_nvse"] = 3.33,
    };

    private static readonly HashSet<string> HelperWords = new(StringComparer.OrdinalIgnoreCase)
    {
        // Blows and shots.
        "GetHitAttacker", "GetHitWeapon", "GetHitProjectile", "GetProjectileRefSource", "GetProjectileRefImpactRef", "CastImmediate", "PushObject", "IsSpellTargetAlt",
        // Asking to be told.
        "SetEventHandler", "RemoveEventHandler", "SetOnMenuOpenEventHandler", "SetOnMenuCloseEventHandler", "SetOnCraftingEventHandler", "SetOnLocationDiscoverEventHandler",
        "SetOnProjectileImpactEventHandler", "SetOnUseAidItemEventHandler",
        // Counters and switches.
        "ModExtraMiscStat", "InitExtraMiscStat", "GetExtraMiscStat", "GetOptionalPatch", "SetOptionalPatch", "ToggleHardcoreTracking", "ToggleCraftingMessages", "SetTerminalUIModel",
        "ToggleItemUnique", "InitRockItLauncher", "MarkActivatorAshPile", "AlwaysShowActorSubtitles",
        // Records and what they say.
        "IsFormValid", "IsReference", "GetFormFromMod", "GetType", "GetBaseObject", "GetBaseForm", "GetHealth", "GetWeaponType", "IsPowerArmor", "GetDestructionDataNumStages", "GetPerkFlag",
        "GetWeaponItemMod", "GetWeaponItemModEffect", "GetWeaponItemModValue1", "GetLoadedTypeArray", "ListGetFormIndex", "ListAddForm", "LogicalAnd", "LogicalOr",
        "SetName", "SetObjectEffect", "SetExplosionTraitForm", "SetPackageTargetReference",
        // People and things in the world.
        "ActorHasBaseFlag", "GetCreatureType", "IsOwned", "GetTeammates", "GetPerkRank", "GetPlayerPerks", "GetAVMod", "SetSpeedMult", "AddSpellNS", "GetAshPileSource", "AttachAshPileEx",
        "GetDistance2D", "GetDistance3D", "GetParentCell", "GetParentWorldspace", "MoveToEditorPosition", "GetWaterImmersionPerc", "IsInWater", "DonnerReedKuruParty", "GetCombatDisabled",
        "SetCombatDisabled", "SetInteractionDisabled", "GetCellImageSpace", "EnableNavmeshAlt", "DisableNavmeshAlt", "GetQuestFailed", "HasEffectShader", "StopIdle", "Update3D", "IsAnimPlayingEx", "GetActionRef",
        // Things that are carried.
        "AddItemAlt", "EquipItemAlt", "UnequipItemAlt", "GetEquippedItemRef", "GetFirstRefForItem", "GetItemRefCurrentHealth", "GetEquippedCurrentHealth", "GetEquippedWeaponModFlags",
        "GetCurrentAmmo", "GetCalculatedWeaponDamage", "IsEquipped", "UnequipMe", "EquipMe", "RemoveMeIRAlt",
        // The program itself.
        "Print", "PrintC", "ScriptWait", "GetIsLAA", "IsDLLLoaded", "IsPluginInstalled", "GetPluginVersion", "GetNVSEVersion", "GetNVSERevision", "GetNVSEBeta", "TTW_GetPlugins",
        "TogglePipboyLight", "IsSoundPlaying", "IsMusicPlaying", "SetMusicState", "ShowSleepWaitMenu",
    };

    /// <summary>Whether a script's word, with or without somebody before the dot, is one of the commands here.</summary>
    internal static bool IsHelper(string name) => HelperWords.Contains(name[(name.LastIndexOf('.') + 1)..]);

    // A thing that is carried has no place in the world, so scripts name it by what it is. Whose it was when they last asked is kept here.
    private readonly Dictionary<FalloutFormKey, FalloutFormKey> _carriers = [];

    // How far apart two things are that share no place. More than any script compares with.
    private const double Unreachable = 1e9;
    // How tall somebody stands, by which the games say how deep in the water they are.
    private const float BodyHeight = 128;

    private static float Share(double condition) => (float)Math.Clamp(condition > 1 ? condition / 100 : condition, 0, 1);

    /// <summary>Carries out what does not read like an ordinary command. Everything else is worked out as a question whose answer nobody waits for.</summary>
    private bool HelperCommand(string command, string operation, IReadOnlyList<string> arguments, FalloutFormKey source, FalloutScriptBindings bindings,
        FalloutScriptValueContext values, Func<string, FalloutScriptFunction?> function, Func<string, string, FalloutScriptFunction> userFunction)
    {
        switch (operation)
        {
            case "print":
                Say(FalloutNvseNumericExpression.EvaluateValue(arguments, values, function, userFunction));
                return true;
            case "printc":
                var given = new List<FalloutScriptValue>();
                for (var at = 0; at < arguments.Count;)
                {
                    var (value, count) = FalloutNvseNumericExpression.ReadOperand(arguments, values, function, userFunction, at);
                    given.Add(value());
                    at += count;
                }
                if (given.Count != 0) Say(Filled(given[0].Stringize(values.FormName), given.Skip(1)));
                return true;
            case "seteventhandler" or "removeeventhandler":
                if (arguments.Count < 2) throw new InvalidDataException("An event handler needs an occasion and a function.");
                var occasion = StringArgument(arguments[0]);
                FalloutFormKey? first = null, second = null;
                for (var index = 2; index < arguments.Count; index += 3)
                {
                    if (index + 2 >= arguments.Count || arguments[index + 1] != "::") throw new InvalidDataException("An event filter is not a name, two colons and a form.");
                    var filter = FormOf(arguments[index + 2], name => values.Read(name).Number, bindings);
                    switch (arguments[index].Trim('"').ToLowerInvariant())
                    {
                        case "first" or "1":
                            first = filter;
                            break;
                        case "second" or "2":
                            second = filter;
                            break;
                        default: throw new InvalidDataException($"{arguments[index]} is no event filter.");
                    }
                }
                if (FalloutScriptHandlers.Named(occasion) is not { } known)
                {
                    Diverges(source, operation + ":" + occasion, "names an occasion that this game does not tell of");
                    return true;
                }
                // Whoever comes to have a thing is seen for the player alone.
                if (known == FalloutScriptOccasion.Add && second != records.RuntimeFormKey(0x14))
                    Diverges(source, operation + ":" + occasion, "is told of the player's things and of nobody else's");
                Handlers().Set(records, known, bindings.Form(arguments[1]).FormKey, operation == "seteventhandler", first, second);
                return true;
            default:
                _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values, function, userFunction);
                return true;
        }

        void Say(FalloutScriptValue what) => Console.WriteLine($"OPENNV_SCRIPT_PRINT source={source} text={what.Stringize(values.FormName)}");
        string Filled(string text, IEnumerable<FalloutScriptValue> filling)
        {
            var rest = new Queue<FalloutScriptValue>(filling);
            var written = new StringBuilder();
            for (var at = 0; at < text.Length; at++)
            {
                if (text[at] != '%' || at + 1 == text.Length)
                {
                    written.Append(text[at]);
                    continue;
                }
                var end = at + 1;
                while (end < text.Length && (char.IsAsciiDigit(text[end]) || text[end] == '.')) ++end;
                if (end == text.Length || !"%ingxfazrpq".Contains(char.ToLowerInvariant(text[end])))
                {
                    written.Append(text[at]);
                    continue;
                }
                var kind = char.ToLowerInvariant(text[end]);
                var places = text[(at + 1)..end];
                at = end;
                if (kind == '%')
                {
                    written.Append('%');
                    continue;
                }
                if (kind is 'r' or 'q')
                {
                    written.Append(kind == 'r' ? '\n' : '"');
                    continue;
                }
                if (!rest.TryDequeue(out var value)) continue;
                written.Append(kind switch
                {
                    'n' => value.Number == 0 ? "" : FalloutRecordDisplayName.Read(records.GetEffective(Basis(records.RuntimeFormKey((uint)value.Number)))),
                    'i' or 'x' => ((long)value.Number).ToString(kind == 'i' && value.Kind == FalloutScriptValueKind.Form || kind == 'x' ? "X8" : "D", CultureInfo.InvariantCulture),
                    'f' or 'g' when value.Kind == FalloutScriptValueKind.Number => value.Number.ToString(places.StartsWith('.') && int.TryParse(places.AsSpan(1), out var digits) ? "F" + Math.Min(digits, 9) : "G", CultureInfo.InvariantCulture),
                    _ => value.Stringize(values.FormName),
                });
            }
            return written.ToString();
        }
    }

    private FalloutScriptHandlers Handlers() => (host.Events ?? throw new NotSupportedException("An event handler has no process owner.")).Handlers;

    // What something in the world is made from; anything else is what it is.
    private FalloutFormKey Basis(FalloutFormKey form) => records.RuntimeFormId(form) == 0x14 ? records.RuntimeFormKey(7) :
        world.ImpactInHand is { } shot && shot.Marker == form ? shot.Projectile :
        records.GetEffective(form).Signature is "REFR" or "ACHR" or "ACRE" or "PGRE" or "PMIS" ? world.Get(form).Base : form;

    // The full life of a weapon or a piece of armour, or of a thing that can be broken.
    private double FullHealth(FalloutFormKey form)
    {
        var record = records.GetEffective(form);
        return record.Signature is "WEAP" or "ARMO" ? BinaryPrimitives.ReadInt32LittleEndian(record.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span[4..]) :
            FalloutDestructible.Read(records, form)?.Health ?? 0;
    }

    private static byte[] FormBytes(uint raw)
    {
        var bytes = new byte[4];
        BinaryPrimitives.WriteUInt32LittleEndian(bytes, raw);
        return bytes;
    }

    private FalloutScriptFunction? HelperFunction(string name, string operation, HelperCall call, Func<FalloutScriptFunction?> original)
    {
        const FalloutScriptArgumentKind Value = FalloutScriptArgumentKind.Value, Number = FalloutScriptArgumentKind.Number, Text = FalloutScriptArgumentKind.SourceString,
            MaybeValue = FalloutScriptArgumentKind.OptionalValue, Maybe = FalloutScriptArgumentKind.OptionalNumber, Name = FalloutScriptArgumentKind.Identifier;
        var dot = name.LastIndexOf('.');
        var player = records.RuntimeFormKey(0x14);
        // A variable of that name is the script's own word.
        if (dot < 0 && call.Caller is null && call.Bindings.HasVariable(name)) return null;

        FalloutScriptFunction Asks(FalloutScriptArgumentKind[] kinds, Func<IReadOnlyList<FalloutScriptArgument>, double> answer) => new(kinds, answer) { ReadOnly = true };
        FalloutScriptFunction Finds(FalloutScriptArgumentKind[] kinds, Func<IReadOnlyList<FalloutScriptArgument>, FalloutFormKey?> answer) =>
            FalloutScriptFunction.Typed(kinds, arguments => FalloutScriptValue.Form(answer(arguments) is { } form ? records.RuntimeFormId(form) : 0), readOnly: true);
        FalloutScriptFunction Does(FalloutScriptArgumentKind[] kinds, Action<IReadOnlyList<FalloutScriptArgument>> deed) => new(kinds, arguments =>
        {
            deed(arguments);
            return 1;
        });
        FalloutScriptFunction Lists(FalloutScriptArgumentKind[] kinds, Func<IReadOnlyList<FalloutScriptArgument>, IEnumerable<FalloutScriptValue>> answer) =>
            FalloutScriptFunction.Typed(kinds, arguments => List(answer(arguments)));
        FalloutScriptValue List(IEnumerable<FalloutScriptValue> entries)
        {
            var arrays = world.ScriptValues.Arrays;
            var made = arrays.Construct("array");
            foreach (var entry in entries) arrays.Append(made, entry);
            return made;
        }
        FalloutScriptValue Form(FalloutFormKey form) => FalloutScriptValue.Form(records.RuntimeFormId(form));

        // Whoever or whatever stands before the dot, and else who the script belongs to. It may be anything that has a number.
        FalloutFormKey Target()
        {
            if (call.Caller is { } caller)
            {
                FalloutScriptFunction.RequireReference(caller);
                return caller.FormKey(records);
            }
            if (dot < 0) return call.Source;
            var who = name[..dot];
            if (FalloutScriptBindings.IsPlayer(who)) return player;
            if (call.Bindings.TryForm(who) is { } form) return form.FormKey;
            var held = call.Read(who);
            return held == 0 ? throw new FalloutScriptNoReferenceException(who) : records.RuntimeFormKey(checked((uint)held));
        }
        FalloutFormKey? Key(IReadOnlyList<FalloutScriptArgument> arguments, int index) => index >= arguments.Count || arguments[index].Value.Number == 0 ? null :
            arguments[index].Value.Kind == FalloutScriptValueKind.Number ? records.RuntimeFormKey(checked((uint)arguments[index].Number)) : arguments[index].Value.FormKey(records);
        FalloutFormKey Need(IReadOnlyList<FalloutScriptArgument> arguments, int index) => Key(arguments, index) ?? throw new FalloutScriptNoReferenceException(operation);
        static double At(IReadOnlyList<FalloutScriptArgument> arguments, int index, double other = 0) => index < arguments.Count ? arguments[index].Number : other;

        FalloutInventoryCommands Things() => host.Inventory ?? throw new NotSupportedException($"{operation} has no shared inventory owner.");
        double Ask(FalloutFormKey about, FalloutFormKey? form = null, double number = 0) => (host.Engine ?? throw new NotSupportedException($"{operation} has no running game to answer it."))
            .Ask(operation, about, form, number) ?? throw new NotSupportedException($"{operation} has no owner in this game.");
        void Do(string deed, FalloutFormKey about, FalloutFormKey?[] forms, params double[] numbers)
        {
            if (!(host.Engine ?? throw new NotSupportedException($"{operation} has no running game to carry it out.")).Do(deed, about, [.. forms.OfType<FalloutFormKey>()], numbers))
                throw new NotSupportedException($"{operation} has no owner in this game.");
        }
        double Actor(FalloutFormKey who, string value, FalloutActorValueRead kind) => who != player && !world.IsPerson(who) ? 0 :
            (host.ReadActorValue ?? ((actor, asked, read) => world.ActorValue(actor, asked, read)))(who, value, kind);
        // A counter or a switch that a script keeps under a name of its own choosing, in every saved game.
        string Kept(string kind, string of) => "_" + kind + ":" + (of.Length == 0 ? throw new InvalidDataException($"{operation} has no name.") : of.ToLowerInvariant());
        double Stored(string kind, string of) => world.Auxiliary.GetFloat(player, call.Bindings.Source.OwnerPlugin, Kept(kind, of));
        void Store(string kind, string of, double value) => _ = world.Auxiliary.SetFloat(player, call.Bindings.Source.OwnerPlugin, Kept(kind, of), value);
        FalloutScriptFunction Switch(FalloutScriptArgumentKind[] kinds, string without) => new(kinds, arguments =>
        {
            var before = Stored("switch", operation);
            if (arguments.Count == 0) return before;
            Store("switch", operation, arguments[^1].Value.Kind == FalloutScriptValueKind.String ? 1 : arguments[^1].Number);
            Diverges(call.Source, operation, without);
            return before;
        });
        FalloutReferencePlacement Place(FalloutFormKey who) => world.SpatialPlacement(who, Conditions.PlayerPlacement?.Invoke(), Conditions.UnitsToMetres());
        FalloutFormKey? Land(FalloutFormKey cell) => FalloutCellSceneReader.ReadDefinition(records, cell).Worldspace;
        double Apart(FalloutFormKey from, FalloutFormKey to, int axes)
        {
            var here = Place(from);
            var there = Place(to);
            if (here.Cell != there.Cell && (Land(here.Cell) is not { } land || land != Land(there.Cell))) return Unreachable;
            var sum = 0d;
            for (var axis = 0; axis < axes; axis++) sum += Math.Pow(here.Position[axis] - (double)there.Position[axis], 2);
            return Math.Sqrt(sum);
        }
        // How much of somebody is under the water that lies in their cell, from none to all.
        double Immersion(FalloutFormKey who)
        {
            var at = Place(who);
            return FalloutWaterLook.InCell(records, FalloutCellSceneReader.ReadDefinition(records, at.Cell)) is { } water ? Math.Clamp((water.Height - at.Position[2]) / BodyHeight, 0, 1) : 0;
        }
        // A carried thing and who carries it.
        (FalloutFormKey Who, FalloutFormKey Item) Carried()
        {
            var item = Target();
            return (_carriers.GetValueOrDefault(item, player), item);
        }
        FalloutFormKey? Carry(FalloutFormKey who, FalloutFormKey? item)
        {
            if (item is { } known) _carriers[known] = who;
            return item;
        }
        double Condition(FalloutFormKey who, FalloutFormKey item) => Things().Inventory(who).Item(item) is { } held ? FalloutWeaponCondition.SelectedCondition(held) : 0;
        ReadOnlySpan<byte> Field(FalloutFormKey form, string signature) => records.GetEffective(form).ReadSubrecords().FirstOrDefault(field => field.Signature == signature).Data.Span;
        FalloutWeaponModification? Modification(IReadOnlyList<FalloutScriptArgument> arguments) => Key(arguments, 1) is { } weapon && records.GetEffective(Basis(weapon)).Signature == "WEAP"
            ? FalloutWeaponModifications.Read(records, Basis(weapon)).FirstOrDefault(mod => mod.Slot == (int)arguments[0].Number - 1) : null;
        FalloutScriptFunction Told(FalloutScriptOccasion occasion, bool menu) => Does(menu ? [Value, Number, Maybe] : [Value, Number, MaybeValue], arguments =>
            Handlers().Set(records, occasion, Need(arguments, 0), arguments[1].Number != 0, menu ? null : Key(arguments, 2), null, menu && arguments.Count > 2 ? checked((uint)arguments[2].Number) : null));

        switch (operation)
        {
            // Blows and shots.
            case "gethitattacker": return Finds([], _ => world.LastBlow(Target())?.Attacker);
            case "gethitweapon": return Finds([], _ => world.LastBlow(Target())?.Weapon);
            case "gethitprojectile": return Finds([], _ => world.LastBlow(Target())?.Projectile);
            case "getprojectilerefsource": return Finds([], _ => world.ImpactInHand?.Shooter);
            case "getprojectilerefimpactref": return Finds([], _ => world.ImpactInHand?.Struck);
            case "isspelltargetalt": return EngineFunction("isspelltarget", Target, call.Bindings);
            case "castimmediate": return Does([Value, MaybeValue], arguments => Do(operation, Target(), [Need(arguments, 0), Key(arguments, 1)]));
            // The first three numbers are a point beside the origin, the fourth how hard: away from there, or towards it where it is less than nothing.
            case "pushobject":
                return Does([Number, Number, Number, Number, MaybeValue], arguments =>
                    Do(operation, Target(), [Key(arguments, 4)], arguments[0].Number, arguments[1].Number, arguments[2].Number, arguments[3].Number));

            case "setonmenuopeneventhandler": return Told(FalloutScriptOccasion.MenuOpen, menu: true);
            case "setonmenucloseeventhandler": return Told(FalloutScriptOccasion.MenuClose, menu: true);
            case "setoncraftingeventhandler": return Told(FalloutScriptOccasion.Craft, menu: false);
            case "setonlocationdiscovereventhandler": return Told(FalloutScriptOccasion.LocationDiscovered, menu: false);
            case "setonprojectileimpacteventhandler": return Told(FalloutScriptOccasion.ProjectileImpact, menu: false);
            case "setonuseaiditemeventhandler": return Told(FalloutScriptOccasion.AidUsed, menu: false);

            case "modextramiscstat": return Does([Text, Number], arguments => Store("counter", arguments[0].Text, Stored("counter", arguments[0].Text) + arguments[1].Number));
            case "initextramiscstat": return Does([Text], arguments => Store("counter", arguments[0].Text, Stored("counter", arguments[0].Text)));
            case "getextramiscstat": return Asks([Text], arguments => Stored("counter", arguments[0].Text));
            case "getoptionalpatch": return Asks([Text], arguments => Stored("switch", arguments[0].Text));
            case "setoptionalpatch": return Does([Text, Number], arguments => Store("switch", arguments[0].Text, arguments[1].Number));
            case "togglehardcoretracking": return Switch([Maybe], "counts nothing towards the hardcore reward yet");
            case "togglecraftingmessages": return Switch([Maybe], "leaves the notices of what was made as they are");
            case "setterminaluimodel": return Switch([Value, Text], "leaves every terminal with the same frame");
            case "toggleitemunique": return Switch([Value, Number], "leaves the look of a unique thing in lists as it is");
            case "initrockitlauncher": return Switch([Value], "leaves the launcher that fires junk with its own ammunition");
            case "alwaysshowactorsubtitles": return Switch([Number], "leaves subtitles as the player has set them");
            // Every pile here knows whose it is already.
            case "markactivatorashpile": return Does([Value, Maybe], _ => { });

            case "isformvalid": return Asks([MaybeValue], arguments => Key(arguments, 0) is { } form && records.TryGetEffective(form, out _) ? 1 : 0);
            case "isreference": return Asks([MaybeValue], arguments => Key(arguments, 0) is { } form && records.TryGetEffective(form, out var record) && record.Signature is "REFR" or "ACHR" or "ACRE" or "PGRE" or "PMIS" ? 1 : 0);
            case "getformfrommod":
                return Finds([Text, Text], arguments =>
                {
                    if (!uint.TryParse(arguments[1].Text, NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out var id)) throw new InvalidDataException("GetFormFromMod names no number.");
                    var plugin = records.Plugins.FirstOrDefault(loaded => loaded.Plugin.Name.Equals(arguments[0].Text, StringComparison.OrdinalIgnoreCase));
                    return plugin is not null && new FalloutFormKey(plugin.Plugin.Name, id & 0xffffff) is var form && records.TryGetEffective(form, out _) ? form : null;
                });
            case "gettype": return Asks([MaybeValue], arguments => FormType(records.GetEffective(Basis(arguments.Count == 0 ? Target() : Need(arguments, 0))).Signature));
            case "getbaseobject" or "getbaseform": return Finds([MaybeValue], arguments => Basis(arguments.Count == 0 ? Target() : Need(arguments, 0)));
            case "gethealth": return Asks([MaybeValue], arguments => FullHealth(Basis(arguments.Count == 0 ? Target() : Need(arguments, 0))));
            case "getweapontype":
                return Asks([MaybeValue], arguments => Basis(arguments.Count == 0 ? Target() : Need(arguments, 0)) is var weapon && records.GetEffective(weapon).Signature == "WEAP"
                ? BinaryPrimitives.ReadUInt32LittleEndian(Field(weapon, "DNAM")) : -1);
            case "ispowerarmor":
                return Asks([MaybeValue], arguments => Basis(arguments.Count == 0 ? Target() : Need(arguments, 0)) is var armor && records.GetEffective(armor).Signature == "ARMO" &&
                Field(armor, "BMDT") is { Length: 8 } worn && (worn[4] & 0x20) != 0 ? 1 : 0);
            case "getdestructiondatanumstages": return Asks([MaybeValue], arguments => FalloutDestructible.Read(records, Basis(arguments.Count == 0 ? Target() : Need(arguments, 0)))?.Stages.Count ?? 0);
            // Whether a perk is a trait (0), may be taken (1), or is kept from sight (2).
            case "getperkflag":
                return Asks([Value, Number], arguments =>
                {
                    var data = Field(Need(arguments, 0), "DATA");
                    if (records.GetEffective(Need(arguments, 0)).Signature != "PERK") throw new InvalidDataException("GetPerkFlag needs a perk.");
                    var index = arguments[1].Number switch { 0 => 0, 1 => 3, 2 => 4, _ => throw new InvalidDataException("A perk has no such flag.") };
                    return index < data.Length && data[index] != 0 ? 1 : 0;
                });
            case "getweaponitemmod": return Finds([Number, Value], arguments => Modification(arguments)?.Item);
            case "getweaponitemmodeffect": return Asks([Number, Value], arguments => Modification(arguments)?.Effect ?? 0);
            case "getweaponitemmodvalue1": return Asks([Number, Value], arguments => Modification(arguments)?.Value ?? 0);
            case "getloadedtypearray":
                return Lists([Number], arguments => records.EffectiveRecords(TypeSignature(checked((int)arguments[0].Number)) ??
                throw new InvalidDataException("There is no such kind of record.")).Select(record => Form(record.FormKey)));
            case "listgetformindex": return Asks([Value, Value], arguments => FalloutFormList.Entries(records, Need(arguments, 0), world.FormLists).ToList().IndexOf(Key(arguments, 1)));
            case "listaddform": return Does([Value, Value, Maybe], arguments => world.FormLists.Append(Need(arguments, 0), Need(arguments, 1)));
            case "logicaland": return Asks([Number, Number], arguments => (long)arguments[0].Number & (long)arguments[1].Number);
            case "logicalor": return Asks([Number, Number], arguments => (long)arguments[0].Number | (long)arguments[1].Number);
            case "setname": return Does([FalloutScriptArgumentKind.String, MaybeValue], arguments => records.ChangeField(Basis(Key(arguments, 1) ?? Target()), "FULL", [.. Encoding.Latin1.GetBytes(arguments[0].Text), 0]));
            case "setobjecteffect":
                return Does([Value, Value], arguments =>
                {
                    var item = Basis(Need(arguments, 0));
                    if (records.GetEffective(item).Signature is not ("WEAP" or "ARMO")) throw new InvalidDataException("Only weapons and armour carry an effect.");
                    records.ChangeField(item, "EITM", Key(arguments, 1) is { } effect ? FormBytes(records.OwnFormId(item, effect)) : null);
                });
            case "setexplosiontraitform":
                return Does([Value, Number, MaybeValue], arguments =>
                {
                    var blast = Need(arguments, 0);
                    if (records.GetEffective(blast).Signature != "EXPL") throw new InvalidDataException("SetExplosionTraitForm needs an explosion.");
                    // Its two sounds, the marks it leaves, its effect and what it does to the picture. Its light and the thing it leaves behind stay.
                    (string Field, int At, string[] Kinds)? trait = arguments[1].Number switch
                    {
                        1 => ("DATA", 16, ["SOUN"]),
                        2 => ("DATA", 32, ["SOUN"]),
                        3 => ("DATA", 28, ["IPDS"]),
                        5 => ("EITM", 0, ["ENCH", "SPEL"]),
                        6 => ("MNAM", 0, ["IMAD"]),
                        _ => null,
                    };
                    if (trait is not var (field, at, kinds))
                    {
                        Diverges(call.Source, operation, $"leaves trait {arguments[1].Number} of the explosion as it is");
                        return;
                    }
                    // Naming nothing, or a thing of another kind, takes it away. A name that stands for nothing changes nothing.
                    var form = Key(arguments, 2);
                    if (form is null && arguments.Count > 2) return;
                    if (form is { } named && !kinds.Contains(records.GetEffective(Basis(named)).Signature)) form = null;
                    var id = form is { } kept ? FormBytes(records.OwnFormId(blast, Basis(kept))) : null;
                    if (field == "DATA")
                    {
                        var data = Field(blast, "DATA").ToArray();
                        (id ?? new byte[4]).CopyTo(data, at);
                        id = data;
                    }
                    records.ChangeField(blast, field, id);
                });
            case "setpackagetargetreference":
                return Does([Value, Value], arguments =>
                {
                    var package = Need(arguments, 0);
                    if (records.GetEffective(package).Signature != "PACK") throw new InvalidDataException("SetPackageTargetReference needs a package.");
                    byte[] target = Field(package, "PTDT") is { Length: >= 12 } old ? old.ToArray() : new byte[16];
                    BinaryPrimitives.WriteInt32LittleEndian(target, 0);
                    FormBytes(records.OwnFormId(package, Need(arguments, 1))).CopyTo(target, 4);
                    records.ChangeField(package, "PTDT", target);
                });

            case "actorhasbaseflag":
                return Asks([Number], arguments =>
                {
                    var who = Target();
                    if (!IsPlacedActor(who)) return 0;
                    var kind = records.GetEffective(Basis(who));
                    if (who != player) kind = FalloutActorTemplateOwner.Resolve(records, kind, (ushort)FalloutActorTemplateGroup.BaseData, world.Get(who).Templates);
                    var flags = BinaryPrimitives.ReadUInt32LittleEndian(kind.ReadSubrecords().Single(field => field.Signature == "ACBS").Data.Span);
                    return arguments[0].Number is >= 0 and < 32 && (flags & 1u << (int)arguments[0].Number) != 0 ? 1 : 0;
                });
            case "getcreaturetype":
                return Asks([], _ =>
                {
                    var who = Target();
                    if (who == player || records.GetEffective(who).Signature != "ACRE") return -1;
                    var actor = world.Get(who);
                    var kind = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor.Base), 1, actor.Templates);
                    return kind.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span[0];
                });
            case "isowned":
                return Asks([Value], arguments => Key(arguments, 0) is { } who && world.Ownership(Target()).Owner is { } owner && (owner == Basis(who) ||
                    IsPlacedActor(who) && world.ActorFactions(who).TryGetValue(owner, out var rank) && rank >= 0) ? 1 : 0);
            case "getteammates": return Lists([], _ => world.ResidentInstances.Where(other => other.PlayerTeammate && !world.IsDead(other.Reference)).Select(other => Form(other.Reference)));
            case "getperkrank": return Asks([Value, Maybe], arguments => world.AcquiredPerkRank(Target(), Need(arguments, 0)));
            case "getplayerperks": return Lists([Maybe], _ => world.AcquiredPerks(player).Select(Form));
            // The lasting part, the passing part or the harm done to one of somebody's values.
            case "getavmod":
                return Asks([Name, Number], arguments =>
                {
                    var who = Target();
                    var value = arguments[0].Identifier!;
                    var basis = Actor(who, value, FalloutActorValueRead.Base);
                    var lasting = Actor(who, value, FalloutActorValueRead.Permanent);
                    var now = Actor(who, value, FalloutActorValueRead.Current);
                    return arguments[1].Number switch
                    {
                        0 or 1 => lasting - basis,
                        2 => Math.Max(0, now - lasting),
                        3 => Math.Min(0, now - lasting),
                        _ => throw new InvalidDataException("An actor value has no such part."),
                    };
                });
            case "setspeedmult":
                return Does([Number], arguments =>
                {
                    var who = Target();
                    if (who != player && !world.IsPerson(who)) return;
                    (host.ChangeActorValue ?? world.ChangeActorValue)(who, "speedmult", "forceactorvalue", arguments[0].Number);
                });
            case "addspellns": return Does([Value], arguments => world.GrantSpell(Target(), Need(arguments, 0), true));
            case "getashpilesource": return Finds([], _ => world.ScriptFact(FalloutScriptFactKind.AshPile, Target())?.Form);
            case "attachashpileex": return Does([MaybeValue], arguments => Do(operation, Target(), [Key(arguments, 0)]));
            case "getdistance2d": return Asks([Value], arguments => Apart(Target(), Need(arguments, 0), 2));
            case "getdistance3d": return Asks([Value], arguments => Apart(Target(), Need(arguments, 0), 3));
            case "getparentcell": return Finds([], _ => Place(Target()).Cell);
            case "getparentworldspace": return Finds([], _ => Land(Place(Target()).Cell));
            case "movetoeditorposition":
                return Does([], _ =>
            {
                var who = Target();
                world.MoveTo(who, world.EditorPlacement(who));
            });
            case "getwaterimmersionperc": return Asks([], _ => Immersion(Target()));
            case "isinwater": return Asks([], _ => Immersion(Target()) > 0 ? 1 : 0);
            case "donnerreedkuruparty": return Does([Number], arguments => world.SetScriptFact(FalloutScriptFactKind.NotEdible, Target(), arguments[0].Number != 0 ? 1 : 0));
            case "getcombatdisabled": return Asks([], _ => world.ScriptFact(FalloutScriptFactKind.CombatDisabled, Target()) is { Number: not 0 } ? 1 : 0);
            case "setcombatdisabled":
                return Does([Number], arguments =>
                {
                    var who = Target();
                    if (!IsPlacedActor(who)) return;
                    world.SetScriptFact(FalloutScriptFactKind.CombatDisabled, who, arguments[0].Number != 0 ? 1 : 0);
                    if (arguments[0].Number != 0 && who != player && world.Get(who).Engagement is not null) world.StopCombat(who);
                });
            case "setinteractiondisabled": return Does([Number], arguments => world.SetScriptFact(FalloutScriptFactKind.InteractionDisabled, Target(), arguments[0].Number != 0 ? 1 : 0));
            case "getcellimagespace":
                return Finds([Value], arguments =>
                {
                    var cell = Need(arguments, 0);
                    if (world.ScriptFact(FalloutScriptFactKind.CellImageSpace, cell)?.Form is { } changed) return changed;
                    return Field(cell, "XCIM") is { Length: 4 } own ? records.GetEffective(cell).Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(own)) : null;
                });
            case "enablenavmeshalt" or "disablenavmeshalt":
                return Does([Value], arguments => world.SetScriptFact(FalloutScriptFactKind.NavMeshClosed, Need(arguments, 0), operation == "disablenavmeshalt" ? 1 : 0));
            case "getquestfailed": return Asks([Value], arguments => quests.IsFailed(Need(arguments, 0)) ? 1 : 0);
            case "haseffectshader": return Asks([Value], arguments => Ask(Target(), Need(arguments, 0)));
            case "showsleepwaitmenu": return Does([Number, Maybe], arguments => Do(operation, call.Source, [], arguments[0].Number));
            case "stopidle": return Does([], _ => Do(operation, Target(), []));
            case "update3d":
                return Does([], _ =>
            {
                if (Target() is var who && who != player) Do("redraw", who, []);
            });
            // Which kind of movement, and one of that kind. Only attacks and their heavy ones are told apart here.
            case "isanimplayingex": return Asks([Number, Maybe, Maybe], arguments => Ask(Target(), null, arguments[0].Number * 1000 + At(arguments, 1)));

            case "additemalt":
                return Does([Value, Number, Maybe, Maybe], arguments =>
                {
                    var who = Target();
                    var item = Need(arguments, 0);
                    var count = (int)Math.Clamp(Math.Truncate(arguments[1].Number), 0, int.MaxValue);
                    if (count == 0) return;
                    Things().Execute(new(FalloutInventoryCommandKind.Add, who, Item: item, Count: count, Condition: arguments.Count > 2 ? (float)Math.Clamp(arguments[2].Number / 100, 0, 1) : null));
                    if (At(arguments, 3) != 0) Things().Execute(new(FalloutInventoryCommandKind.Equip, who, Item: item));
                });
            case "equipitemalt":
                return Does([Value, Maybe, Maybe], arguments => Things().Execute(new(FalloutInventoryCommandKind.Equip, Target(), Item: Need(arguments, 0),
                    NoUnequip: At(arguments, 1) != 0 && records.GetEffective(Need(arguments, 0)).Signature is not ("ALCH" or "INGR"), Silent: At(arguments, 2, 1) != 0)));
            case "unequipitemalt":
                return Does([Value, Maybe, Maybe], arguments => Things().Execute(new(FalloutInventoryCommandKind.Unequip, Target(), Item: Need(arguments, 0), NoEquip: At(arguments, 1) != 0, Silent: At(arguments, 2, 1) != 0)));
            case "getequippeditemref": return Finds([Number], arguments => Carry(Target(), Things().EquippedObject(Target(), checked((uint)arguments[0].Number))));
            case "getfirstrefforitem": return Finds([Value], arguments => Carry(Target(), Key(arguments, 0) is { } item && Things().Inventory(Target()).Item(item) is not null ? item : null));
            case "getitemrefcurrenthealth": return Asks([], _ => Carried() is var (who, item) ? Condition(who, item) * FullHealth(item) : 0);
            case "getequippedcurrenthealth":
                return Asks([Number], arguments => Target() is var who && Things().EquippedObject(who, checked((uint)arguments[0].Number)) is { } item ? Condition(who, item) * FullHealth(item) : 0);
            case "getequippedweaponmodflags":
                return Asks([], _ => Target() is var who && Things().EquippedObject(who, 5) is { } weapon && Things().Inventory(who).Item(weapon) is not null ? Things().Inventory(who).WeaponModMask(weapon) : 0);
            case "getcurrentammo":
                return Finds([], _ =>
                {
                    var who = Target();
                    if (Things().EquippedObject(who, 5) is not { } weapon || Things().Inventory(who) is var own && own.Item(weapon) is null) return null;
                    if (own.SelectedWeapon(weapon).Extra.Magazine is { } loaded) return loaded.Ammunition;
                    if (Field(weapon, "NAM0") is not { Length: 4 } field || records.GetEffective(weapon).Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field)) is not { } ammunition) return null;
                    if (records.GetEffective(ammunition).Signature != "FLST") return ammunition;
                    var kinds = FalloutFormList.Entries(records, ammunition, world.FormLists).OfType<FalloutFormKey>().ToArray();
                    return kinds.Cast<FalloutFormKey?>().FirstOrDefault(kind => own.Item(kind!.Value) is not null) ?? kinds.Cast<FalloutFormKey?>().FirstOrDefault();
                });
            // What one blow or shot does before armour and before the perks that look at whom it hits.
            case "getcalculatedweapondamage":
                return Asks([], _ =>
                {
                    var (who, weapon) = Carried();
                    if (records.GetEffective(weapon).Signature != "WEAP") return 0;
                    return new FalloutWeaponDamageResolver(records, Things().Inventory(who), index => index < 0 ? 0 : (float)Actor(who, FalloutConditionRuntime.ActorValueName((uint)index), FalloutActorValueRead.Current),
                        () => []).Resolve(weapon, BinaryPrimitives.ReadInt16LittleEndian(Field(weapon, "DATA")[12..])).Amount;
                });
            case "isequipped":
                return Asks([MaybeValue], arguments =>
                {
                    if (arguments.Count != 0) return Key(arguments, 0) is null || !IsPlacedActor(Target()) ? 0 :
                        (original() ?? throw new NotSupportedException("isequipped has no owner in this game.")).Invoke(arguments);
                    var (who, held) = Carried();
                    return Things().IsEquipped(who, held) ? 1 : 0;
                });
            case "equipme" or "unequipme":
                return Does([Maybe, Maybe], _ =>
                {
                    var (who, item) = Carried();
                    Things().Execute(new(operation == "equipme" ? FalloutInventoryCommandKind.Equip : FalloutInventoryCommandKind.Unequip, who, Item: item));
                });
            case "removemeiralt":
                return Does([Maybe, Maybe], _ =>
                {
                    var (who, item) = Carried();
                    if (Things().ItemCount(who, item) > 0) Things().Execute(new(FalloutInventoryCommandKind.Remove, who, Item: item, Count: 1));
                });

            case "scriptwait": return Does([Maybe], _ => Diverges(call.Source, operation, "goes on at once instead of waiting"));
            // Whether the program may use all the memory there is.
            case "getislaa": return Asks([], _ => 1);
            case "isdllloaded" or "isplugininstalled": return Asks([Text], arguments => Extensions.ContainsKey(arguments[0].Text) ? 1 : 0);
            case "getpluginversion": return Asks([Text], arguments => Extensions.GetValueOrDefault(arguments[0].Text, -1));
            case "getnvseversion": return Asks([], _ => 6);
            case "getnvserevision": return Asks([], _ => 3);
            case "getnvsebeta": return Asks([], _ => 5);
            // Every file in play and the version its header states.
            case "ttw_getplugins": return Lists([], _ => records.Plugins.Where(loaded => loaded.Plugin.Path.Length != 0).Select(loaded => List([loaded.Plugin.Name, Math.Round(FalloutPlugin.ReadVersion(loaded.Plugin.Path), 2)])));
            case "togglepipboylight": return Does([Maybe], arguments => Do(operation, player, [], arguments.Count == 0 ? [] : [arguments[0].Number]));
            case "issoundplaying": return Asks([Value], arguments => world.Sounds.IsPlaying(Need(arguments, 0)) ? 1 : 0);
            // Nothing (0), held back by a script (1) or heard (2).
            case "ismusicplaying": return Asks([], _ => Ask(player));
            case "setmusicstate": return Does([Number], arguments => Do(operation, player, [], arguments[0].Number));
            // Only the thing that is used knows who uses it.
            case "getactionref" when dot >= 0: return Finds([], _ => Target() == call.Source ? throw new NotSupportedException("GetActionRef of the thing itself is asked without a name.") : null);
            default: return original();
        }
    }
}
