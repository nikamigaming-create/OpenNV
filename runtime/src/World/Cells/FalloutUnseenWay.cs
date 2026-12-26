using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Somebody on the road with nobody there to see it: for which routine, where to, and up to which hour of the game they have walked.</summary>
internal sealed record FalloutActorJourney(FalloutFormKey Package, FalloutReferencePlacement Goal, double Hour, bool Leading = false)
{
    internal void Validate(FalloutPluginStack records)
    {
        if (Goal is null || !double.IsFinite(Hour)) throw new InvalidDataException("A saved journey has no goal or no hour.");
        Goal.Validate();
        if (records.GetEffective(Package).Signature != "PACK" || records.GetEffective(Goal.Cell).Signature != "CELL")
            throw new InvalidDataException("A saved journey belongs to no routine or leads nowhere.");
    }

    internal FalloutActorJourney Copy() => this with { Goal = Goal.Copy() };
}

/// <summary>One stretch of a way, inside one building or over the land. It may begin where a door that was just come through lets one out.</summary>
internal sealed record FalloutUnseenLeg(FalloutFormKey Cell, IReadOnlyList<float[]> Points, float Turn, FalloutReferencePlacement? Arrival)
{
    internal double Length { get; } = Points.Zip(Points.Skip(1), Apart).Sum();
    internal static double Apart(float[] first, float[] second) =>
        Math.Sqrt(Enumerable.Range(0, 3).Sum(axis => Math.Pow((double)first[axis] - second[axis], 2)));

    internal FalloutReferencePlacement At(double along)
    {
        for (var index = 1; index < Points.Count; index++)
        {
            var (from, to) = (Points[index - 1], Points[index]);
            var length = Apart(from, to);
            if (along < length)
            {
                var share = (float)(along / length);
                return new(Cell, [.. from.Zip(to, (start, end) => start + (end - start) * share)], [0, 0, MathF.Atan2(to[0] - from[0], to[1] - from[1])]);
            }
            along -= length;
        }
        return new(Cell, (float[])Points[^1].Clone(), [0, 0, Turn]);
    }
}

/// <summary>A way through doors and over land, and how far along it somebody is.</summary>
internal sealed class FalloutUnseenWay(IReadOnlyList<FalloutUnseenLeg> legs)
{
    internal int Leg { get; private set; }
    internal double Along { get; private set; }
    internal double Length { get; } = legs.Sum(leg => leg.Length);
    internal FalloutUnseenLeg Current => legs[Leg];
    internal FalloutReferencePlacement Here => Current.At(Along);

    /// <summary>Walks on, and says how much was left over at the end of the way; nothing while the end is not reached.</summary>
    internal double? Walk(double units)
    {
        if (double.IsNaN(units) || units < 0) throw new ArgumentOutOfRangeException(nameof(units));
        while (true)
        {
            var left = Current.Length - Along;
            if (units < left)
            {
                Along += units;
                return null;
            }
            units -= left;
            Along = Current.Length;
            if (Leg == legs.Count - 1) return units;
            Leg++;
            Along = 0;
        }
    }

    internal void Return(int leg, double along) => (Leg, Along) = (leg, along);

    /// <summary>How much ground is covered in one hour of game time by somebody who moves this fast. Where time stands still, nobody gets anywhere.</summary>
    internal static double UnitsPerHour(double unitsPerSecond, double timeScale) =>
        timeScale > 0 && double.IsFinite(timeScale) && unitsPerSecond > 0 ? unitsPerSecond * 3600 / timeScale : 0;
}
