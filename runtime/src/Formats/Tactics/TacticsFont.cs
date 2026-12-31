using System.Text;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>Where a letter stands in the strip of its font.</summary>
internal readonly record struct TacticsLetter(int Left, int Width);

/// <summary>The letters of a font. They stand side by side in one picture, each between two magenta lines, in the order a western Windows has them from the blank on.</summary>
internal sealed class TacticsFont
{
    private const int FirstLetter = 32;

    private readonly Dictionary<char, TacticsLetter> _letters = [];

    private TacticsFont(int height, int gap) => (Height, Gap) = (height, gap);

    internal int Height { get; }
    /// <summary>How many clear dots follow every letter.</summary>
    internal int Gap { get; }
    internal int Count => _letters.Count;

    /// <summary>What the font lacks is shown as a question mark.</summary>
    internal TacticsLetter this[char sign] => _letters.TryGetValue(sign, out var letter) ? letter : _letters['?'];

    internal int WidthOf(string text) => text.Sum(sign => this[sign].Width + Gap);

    internal static TacticsFont Read(TacticsPicture strip, int gap)
    {
        var font = new TacticsFont(strip.Height, gap);
        var lines = Enumerable.Range(0, strip.Width).Where(column => IsMagenta(strip, column)).ToArray();
        var signs = CodePagesEncodingProvider.Instance.GetEncoding(1252)!.GetString([.. Enumerable.Range(FirstLetter, byte.MaxValue + 1 - FirstLetter).Select(sign => (byte)sign)]);
        for (var number = 0; number + 1 < lines.Length && number < signs.Length; number++)
            font._letters[signs[number]] = new(lines[number] + 1, lines[number + 1] - lines[number] - 1);
        return font._letters.ContainsKey('?') ? font : throw new InvalidDataException("A font has too few letters.");
    }

    private static bool IsMagenta(TacticsPicture strip, int column) => strip.Rgba.AsSpan(column * 4, 3) is [255, 0, 255];
}
