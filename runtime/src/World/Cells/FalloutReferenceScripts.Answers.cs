using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

// A condition on a line of dialogue, a package, a perk or a camera path asks the same questions as a script does, by the same numbers.
// What the conditions do not answer for themselves is therefore put to the script language.
internal sealed partial class FalloutReferenceScripts
{
    private const ushort FirstQuestion = 0x1000;

    internal void AnswerConditions() => world.ScriptAnswer = AnswerCondition;

    /// <summary>What a script would be told when it asked this of somebody, or null when the language has no such question.</summary>
    internal float? AnswerCondition(FalloutFormKey subject, FalloutConditionQuery condition)
    {
        if (AnswerHelper(subject, condition) is { } told) return told;
        if (!FalloutCompiledScriptCommands.TryGetCommand((ushort)(FirstQuestion + condition.Function), out var question)) return null;
        var numbers = new[] { condition.Argument1, condition.Argument2 };
        var fields = new List<FalloutPluginSubrecord>();
        var names = new string?[2];
        for (var index = 0; index < Math.Min(2, question.ParameterSignature.Length); index++)
        {
            if (question.ParameterSignature[index] != (char)FalloutCompiledParameterWireKind.Reference || numbers[index] == 0) continue;
            var data = new byte[4];
            BinaryPrimitives.WriteUInt32LittleEndian(data, numbers[index]);
            fields.Add(new("SCRO", data));
            names[index] = $"$scro_{fields.Count}";
        }
        FalloutScriptFunction? asked = null;
        _ = Steps(subject, Bindings(condition.Owner, condition.Owner, fields), null!, null, 0, inspectFunctions: functions => asked = functions(question.Name));
        if (asked is null) return null;
        var arguments = new List<FalloutScriptArgument>();
        for (var index = 0; index < Math.Min(asked.Arguments.Count, question.ParameterSignature.Length) && index < 2; index++)
            arguments.Add(question.ParameterSignature[index] switch
            {
                (char)FalloutCompiledParameterWireKind.Reference => numbers[index] == 0 ? new(0, "0") :
                    new(FalloutScriptValue.Form(records.RuntimeFormId(condition.Owner.Plugin.AdjustFormId(numbers[index]))), names[index]),
                (char)FalloutCompiledParameterWireKind.Float => new(BitConverter.UInt32BitsToSingle(numbers[index])),
                (char)FalloutCompiledParameterWireKind.Axis => new(numbers[index], ((char)numbers[index]).ToString()),
                (char)FalloutCompiledParameterWireKind.UInt16Enum => new(numbers[index], asked.Arguments[index] == FalloutScriptArgumentKind.Identifier
                    ? FalloutConditionRuntime.ActorValueName(numbers[index]) : null),
                _ => new((double)numbers[index], numbers[index].ToString(System.Globalization.CultureInfo.InvariantCulture)),
            });
        return (float)asked.Invoke(arguments);
    }

    // A few records ask what only the script helpers can answer: is this at work on somebody (one of a list will do), how strong is
    // the radiation they feel, and which skill does the weapon in hand go by.
    private float? AnswerHelper(FalloutFormKey subject, FalloutConditionQuery condition)
    {
        switch (condition.Function)
        {
            case 6124:
                if (condition.Argument1 == 0) return 0;
                var form = condition.Owner.Plugin.AdjustFormId(condition.Argument1);
                IEnumerable<FalloutFormKey?> forms = records.GetEffective(form).Signature == "FLST" ? world.FormLists.Entries(form) : [form];
                var lasting = IsPlacedActor(subject) ? world.LastingSpells(subject).ToHashSet() : [];
                return forms.OfType<FalloutFormKey>().Any(one => lasting.Contains(one) || host.Engine?.Ask("isspelltarget", subject, one, 0) > 0) ? 1 : 0;
            case 6012: return (float)(host.Engine?.Ask("getradiationlevel", subject, null, 0) ?? 0);
            case 10247: return HeldSkill(subject);
            default: return null;
        }
    }

