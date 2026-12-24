using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutActorThreat(FalloutFormKey Owner, byte Aggression, byte Confidence,
    byte Assistance, bool RadiusBehavior, int Radius)
{
    internal byte Energy { get; init; }

    internal static FalloutActorThreat Read(FalloutPluginStack records, FalloutFormKey actor, FalloutActorTemplateSelection? selection = null)
    {
        return From(FalloutActorAiData.Read(records, actor, selection));
    }

    internal static FalloutActorThreat Decode(FalloutFormKey owner, ReadOnlySpan<byte> data)
    {
        return From(FalloutActorAiData.Decode(owner, data));
    }

    private static FalloutActorThreat From(FalloutActorAiData data) => new(data.Owner, data.Aggression, data.Confidence,
        data.Assistance, data.RadiusBehavior, data.Radius)
    { Energy = data.Energy };

    // FACT group combat reactions: neutral, enemy, ally, friend. Aggression
    // and faction membership come from independent template groups.
    internal bool Hostile(uint relation) => relation > 3 ? throw new ArgumentOutOfRangeException(nameof(relation)) :
        Aggression == 3 || Aggression == 2 && relation < 2 || Aggression == 1 && relation == 1;

    internal bool Initiates(uint relation) => relation > 3 ? throw new ArgumentOutOfRangeException(nameof(relation)) :
        Confidence != 0 && Hostile(relation);

    internal bool Warns(uint relation) => relation > 3 ? throw new ArgumentOutOfRangeException(nameof(relation)) :
        Aggression != 0 && Confidence != 0 && RadiusBehavior && Radius > 0 && relation < 2;

    internal float WarningDistance(float unitsToMetres)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0 || Radius < 0)
            throw new InvalidDataException("Actor warning radius inputs are invalid.");
        return RadiusBehavior ? Radius * unitsToMetres : 0;
    }

    internal (bool Initiates, bool Warns) AcquisitionAt(uint relation, float distanceSquared,
        float detectionDistance, float unitsToMetres)
    {
        if (!float.IsFinite(distanceSquared) || distanceSquared < 0 ||
            !float.IsFinite(detectionDistance) || detectionDistance <= 0)
            throw new InvalidDataException("Actor acquisition distance inputs are invalid.");
        var warningDistance = WarningDistance(unitsToMetres);
        var hostile = Initiates(relation);
        // Hostility is evaluated independently of the source warning radius.
        // Only a non-hostile intruder enters radius-based warning behavior.
        return (hostile && distanceSquared <= detectionDistance * detectionDistance,
            !hostile && Warns(relation) && distanceSquared <= warningDistance * warningDistance);
    }

    internal static uint Relation(FalloutPluginStack records, FalloutFormKey actor, FalloutFormKey target,
        FalloutActorTemplateSelection? selection = null, FalloutActorTemplateSelection? targetSelection = null)
    {
        return Relation(records, FalloutAiPackages.ReadFactions(records, actor, selection), FalloutAiPackages.ReadFactions(records, target, targetSelection));
    }

    internal static uint Relation(FalloutPluginStack records, IReadOnlyDictionary<FalloutFormKey, sbyte> actor,
        IReadOnlyDictionary<FalloutFormKey, sbyte> target,
        Func<FalloutFormKey, FalloutFormKey, uint>? query = null)
    {
        var from = actor.Where(pair => pair.Value >= 0).Select(pair => pair.Key).ToArray();
        var to = target.Where(pair => pair.Value >= 0).Select(pair => pair.Key).ToHashSet();
        var reactions = new HashSet<uint>();
        foreach (var faction in from)
        {
            if (query is not null)
            {
                foreach (var other in to)
                {
                    var reaction = query(faction, other);
                    if (reaction > 3) throw new InvalidDataException("Faction combat relation is invalid.");
                    if (reaction != 0) reactions.Add(reaction);
                }
                continue;
            }
            var source = records.GetEffective(faction);
            foreach (var field in source.ReadSubrecords().Where(field => field.Signature == "XNAM"))
            {
                if (field.Data.Length != 12) throw new NotSupportedException("Faction combat relation extent is unbound.");
                var data = field.Data.Span;
                var other = source.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data));
                var reaction = BinaryPrimitives.ReadUInt32LittleEndian(data[8..]);
                if (reaction > 3) throw new InvalidDataException("Faction combat relation is invalid.");
                if (to.Contains(other) && reaction != 0) reactions.Add(reaction);
            }
        }
        // Combat reactions have their own priority: ally, friend, enemy,
        // neutral. Keep validating every admitted pair before selecting it.
        return reactions.Contains(2) ? 2u : reactions.Contains(3) ? 3u : reactions.Contains(1) ? 1u : 0u;
    }

    /// <summary>
    /// What somebody makes of the player, from what each of their groups does, in the order in which their record names them. A group that is an ally
    /// wins, which is how a disguise works; otherwise the first that is a friend or an enemy decides. This rests on watching how a few people behave.
    /// </summary>
    internal static uint Standing(IEnumerable<uint> groups)
    {
        var first = 0u;
        foreach (var reaction in groups)
        {
            if (reaction > 3) throw new InvalidDataException("Faction combat relation is invalid.");
            if (reaction == 2) return 2;
            if (first == 0) first = reaction;
        }
        return first;
    }
}
