namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The expression on a particular picture of a dialogue performance. Positive expression is
/// pleasure and negative expression is anger. Mouth shapes use the independent speech clock.
/// </summary>
internal readonly record struct ClassicPortraitExpression(float Mood, float Blink)
{
    internal static ClassicPortraitExpression Frame(string cycle, int picture, int count)
    {
        if (count <= 0 || picture < 0 || picture >= count || cycle.Length < 2)
            throw new InvalidDataException($"No portrait picture {picture} of {count} in {cycle}.");
        var mood = Weight(cycle[0]);
        if (cycle.Length == 2 && cycle[1] != 'p')
        {
            // A reaction plays over its own frame count. Do not switch to the end expression
            // on the first frame, or keep the last expression after its return to neutral.
            var next = Weight(cycle[1]);
            var u = count == 1 ? 1f : (float)picture / (count - 1);
            mood += (next - mood) * (u * u * (3 - 2 * u));
        }
        else if (cycle[1] == 'p' ? cycle.Length != 2 :
            cycle.Length != 3 || cycle[1] != 'f' || !char.IsAsciiDigit(cycle[2]))
            throw new InvalidDataException($"Unrecognized portrait cycle {cycle}.");

        // In the two-picture first idle each mood has an open and a closed picture.
        // Longer first idles are performances of their own.
        var blink = count == 2 && cycle.EndsWith("f1", StringComparison.Ordinal) && picture == 1 ? 1f : 0f;
        return new(mood, blink);
    }

    private static float Weight(char mood) => mood switch
    {
        'n' => 0,
        'g' => 1,
        'b' => -1,
        _ => throw new InvalidDataException($"Unrecognized portrait mood {mood}.")
    };

    internal float Happy => .5f * Math.Max(0, Mood);
    internal float Anger => .8f * Math.Max(0, -Mood);
}