    /// <summary>Questions that the later games ask on their lines, packages and perks, and that a script may ask as well.</summary>
    private FalloutScriptFunction? Answer(string operation, Func<FalloutFormKey> target, Func<FalloutScriptArgument, FalloutFormKey> key)
    {
        const FalloutScriptArgumentKind Value = FalloutScriptArgumentKind.Value, Maybe = FalloutScriptArgumentKind.OptionalValue, Number = FalloutScriptArgumentKind.Number, Name = FalloutScriptArgumentKind.Identifier;
        FalloutScriptFunction Asks(FalloutScriptArgumentKind[] kinds, Func<IReadOnlyList<FalloutScriptArgument>, double> answer) => new(kinds, answer) { ReadOnly = true };
        var player = records.RuntimeFormKey(0x14);
        double Engine(FalloutFormKey about, FalloutFormKey? form = null) => host.Engine?.Ask(operation, about, form, 0) ?? throw new NotSupportedException($"{operation} has no running game to answer it.");
        double Count(FalloutScriptFactKind kind) => world.ScriptFact(kind, target())?.Number ?? 0;
        // Those who fight on somebody's side just now, that one included.
        List<FalloutReferenceInstance> Side(FalloutFormKey who)
        {
            if (who == player) return [.. world.ResidentInstances.Where(other => other.PlayerTeammate && !world.IsDead(other.Reference))];
            var own = world.Get(who);
            if (own.Engagement?.Target is not { } foe) return [own];
            return [own, .. world.ResidentInstances.Where(other => other != own && other.Engagement?.Target is { } enemy && !world.IsDead(other.Reference) &&
                (enemy == foe || world.ActorRelation(who, other.Reference) >= 2) && world.ActorRelation(who, other.Reference) != 1)];
        }
        return operation switch
        {
            "getiscreature" => Asks([], _ => target() != player && records.GetEffective(world.Get(target()).Base).Signature == "CREA" ? 1 : 0),
            "isturning" => Asks([], _ => 0),
            "getfactionrankdifference" => Asks([Value, Maybe], arguments => arguments.Count < 2 || arguments[1].Value.Number == 0 ? 0 :
                Rank(target(), key(arguments[0])) - Rank(key(arguments[1]), key(arguments[0]))),
            "getattacked" => Asks([], _ => target() == player ? world.ResidentInstances.Any(other => other.Engagement?.Target == player) ? 1 : 0 :
                world.Get(target()) is { Engagement: not null } hurt && world.Health(hurt.Reference) is var health && health.Damage < 0 ? 1 : 0),
            "isweaponskilltype" => Asks([Name], arguments => HeldSkill(target()) == FalloutConditionRuntime.ActorValueNumber(arguments[0].Identifier!) ? 1 : 0),
            "getminorcrimecount" => Asks([], _ => Count(FalloutScriptFactKind.MinorCrimes)),
            "getmajorcrimecount" => Asks([], _ => Count(FalloutScriptFactKind.MajorCrimes)),
            "ispcamurderer" => Asks([], _ => world.PlayerIsMurderer ? 1 : 0),
            "gettrespasswarninglevel" => Asks([], _ => world.ScriptFact(FalloutScriptFactKind.TrespassWarnings, target())?.Number ?? -1),
            "getoffersservicesnow" => Asks([], _ => OffersServices(target()) ? 1 : 0),
            "istimepassing" or "whichservicemenu" => Asks([], _ => Engine(player)),
            "getcasinowinningstage" => Asks([Value], arguments => Engine(player, key(arguments[0]))),
            "getcauseofdeath" => Asks([], _ => world.ScriptFact(FalloutScriptFactKind.DeathCause, target())?.Number ?? -1),
            "hasfrienddisposition" => Asks([], _ => target() != player && world.ActorRelation(target(), player) >= 2 ? 1 : 0),
            "getfactioncombatreaction" => Asks([Value, Value], arguments => world.FactionCombatReaction(key(arguments[0]), key(arguments[1]))),
            // Whoever is asked this is there to be asked.
            "exists" => Asks([Maybe], arguments => arguments.Count == 0 || arguments[0].Value.Number == 0 || records.TryGetEffective(key(arguments[0]), out _) ? 1 : 0),
            "getgroupmembercount" => Asks([], _ => Side(target()).Count is var many && many > 1 ? many : 0),
            "getgrouptargetcount" => Asks([], _ => Side(target()).Select(other => other.Engagement?.Target).Where(foe => foe is not null).Distinct().Count()),
            "isactortalkingthroughactivator" => Asks([], _ => target() != player &&
                (world.IsTalkingActivator(target()) || world.ResidentInstances.Any(other => other.TalkingActivatorActor == target())) ? 1 : 0),
            "getisobjecttype" => Asks([Number], arguments => FormType(records.GetEffective(target() == player ? records.RuntimeFormKey(7) : world.Get(target()).Base).Signature) == arguments[0].Number ? 1 : 0),
            "getplayerteammatecount" => Asks([], _ => world.ResidentInstances.Count(other => other.PlayerTeammate && !world.IsDead(other.Reference))),
            "getisuseditemequiptype" => Asks([Number], arguments => world.UsedItemEquipType == arguments[0].Number ? 1 : 0),
            "getradiationlevel" => Asks([], _ => Engine(target())),
            "getvatsrightareafree" or "getvatsleftareafree" or "getvatsfrontareafree" or "getvatsbackareafree" or
                "getvatsrighttargetvisible" or "getvatslefttargetvisible" or "getvatsfronttargetvisible" or "getvatsbacktargetvisible" =>
                Asks([Maybe], arguments => Engine(target(), arguments.Count == 0 || arguments[0].Value.Number == 0 ? null : key(arguments[0]))),
            _ => null,
        };
        double Rank(FalloutFormKey who, FalloutFormKey faction) => world.ActorFactions(who).TryGetValue(faction, out var rank) ? rank : -1;
    }

