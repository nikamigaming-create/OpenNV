namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How far each shape of a talking mouth is taken, from 0 to 1. All zero is a mouth at rest.</summary>
internal readonly record struct ClassicMouth(float Open, float Teeth, float Smile, float Lip, float Tongue, float Pressed, float Round, float Small)
{
    /// <summary>The nine pictures the original draws a talking head with: at rest, wide open, teeth, half open smile, lip under teeth,
    /// tongue behind the teeth, pressed shut, round, and small and round.</summary>
    private static readonly ClassicMouth[] Pictures =
    [
        default, new() { Open = 1 }, new() { Teeth = 1 }, new() { Smile = 1 }, new() { Lip = 1 },
        new() { Tongue = 1 }, new() { Pressed = 1 }, new() { Round = 1 }, new() { Small = 1 },
    ];

    internal static ClassicMouth Picture(int number) => Pictures[number];

    // The speaking picture and the expression must be the same exposure.
    // Keep continuous interpolation for unframed speech and untracked audio.
    internal ClassicMouth ForPortrait(int? picture) => picture is { } index ? Picture(index) : this;

    /// <summary>How far the lower jaw is down, for a face that has nothing else to move.</summary>
    internal float Jaw => .95f * Open + .25f * Teeth + .5f * Smile + .12f * Lip + .45f * Tongue + Round + .35f * Small;

    /// <summary>The same under the names that the faces of the later games have for these shapes, and ours with them.</summary>
    internal (string Shape, float Weight)[] Shapes =>
        [("Aah", Open), ("DST", Teeth), ("Ee", Smile), ("FV", Lip), ("Th", Tongue), ("BMP", Pressed), ("Oh", Round), ("OohQ", Small)];

    public static ClassicMouth operator +(ClassicMouth a, ClassicMouth b) => new(a.Open + b.Open, a.Teeth + b.Teeth, a.Smile + b.Smile,
        a.Lip + b.Lip, a.Tongue + b.Tongue, a.Pressed + b.Pressed, a.Round + b.Round, a.Small + b.Small);

    public static ClassicMouth operator *(ClassicMouth mouth, float share) => new(mouth.Open * share, mouth.Teeth * share, mouth.Smile * share,
        mouth.Lip * share, mouth.Tongue * share, mouth.Pressed * share, mouth.Round * share, mouth.Small * share);
}
