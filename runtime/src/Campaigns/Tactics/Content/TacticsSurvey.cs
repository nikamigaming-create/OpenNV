using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>The sides of a mission as its own axes have them: the east is where X ends and the north where Z does.</summary>
internal enum TacticsSide
{
    East,
    North,
    South,
    West,
}

/// <summary>Where one walks into a mission from the land.</summary>
/// <param name="At">The middle of it along that side, in units from its west or its south end.</param>
/// <param name="Height">Of the ground there, in units.</param>
/// <param name="Paved">Whether the game painted a road there, which the road of the land goes on.</param>
internal readonly record struct TacticsWay(TacticsSide Side, int At, int Height, bool Paved);

/// <summary>What was measured on the map of one place of the campaign.</summary>
/// <param name="Mission">The name of its file without folder and ending.</param>
/// <param name="Place">Where it lies on the map of the campaign, in dots.</param>
/// <param name="Across">How far it goes from west to east, in units.</param>
/// <param name="Along">How far it goes from south to north, in units.</param>
/// <param name="Ground">The height of most of the ground at its edges that can be reached; where none can, of the ground the squad begins on.</param>
/// <param name="Reach">So many metres of the east, north, south and west edge can be walked to from where the squad begins.</param>
/// <param name="Exits">So many tiles of its exits can be walked to, and so many there are.</param>
/// <param name="Ways">The best way in on every side that has one.</param>
internal sealed record TacticsPlaceSurvey(string Mission, TacticsPlaceOnMap Place, int Across, int Along, int Ground, bool UnderSky,
    (int East, int North, int South, int West) Reach, (int Reached, int All) Exits, TacticsWay[] Ways)
{
    /// <summary>A place that no open edge leads into lies beneath the land. Only its door shows there.</summary>
    internal bool IsBeneath => !UnderSky || Ways.Length == 0;
}

