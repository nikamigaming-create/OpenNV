using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;
using OpenNV.SharedContent;

namespace OpenNV.SharedContentProbe;

/// <summary>Makes a small land with one road through it, damages it in one way after the other and expects the check to say so.</summary>
internal sealed class BrokenLands
{
    private const int Side = 4;
    private const float Level = 5;
    private const string Here = "fallout-tactics/mission/here", There = "fallout-tactics/mission/there";

    private readonly string _folder;
    private readonly JsonNode _land;

    private BrokenLands(string folder)
    {
        _folder = folder;
        var part = new SharedPart("world", Path.Combine(folder, "part"));
        using (var numbers = part.Arrays("land", SharedOrigin.Local)) _land = Written(Land(numbers));
        Directory.Move(Path.Combine(folder, "part", "world"), Path.Combine(folder, "world"));
    }

    internal static void Check(Scratch scratch)
    {
        var broken = new BrokenLands(scratch.Folder());
        broken.Lands();
        broken.Provinces();
    }

    private void Lands()
    {
        Expect.None(Complaints(_land), "A land that is whole");
        Refused("rows for 16 cells.", land => land["Cells"]!["Road"]!["Count"] = 3);
        Refused("which is not in the land.", land => land["Roads"]![0]!["Way"]![0]![0] = -1);
        Refused("is not on the ground.", land => land["Passages"]![0]!["Place"]![1] = Level + 9);
        Refused("leads nowhere.", land => land["Passages"]![0]!.AsObject().Remove("Mission"));
        Refused("has no road.", land => land["Roads"]!.AsArray().Clear());
    }

    private void Provinces()
    {
        WorldPlace[] places = [Place(Here), Place(There)];
        WorldProvince land = new(Side, Side, 3, [3, 0], [0, 3], places, [new(Here, There, [[0, 0], [1, 1]])], [], []);
        Expect.None(Complaints(Written(land)), "A province that is whole");
        Expect.That(Complaints(Written(land with { Places = [.. places, places[0]] })).Any(complaint => complaint.Contains("twice")), "A place lay in the province twice, and nobody saw it.");
        Expect.That(Complaints(Written(land with { Roads = [] })).Any(complaint => complaint.Contains("no road goes to")), "A place without a road went unnoticed.");
        Expect.That(Complaints(Written(land with { Leaving = [new("West", "fallout-tactics/mission/nowhere", [[0, 0]])] })).Any(complaint => complaint.Contains("nobody knows where")), "A road from nowhere went unnoticed.");
    }

    private void Refused(string complaint, Action<JsonNode> damage)
    {
        var land = _land.DeepClone();
        damage(land);
        var complaints = Complaints(land);
        Expect.That(complaints.Any(said => said.Contains(complaint, StringComparison.Ordinal)), $"The check did not say '{complaint}', but: {string.Join(' ', complaints)}");
    }

    private string[] Complaints(JsonNode land) => [.. new LandCheck(_folder).Complaints(land)];

    private static JsonNode Written(object document) => SharedDocument.Parse(SharedDocument.Write(document))!;

    private static WorldPlace Place(string mission) => new(mission, [0, 0], Level, [1, 1], [0, 0, 0], false, []);

    private static WorldLand Land(SharedArrays numbers)
    {
        var level = Enumerable.Repeat(Level, Side * Side).ToArray();
        SharedArray Even() => numbers.Add<float>(level);
        var none = numbers.Add<byte>(new byte[Side * Side]);
        WorldCells cells = new(Even(), Even(), none, Even(), Even(), Even(), numbers.Add<byte>(new byte[Side * Side * 3], 3));
        WorldPassage way = new(WorldPassageKind.Out, [3, 1], [9, Level, 3], [1, 0], There);
        var scene = new SharedScene([], [], [], [], numbers.Add<float>([], 12), numbers.Add<float>([], 4));
        return new(Side, Side, 3, -4, [3, 0], [0, 3], cells, 0, [], [new([[0, 1], [3, 1]])], [], [], [], new("", []), new("", 1, 1, [0], [[]], [], []),
            new("sun", [0, 0, 0], [0, 0, 0, 1], [1, 1, 1], 1, true), [], scene, [], Passages: [way]);
    }
}