    // Bare hands are a weapon too.
    private int HeldSkill(FalloutFormKey who) => records.RuntimeFormId(who) != 0x14 && !world.IsResident(who) ? 45 : (host.Inventory ?? throw new NotSupportedException("The weapon in hand has no shared inventory owner.")).EquippedObject(who, 5) is { } weapon
        ? BinaryPrimitives.ReadInt32LittleEndian(records.GetEffective(weapon).ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span[104..]) : 45;

    // Somebody serves while what they are about just now is serving, and there is something they trade or do.
    private bool OffersServices(FalloutFormKey who)
    {
        if (records.RuntimeFormId(who) == 0x14 || !IsPlacedActor(who) || world.IsDead(who)) return false;
        return world.Serves(who, CurrentPackageOf(who));
    }

    private FalloutFormKey? CurrentPackageOf(FalloutFormKey who) => host.CurrentPackage is { } current ? current(who) : world.CurrentPackage(who);

    // The numbers that scripts know kinds of records by.
    private static readonly Dictionary<string, int> FormTypes = new()
    {
        ["TXST"] = 4,
        ["MICN"] = 5,
        ["GLOB"] = 6,
        ["CLAS"] = 7,
        ["FACT"] = 8,
        ["HDPT"] = 9,
        ["HAIR"] = 10,
        ["EYES"] = 11,
        ["RACE"] = 12,
        ["SOUN"] = 13,
        ["ASPC"] = 14,
        ["MGEF"] = 16,
        ["SCPT"] = 17,
        ["LTEX"] = 18,
        ["ENCH"] = 19,
        ["SPEL"] = 20,
        ["ACTI"] = 21,
        ["TACT"] = 22,
        ["TERM"] = 23,
        ["ARMO"] = 24,
        ["BOOK"] = 25,
        ["CLOT"] = 26,
        ["CONT"] = 27,
        ["DOOR"] = 28,
        ["INGR"] = 29,
        ["LIGH"] = 30,
        ["MISC"] = 31,
        ["STAT"] = 32,
        ["SCOL"] = 33,
        ["MSTT"] = 34,
        ["PWAT"] = 35,
        ["GRAS"] = 36,
        ["TREE"] = 37,
        ["FLOR"] = 38,
        ["FURN"] = 39,
        ["WEAP"] = 40,
        ["AMMO"] = 41,
        ["NPC_"] = 42,
        ["CREA"] = 43,
        ["LVLC"] = 44,
        ["LVLN"] = 45,
        ["KEYM"] = 46,
        ["ALCH"] = 47,
        ["IDLM"] = 48,
        ["NOTE"] = 49,
        ["COBJ"] = 50,
        ["PROJ"] = 51,
        ["LVLI"] = 52,
        ["WTHR"] = 53,
        ["CLMT"] = 54,
        ["REGN"] = 55,
        ["CELL"] = 57,
        ["REFR"] = 58,
        ["ACHR"] = 59,
        ["ACRE"] = 60,
        ["WRLD"] = 65,
        ["LAND"] = 66,
        ["NAVM"] = 67,
        ["DIAL"] = 69,
        ["INFO"] = 70,
        ["QUST"] = 71,
        ["IDLE"] = 72,
        ["PACK"] = 73,
        ["CSTY"] = 74,
        ["LSCR"] = 75,
        ["LVSP"] = 76,
        ["ANIO"] = 77,
        ["WATR"] = 78,
        ["EFSH"] = 79,
        ["EXPL"] = 81,
        ["DEBR"] = 82,
        ["IMGS"] = 83,
        ["IMAD"] = 84,
        ["FLST"] = 85,
        ["PERK"] = 86,
        ["BPTD"] = 87,
        ["ADDN"] = 88,
        ["AVIF"] = 89,
        ["RADS"] = 90,
        ["CAMS"] = 91,
        ["CPTH"] = 92,
        ["VTYP"] = 93,
        ["IPCT"] = 94,
        ["IPDS"] = 95,
        ["ARMA"] = 96,
        ["ECZN"] = 97,
        ["MESG"] = 98,
        ["RGDL"] = 99,
        ["DOBJ"] = 100,
        ["LGTM"] = 101,
        ["MUSC"] = 102,
        ["IMOD"] = 103,
        ["REPU"] = 104,
        ["RCPE"] = 106,
        ["RCCT"] = 107,
        ["CHIP"] = 108,
        ["CSNO"] = 109,
        ["LSCT"] = 110,
        ["MSET"] = 111,
        ["ALOC"] = 112,
        ["CHAL"] = 113,
        ["AMEF"] = 114,
        ["CCRD"] = 115,
        ["CMNY"] = 116,
        ["CDCK"] = 117,
        ["DEHY"] = 118,
        ["HUNG"] = 119,
        ["SLPD"] = 120,
    };
    private static int FormType(string signature) => FormTypes.GetValueOrDefault(signature, -1);
    private static string? TypeSignature(int type) => FormTypes.FirstOrDefault(known => known.Value == type).Key;
}
