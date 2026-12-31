using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What shines at one place of a mission.</summary>
/// <param name="Slot">The number of the lamp, by which one knows whether it is on.</param>
/// <param name="Strength">How bright it is right beside it, where one is full daylight.</param>
internal sealed record TacticsGleam(int Slot, TacticsSpot Spot, float Metres, float Strength);

/// <summary>How bright it is where somebody stands. The mission's own light and its lamps say so. Open land lies in daylight, as it is shown.</summary>
/// <param name="Everywhere">What there is without any lamp, from nothing to one.</param>
internal sealed record TacticsBrightness(float Everywhere, IReadOnlyList<TacticsGleam> Gleams)
{
    // What a lamp reaches when its mission does not say.
    private const float UsualMetres = 6;
    // A lamp hangs on something solid, which does not stand in its own light.
    private const float OffTheWall = 3;

    internal static TacticsBrightness Daylight { get; } = new(1, []);

    internal static TacticsBrightness Of(TacticsMissionContent mission, bool underSky)
    {
        if (underSky) return Daylight;
        var shine = mission.File.Map.Shine;
        var lamps = mission.Fixtures.Where(fixture => fixture is { Part: Content.TacticsLamp, Placed.Stand: not null }).Select(Gleam);
        return new(Strongest(shine.First) + Strongest(shine.Second) * Math.Abs(shine.Along.Y), [.. lamps.Where(gleam => gleam.Strength > 0)]);
    }

    private static TacticsGleam Gleam(TacticsFixture fixture)
    {
        var (lamp, place) = ((Content.TacticsLamp)fixture.Part, fixture.Placed.Stand!.Value.Place);
        return new(fixture.Placed.Slot, TacticsSpot.OfMetres((place.X, place.Y, place.Z)), lamp.Radius ?? UsualMetres, lamp.First is { } colour ? Strongest(colour) : 1);
    }

    private static float Strongest(TacticsTriple colour) => Math.Max(0, Math.Max(colour.X, Math.Max(colour.Y, colour.Z)));

    /// <summary>From nothing to one.</summary>
    internal float At(TacticsSpot spot, TacticsPlay play)
    {
        var light = Everywhere;
        foreach (var gleam in Gleams)
        {
            if (light >= 1) return 1;
            var metres = gleam.Spot.MetresTo(spot);
            if (metres >= gleam.Metres || play.Thing(gleam.Slot) is { IsOn: false }) continue;
            var way = gleam.Spot - spot;
            if (way.Length > OffTheWall && !play.Board.IsClear(spot, spot + way * (1 - OffTheWall / way.Length))) continue;
            light += gleam.Strength * (1 - metres / gleam.Metres);
        }
        return Math.Min(light, 1);
    }
}
