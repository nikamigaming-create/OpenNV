using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

// The toddler command precedes the actual AgeRace command. Resolve a visual
// child variant without mutating the actor, race conditions or inventory.
// Preserve the current height because SetScale already controls this phase.
internal static class FalloutPlayerAge
{
    internal static FalloutActorAppearanceState Toddler(FalloutPluginStack records, FalloutActorAppearanceState player)
    {
        if (player.Race is not { } race) throw new InvalidDataException("The player's live race is unavailable.");
        var current = records.GetEffective(race);
        var originalHeight = player.Height ?? FalloutNpcHeight.Race(current, player.Female == true);
        var seen = new HashSet<FalloutFormKey>();
        while (!FalloutRaceProperties.IsChild(current))
        {
            if (!seen.Add(current.FormKey)) throw new InvalidDataException("Cyclic younger-race links.");
            var links = current.ReadSubrecords().Where(row => row.Signature == "YNAM").ToArray();
            if (links.Length != 1 || links[0].Data.Length != 4)
                throw new NotSupportedException($"No unique younger race for player {current.FormKey}.");
            var next = current.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(links[0].Data.Span));
            current = records.GetEffective(next);
            if (current.Signature != "RACE") throw new InvalidDataException("Younger race link is not a race.");
        }
        return player with { Race = current.FormKey, PlayerYoung = true, Height = originalHeight };
    }
}
