using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Gives everybody the best body there is for the sprite they were painted as.</summary>
/// <param name="newVegasRoot">Where the later game lies that lends its bodies. Without it everybody stays painted.</param>
internal sealed class TacticsBodyMaker(TacticsInstall install, string? newVegasRoot) : IDisposable
{
    private readonly TacticsCast _cast = TacticsCast.Read();
    private readonly TacticsPainter _painter = new(install);
    private readonly ClassicOwnedWorldAssets? _assets = newVegasRoot is null ? null : new(newVegasRoot);
    private readonly HashSet<uint> _facesTaken = [];

    /// <summary>The sprites nobody has made a solid body for.</summary>
    internal SortedSet<string> StillPainted { get; } = new(StringComparer.OrdinalIgnoreCase);

    internal TacticsBody Make(TacticsSoldier soldier, TacticsColours colours)
    {
        var sprite = soldier.Sheet.Sprite;
        bool Has(string name) => name.Equals(sprite, StringComparison.OrdinalIgnoreCase);
        if (_cast.Things.FirstOrDefault(row => Has(row.Sprite)) is { } thing) return new TacticsStillBody(ClassicAuthoredScenery.LoadModel(thing.Model));
        if (_assets is not null && _cast.People.FirstOrDefault(row => row.Sprites.Any(Has)) is { } dressed) return Person(dressed, soldier.Slot);
        if (_assets is not null && _cast.Beasts.FirstOrDefault(row => row.Sprites.Any(Has)) is { } beast) return new TacticsBeastBody(beast, _assets, soldier.Slot);
        StillPainted.Add(sprite);
        return new TacticsPaintedBody(_painter, new(sprite, colours));
    }

    private TacticsHumanBody Person(TacticsDressed dressed, int slot) =>
        new(_assets!.Stranger(dressed.Binding, slot, _facesTaken, _cast.Poses), _assets, _cast, fallsForward: slot % 3 == 0);

    public void Dispose() => _assets?.Dispose();
}
