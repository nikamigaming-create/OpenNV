using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;

namespace OpenNV.Runtime.World.Cells;

/// <summary>How people stand towards the player: what their groups are to them, what is held against them, and whose door they may walk through.</summary>
internal sealed partial class FalloutReferenceWorld
{
    // For how many hours of the game a murder is held against the player, if somebody saw it and if nobody did.
    private const double SeenMurderHours = .18, HiddenMurderHours = .05;

    /// <summary>Somebody who went after what was taken from them is done with it: they reached the thief, or ran out of patience.</summary>
    internal Action<FalloutFormKey, FalloutFormKey, bool>? ClaimEnded { get; set; }

    /// <summary>Whether the player has ever killed somebody who had done nothing to them.</summary>
    internal bool PlayerIsMurderer => ScriptFact(FalloutScriptFactKind.Murders, records.RuntimeFormKey(0x14)) is { Number: > 0 };

    /// <summary>The player murdered somebody. Those of the victim's groups who keep count of crimes are their enemies for a while.</summary>
    internal void RememberMurder(FalloutFormKey victim, bool seen)
    {
        var player = records.RuntimeFormKey(0x14);
        if (records.GetEffective(Get(victim).Base).Signature == "NPC_")
            SetScriptFact(FalloutScriptFactKind.Murders, player, (ScriptFact(FalloutScriptFactKind.Murders, player)?.Number ?? 0) + 1);
        if (HoursPassed?.Invoke() is not { } now) return;
        var until = now + (seen ? SeenMurderHours : HiddenMurderHours);
        foreach (var faction in ActorFactions(victim).Where(faction => faction.Value >= 0 && FactionFlags(faction.Key, 1, 1)).Select(faction => faction.Key))
            if ((ScriptFact(FalloutScriptFactKind.MurderGrudge, faction)?.Number ?? 0) < until) SetScriptFact(FalloutScriptFactKind.MurderGrudge, faction, until);
    }

    /// <summary>Whether a group is wicked, so that nobody is the worse for robbing it.</summary>
    internal bool WickedFaction(FalloutFormKey faction) => FactionFlags(faction, 0, 2);

    private bool FactionFlags(FalloutFormKey faction, int at, byte flags) =>
        FactionSource(faction).ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data is var data && data.Length > at && (data.Span[at] & flags) != 0;

    private bool MarkedEnemy(FalloutFormKey faction)
    {
        if (_scriptFacts.Count == 0) return false;
        return ScriptFact(FalloutScriptFactKind.PlayerEnemy, faction) is { Number: not 0 } ||
            ScriptFact(FalloutScriptFactKind.MurderGrudge, faction) is { } grudge && HoursPassed?.Invoke() is { } now && now < grudge.Number;
    }

    private uint StandingWithPlayer(FalloutFormKey person, bool asPlayerSees)
    {
        var mine = ActorFactions(records.RuntimeFormKey(0x14)).Where(faction => faction.Value >= 0).ToDictionary();
        return FalloutActorThreat.Standing(ActorFactions(person).Where(faction => faction.Value >= 0).Select(faction =>
        {
            if (MarkedEnemy(faction.Key)) return 1u;
            var theirs = new Dictionary<FalloutFormKey, sbyte> { [faction.Key] = faction.Value };
            return asPlayerSees ? FalloutActorThreat.Relation(records, mine, theirs, FactionCombatReaction) : FalloutActorThreat.Relation(records, theirs, mine, FactionCombatReaction);
        }));
    }

    /// <summary>Whose home or quarters a place is when strangers have no business there. Null where the player may go.</summary>
    internal FalloutReferenceOwnership? ClosedToPlayer(FalloutFormKey cell, Func<FalloutFormKey, double>? global = null)
    {
        var record = records.GetEffective(cell);
        var data = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        if (data.IsEmpty || (data.Span[0] & 1) == 0) return null;
        if (ScriptFact(FalloutScriptFactKind.CellPublic, cell) is { } told ? told.Number != 0 : (data.Span[0] & 0x20) != 0) return null;
        var held = LocalOwnership(AccessRecord(cell));
        if (held.Owner is not { } owner || records.RuntimeFormId(owner) is 7 or 0x14) return null;
        if (held.Global is { } allowed && global?.Invoke(allowed) is { } value && value != 0) return null;
        return records.GetEffective(owner).Signature == "FACT" && Belongs(records.RuntimeFormKey(0x14), held) ? null : held;
    }

    /// <summary>Whether somebody would send the player out of a place like this: it is theirs, they are up and about, and no friend of the player.</summary>
    internal bool MindsVisitor(FalloutFormKey who, FalloutReferenceOwnership held)
    {
        var state = Get(who);
        return !state.PlayerTeammate && !IsDead(who) && !state.Unconscious && !IgnoresCrime(who) && !Stopped(who) && GetSleeping(who) == 0 &&
            Owns(who, held) && ActorRelation(who, records.RuntimeFormKey(0x14)) < 2;
    }

    /// <summary>Whether somebody whose place it is keeps shop there just now, so that everybody may come in.</summary>
    internal bool KeepsShop(FalloutFormKey who, FalloutReferenceOwnership held) => !IsDead(who) && Owns(who, held) && Serves(who, CurrentPackage(who));

    private bool Owns(FalloutFormKey who, FalloutReferenceOwnership held) => Get(who).Base == held.Owner || who == held.Owner || Belongs(who, held);

    private bool Belongs(FalloutFormKey who, FalloutReferenceOwnership held) =>
        held.Owner is { } owner && ActorFactions(who).TryGetValue(owner, out var rank) && rank >= Math.Max(0, held.FactionRank ?? 0);

    /// <summary>Whether somebody is minding a shop just now, going by what they are about and what they trade in.</summary>
    internal bool Serves(FalloutFormKey who, FalloutFormKey? package)
    {
        if (package is not { } doing || !records.TryGetEffective(doing, out var plan) || plan.Signature != "PACK" || (FalloutPackageData.Read(plan).Flags & 1) == 0) return false;
        var state = Get(who);
        var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(state.Base), (ushort)FalloutActorTemplateGroup.AiData, state.Templates);
        return source.ReadSubrecords().FirstOrDefault(field => field.Signature == "AIDT").Data is { Length: >= 12 } data && BinaryPrimitives.ReadUInt32LittleEndian(data.Span[8..]) != 0;
    }
}
