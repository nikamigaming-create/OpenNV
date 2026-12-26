using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Knows how people hold and use what the game puts into their hands.</summary>
internal sealed class TacticsHandling
{
    private const string Folder = "meshes/characters/_male/";

    private readonly TacticsLooks _looks;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly Dictionary<TacticsDeed, ClassicMove> _moves;
    private readonly Dictionary<string, Dictionary<TacticsDeed, ClassicMove>> _holds;

    internal ClassicBodyPose Flinch { get; }

    /// <summary>The postures the owned game has no clips for.</summary>
    internal IReadOnlyDictionary<string, ClassicBodyPose> Poses { get; }

    internal TacticsHandling(TacticsLooks looks, ClassicOwnedWorldAssets assets)
    {
        (_looks, _assets) = (looks, assets);
        _moves = Clips(looks.Rows.Moves);
        _holds = looks.Rows.Holds.ToDictionary(hold => hold.Key, hold => Clips(hold.Value.Moves));
        Poses = looks.Rows.Poses.ToDictionary(pose => pose.Key, pose => new ClassicBodyPose(pose.Value.Bones, Move: pose.Value.Move));
        Flinch = Poses["flinch"];
    }

    /// <summary>Teaches somebody what they can do with any weapon or with none.</summary>
    internal void Teach(ClassicPlayerBody body) => body.Learn(_moves.Values);

    /// <summary>Puts something into somebody's hands. Says what it is when nobody has a model of it, and then the hands stay empty.</summary>
    internal string? Fill(ClassicPlayerBody body, TacticsGear? gear)
    {
        body.EmptyHands();
        if (gear is not { Kind: { Weapon: not null, Sprite.Length: > 0 } kind }) return null;
        if (_looks.Of(kind.Sprite) is not TacticsArmsLook look) return kind.Name;
        body.BindHeldItem(_assets.NewVegas, Item(look), _assets.OwnWeapon);
        if (!_holds.TryGetValue(look.Hold, out var moves)) return null;
        body.Lying = _looks.Rows.Holds[look.Hold].Lying switch
        {
            TacticsLying.Aims => ClassicLying.Aims,
            TacticsLying.OneHand => ClassicLying.OneHand,
            _ => ClassicLying.OnElbows,
        };
        body.Learn(moves.Values);
        return null;
    }

    internal ClassicMove? MoveFor(TacticsDeed deed, TacticsGear? gear) =>
        gear is not null && _looks.Of(gear.Kind.Sprite) is TacticsArmsLook look && _holds.TryGetValue(look.Hold, out var moves) && moves.TryGetValue(deed, out var move) ? move : _moves.GetValueOrDefault(deed);

    /// <summary>The old games' number for something we have no clip of. Null when it cannot be shown at all.</summary>
    internal int? ActFor(TacticsDeed deed) => _looks.Rows.Acts.TryGetValue(deed, out var number) ? number : null;

    private ClassicHeldItem Item(TacticsArmsLook look) => _looks.Rows.Holds.TryGetValue(look.Hold, out var hold)
        ? new(0, 0, look.Model, Folder + hold.Aim, "Weapon", hold.Grip is null ? null : Folder + hold.Grip)
        : new(0, 0, look.Model, null, "Bip01 R Hand", At: look.At, Size: look.Size, Covers: look.Covers);

    private static Dictionary<TacticsDeed, ClassicMove> Clips(Dictionary<TacticsDeed, TacticsMove> rows) =>
        rows.ToDictionary(row => row.Key, row => new ClassicMove(Folder + row.Value.Clip, row.Value.From, row.Value.To, row.Value.Times, row.Value.InPlace));
}
