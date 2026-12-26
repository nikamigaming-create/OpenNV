using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>When travelling over the map can be interrupted by whoever is met on the way.</summary>
internal enum RoadEncounterChoice { InHexView, Always, Never }

/// <summary>Someone met on the way: where the traveller stops, what is met, how many of it and how much of the way is done.</summary>
internal sealed record FalloutRoadEncounter(FalloutReferencePlacement Stop, FalloutFormKey Who, int Count, float Done);

// Whoever lives beside the way is met on it. The owned game says who that is: it has its creatures standing all over the land,
// the same few kinds again and again. How often a journey is interrupted is our own choice; the game itself never does it.
internal sealed class FalloutRoadEncounters(FalloutPluginStack records, FalloutReferenceWorld world)
{
    private const float Cell = 4096, NearWay = 3.5f * Cell, ChancePerCell = .022f, MostChance = .55f;
    private readonly Dictionary<FalloutFormKey, (float X, float Y, FalloutFormKey Base)[]> _living = [];

    internal static float Chance(float distance) => Math.Min(MostChance, distance / Cell * ChancePerCell);
    internal static bool Wanted(RoadEncounterChoice choice, bool hexView) => choice switch { RoadEncounterChoice.Always => true, RoadEncounterChoice.Never => false, _ => hexView };

    // A kind that stands in one place only is somebody of a story and stays there.
    private (float X, float Y, FalloutFormKey Base)[] Living(FalloutFormKey land)
    {
        if (_living.TryGetValue(land, out var known)) return known;
        var rows = new List<(float X, float Y, FalloutFormKey Base)>();
        foreach (var record in records.EffectiveRecords("ACRE"))
        {
            if ((record.Flags & 0x800) != 0 || FalloutCellSceneReader.ParentWorldspace(record) != land) continue;
            var fields = record.ReadSubrecords();
            if (fields.Any(field => field.Signature is "XESP" or "EDID") || fields.FirstOrDefault(field => field.Signature == "DATA") is not { Data.Length: 24 } pose) continue;
            rows.Add((BitConverter.ToSingle(pose.Data.Span), BitConverter.ToSingle(pose.Data.Span[4..]), FalloutDialogueTopic.RequiredForm(record, "NAME")));
        }
        var common = rows.GroupBy(row => row.Base).Where(group => group.Count() >= 3).Select(group => group.Key).ToHashSet();
        return _living[land] = [.. rows.Where(row => common.Contains(row.Base))];
    }

    internal FalloutRoadEncounter? Meet(FalloutFormKey land, FalloutReferencePlacement from, FalloutReferencePlacement to, Random random, bool certain = false)
    {
        float dx = to.Position[0] - from.Position[0], dy = to.Position[1] - from.Position[1];
        var distance = MathF.Sqrt(dx * dx + dy * dy);
        if (!certain && random.NextSingle() >= Chance(distance)) return null;
        for (var attempt = 0; attempt < 12; attempt++)
        {
            var done = .2f + .6f * random.NextSingle();
            float x = from.Position[0] + dx * done, y = from.Position[1] + dy * done;
            var near = Living(land).Select(row => (Row: row, Away: MathF.Sqrt((row.X - x) * (row.X - x) + (row.Y - y) * (row.Y - y)))).Where(row => row.Away < NearWay).OrderBy(row => row.Away).Take(8).ToArray();
            if (near.Length == 0 || FalloutExteriorGrid.CellAt(records, land, ((int)MathF.Floor(x / Cell), (int)MathF.Floor(y / Cell))) is not { } cell) continue;
            // Only where the game says one can walk, and not in the middle of those who are at home there.
            FalloutReferencePlacement stop;
            try
            {
                stop = world.Walkable(new(cell, [x, y, from.Position[2] + (to.Position[2] - from.Position[2]) * done], [0, 0, MathF.Atan2(dx, dy)]));
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException) { continue; }
            if (MathF.Abs(stop.Position[0] - x) > Cell || MathF.Abs(stop.Position[1] - y) > Cell || near.Any(row => MathF.Abs(row.Row.X - stop.Position[0]) < 900 && MathF.Abs(row.Row.Y - stop.Position[1]) < 900)) continue;
            return new(stop with { Cell = FalloutExteriorGrid.CellAt(records, land, ((int)MathF.Floor(stop.Position[0] / Cell), (int)MathF.Floor(stop.Position[1] / Cell))) ?? cell }, near[random.Next(near.Length)].Row.Base, 1 + random.Next(4), done);
        }
        return null;
    }

    /// <summary>Puts them about twenty-five metres ahead of the traveller.</summary>
    internal IReadOnlyList<uint> Appear(FalloutRoadEncounter met) =>
        [.. Enumerable.Range(0, met.Count).Select(index => world.Place(met.Who, FalloutReferenceWorld.Beside(met.Stop, index, 1750, 0)))];
}