/// <summary>
/// The measures of every place on the map of the campaign. Walking all over 27 missions takes too long for the start of a game, so what
/// came of it stands here; <c>TacticsPlayProbe --survey</c> measures the installed missions again and compares.
/// </summary>
internal static class TacticsSurvey
{
    internal static IReadOnlyList<TacticsPlaceSurvey> Places { get; } =
    [
        new("bunker01", new(4210, 774), 498, 498, 128, false, (11, 0, 0, 0), (78, 144), []),
        new("bunker02", new(3791, 1109), 512, 446, 128, false, (0, 10, 0, 0), (87, 248), []),
        new("bunker03", new(3967, 1645), 475, 515, 128, false, (0, 0, 0, 10), (75, 152), []),
        new("bunker04", new(2702, 1995), 435, 512, 128, true, (101, 16, 109, 126), (90, 144), [new(TacticsSide.East, 202, 132, false), new(TacticsSide.North, 315, 128, false), new(TacticsSide.South, 218, 128, false), new(TacticsSide.West, 252, 128, false)]),
        new("bunker05", new(1912, 2084), 511, 511, 128, true, (0, 0, 15, 0), (90, 189), [new(TacticsSide.South, 300, 128, false)]),
        new("mission01", new(4326, 868), 576, 576, 128, true, (140, 144, 136, 130), (36, 84), [new(TacticsSide.East, 102, 127, true), new(TacticsSide.North, 288, 128, false), new(TacticsSide.South, 510, 127, true), new(TacticsSide.West, 421, 128, false)]),
        new("mission02", new(3984, 692), 581, 527, 128, true, (130, 100, 134, 132), (110, 110), [new(TacticsSide.East, 297, 127, true), new(TacticsSide.North, 198, 127, true), new(TacticsSide.South, 198, 127, true)]),
        new("mission03", new(3984, 932), 795, 736, 128, true, (4, 160, 197, 176), (1602, 4325), [new(TacticsSide.North, 420, 128, false), new(TacticsSide.South, 643, 127, true), new(TacticsSide.West, 34, 127, true)]),
        new("mission04", new(3802, 1292), 592, 1084, 128, true, (243, 60, 98, 108), (112, 200), [new(TacticsSide.East, 135, 127, true), new(TacticsSide.North, 263, 127, true), new(TacticsSide.South, 263, 127, true), new(TacticsSide.West, 135, 127, true)]),
        new("mission05", new(3978, 1190), 668, 884, 147, true, (207, 164, 0, 46), (158, 159), [new(TacticsSide.East, 196, 147, false), new(TacticsSide.North, 431, 147, false)]),
        new("mission06", new(3672, 1458), 990, 959, 128, true, (240, 248, 236, 211), (2171, 2217), [new(TacticsSide.East, 480, 128, false), new(TacticsSide.North, 460, 128, false), new(TacticsSide.South, 593, 128, false), new(TacticsSide.West, 547, 127, false)]),
        new("mission07", new(3820, 1678), 545, 864, 129, true, (214, 136, 134, 208), (188, 505), [new(TacticsSide.East, 621, 129, false), new(TacticsSide.North, 196, 128, false), new(TacticsSide.South, 365, 129, false), new(TacticsSide.West, 427, 129, false)]),
        new("mission08", new(4001, 1421), 654, 870, 128, true, (119, 120, 163, 214), (212, 558), [new(TacticsSide.East, 748, 128, false), new(TacticsSide.North, 234, 127, true), new(TacticsSide.South, 234, 127, true), new(TacticsSide.West, 272, 128, false)]),
        new("mission09", new(3890, 1756), 783, 1045, 128, true, (80, 106, 172, 213), (119, 153), [new(TacticsSide.East, 609, 128, false), new(TacticsSide.North, 449, 128, false), new(TacticsSide.South, 268, 128, true), new(TacticsSide.West, 126, 128, false)]),
        new("mission10", new(3514, 1803), 1343, 919, 128, true, (227, 264, 333, 230), (3053, 3071), [new(TacticsSide.East, 308, 127, false), new(TacticsSide.North, 809, 128, false), new(TacticsSide.South, 193, 128, false), new(TacticsSide.West, 460, 128, false)]),
        new("mission11", new(3012, 1684), 824, 1217, 128, true, (304, 205, 204, 304), (3095, 3179), [new(TacticsSide.East, 609, 128, false), new(TacticsSide.North, 254, 127, true), new(TacticsSide.South, 498, 128, false), new(TacticsSide.West, 872, 127, true)]),
        new("mission12", new(3231, 2036), 810, 846, 128, true, (183, 164, 198, 208), (252, 252), [new(TacticsSide.East, 170, 128, false), new(TacticsSide.North, 359, 128, false), new(TacticsSide.South, 177, 127, true), new(TacticsSide.West, 387, 127, true)]),
        new("mission15", new(2562, 1748), 1105, 1130, 128, true, (228, 260, 258, 270), (677, 1025), [new(TacticsSide.East, 224, 128, false), new(TacticsSide.North, 221, 128, false), new(TacticsSide.South, 221, 128, false), new(TacticsSide.West, 926, 128, false)]),
        new("mission16", new(2195, 1956), 891, 580, 128, true, (18, 12, 78, 80), (384, 419), [new(TacticsSide.East, 219, 128, false), new(TacticsSide.North, 161, 128, false), new(TacticsSide.South, 303, 127, true), new(TacticsSide.West, 445, 127, true)]),
        new("mission17", new(2082, 2284), 535, 778, 128, true, (0, 0, 33, 95), (69, 69), [new(TacticsSide.South, 32, 128, false), new(TacticsSide.West, 208, 128, false)]),
        new("mission19", new(1988, 1484), 674, 689, 128, true, (126, 159, 168, 164), (94, 94), [new(TacticsSide.East, 308, 127, true), new(TacticsSide.North, 206, 127, true), new(TacticsSide.South, 257, 128, false), new(TacticsSide.West, 284, 127, true)]),
        new("mission21", new(1623, 2092), 729, 706, 128, true, (175, 180, 118, 158), (481, 546), [new(TacticsSide.East, 112, 127, true), new(TacticsSide.North, 135, 127, true), new(TacticsSide.South, 135, 127, true), new(TacticsSide.West, 586, 127, true)]),
        new("mission22", new(770, 1684), 852, 633, 128, true, (0, 100, 181, 150), (149, 151), [new(TacticsSide.North, 226, 128, false), new(TacticsSide.South, 653, 128, false), new(TacticsSide.West, 119, 128, false)]),
        new("mission23", new(1751, 1901), 1573, 683, 128, true, (0, 308, 392, 171), (2328, 17339), [new(TacticsSide.North, 287, 127, true), new(TacticsSide.South, 821, 127, true), new(TacticsSide.West, 360, 127, true)]),
        new("mission24", new(927, 1381), 759, 885, 128, true, (34, 107, 166, 196), (0, 0), [new(TacticsSide.South, 53, 127, false), new(TacticsSide.West, 173, 128, false)]),
        new("mission25", new(797, 1389), 1048, 907, 128, false, (0, 0, 0, 0), (30, 30), []),
        new("mission26", new(707, 1385), 883, 1065, 128, true, (0, 0, 0, 0), (0, 0), []),
    ];

    private static readonly Dictionary<string, TacticsPlaceSurvey> ByMission = Places.ToDictionary(place => place.Mission, StringComparer.OrdinalIgnoreCase);

    internal static TacticsPlaceSurvey Of(string file) => ByMission.TryGetValue(Path.GetFileNameWithoutExtension(file), out var place) ? place
        : throw new InvalidDataException($"{file} was never surveyed, so nobody knows how it lies in the land.");
}
