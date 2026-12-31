using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>
/// The ground between the floors of a town and the open land: what the mission left out along its sides, and round them a strip that goes
/// over into the land. It is counted in the metres of the mission, for it is moved with it.
/// </summary>
internal static class TacticsSeam
{
    // The land lies lower as far as one of its cells reaches beyond the seam. The strip has to cover that.
    private const float Over = 4.5f;
    // Where both are drawn, the land is the one that is seen.
    private const float Dip = .04f;

    internal static TacticsLandFabric Of(TacticsCountryGround ground, TacticsTown town)
    {
        var strip = Mathf.CeilToInt((TacticsCountryGround.Seam + Over) / TacticsRim.StepMetres);
        var (own, madeUp, fabric) = (town.Rim.Bounds, town.Rim.MadeUp.ToHashSet(), new TacticsLandFabric());
        var points = new Dictionary<Vector2I, int>();
        for (var z = own.Position.Y - strip; z < own.End.Y + strip; z++)
            for (var x = own.Position.X - strip; x < own.End.X + strip; x++)
            {
                var square = new Vector2I(x, z);
                if (own.HasPoint(square) ? !madeUp.Contains(square) : !IsNearest(square)) continue;
                fabric.Square(Point(square + Vector2I.Down), Point(square + Vector2I.One), Point(square + Vector2I.Right), Point(square));
            }
        return fabric;

        // Between two towns each has the half that lies nearer to it.
        bool IsNearest(Vector2I square)
        {
            var spot = OnLand((Vector2)square + Vector2.One / 2);
            return ground.TownNearest(spot) == town && town.Distance(spot) < TacticsCountryGround.Seam + Over;
        }

        Vector2 OnLand(Vector2 corner) => new(town.Metres.X + corner.X * TacticsRim.StepMetres, town.Metres.Z - corner.Y * TacticsRim.StepMetres);

        int Point(Vector2I corner)
        {
            if (points.TryGetValue(corner, out var known)) return known;
            var (height, soil) = At(corner);
            return points[corner] = fabric.Point(new(corner.X * TacticsRim.StepMetres, height, -corner.Y * TacticsRim.StepMetres), soil);
        }

        (float Height, TacticsSoil Soil) At(Vector2I corner)
        {
            if (town.Rim.IsWithin(corner)) return town.Rim[corner];
            var spot = OnLand(corner);
            var beyond = Math.Max(0, town.Distance(spot) - TacticsCountryGround.Seam);
            return (ground.HeightOn(spot) - town.Metres.Y - Dip * Math.Min(1, beyond / Over), town.Rim.SoilAt(town.OnRim(spot)));
        }
    }
}
