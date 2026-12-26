using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>One movement as the game times it.</summary>
/// <param name="Metres">How far it brings the body.</param>
internal sealed record TacticsMotion(string Name, double Seconds, IReadOnlyList<(double At, TacticsMoment What)> Moments, float Metres);

/// <summary>How long everything takes that a sprite can do, and when in it something happens. Our bodies keep that time, whatever they look like.</summary>
internal sealed class TacticsMotions
{
    private const double PicturesPerSecond = 10;
    // Long enough for the sprite that can do the most, and far less than its pictures.
    private const int BytesBeforePictures = 1 << 17;
    // The signs between the pictures.
    private const int LeftFoot = -40, RightFoot = -41, BlowLands = -42, ShotLeaves = -43, MakesSound = -44, TakesUp = -45;

    private readonly IReadOnlyList<TacticsMotion> _all;

    private TacticsMotions(IReadOnlyList<TacticsMotion> all) => _all = all;

    /// <summary>For a body the game has no picture of.</summary>
    internal static TacticsMotions None { get; } = new([]);

    internal static TacticsMotions Of(TacticsInstall install, string sprite) =>
        Of(TacticsSprite.ReadBeginning(new(install.ReadBeginning(sprite, BytesBeforePictures), sprite)));

    internal static TacticsMotions Of(TacticsSprite sprite) => new([.. sprite.Sequences.Select(Time)]);

    /// <summary>The first of these movements that the sprite knows. A star at the end of a name stands for anything.</summary>
    internal TacticsMotion? Find(params IReadOnlyList<string> names)
    {
        foreach (var name in names)
            if (_all.FirstOrDefault(motion => IsCalled(motion, name)) is { } found) return found;
        return null;
    }

    private static bool IsCalled(TacticsMotion motion, string name) => name.EndsWith('*')
        ? motion.Name.StartsWith(name[..^1], StringComparison.OrdinalIgnoreCase)
        : motion.Name.Equals(name, StringComparison.OrdinalIgnoreCase);

    private static TacticsMotion Time(TacticsSequence sequence)
    {
        var moments = new List<(double, TacticsMoment)>();
        var pictures = 0;
        foreach (var step in sequence.Steps)
        {
            if (step >= 0) pictures++;
            else if (MomentOf(step) is { } moment) moments.Add((pictures / PicturesPerSecond, moment));
        }
        return new(sequence.Name, pictures / PicturesPerSecond, moments, sequence.Metres);
    }

    private static TacticsMoment? MomentOf(int sign) => sign switch
    {
        LeftFoot => TacticsMoment.LeftStep,
        RightFoot => TacticsMoment.RightStep,
        BlowLands => TacticsMoment.Hit,
        ShotLeaves => TacticsMoment.Shot,
        MakesSound => TacticsMoment.Sound,
        TakesUp => TacticsMoment.PickedUp,
        _ => null,
    };
}
