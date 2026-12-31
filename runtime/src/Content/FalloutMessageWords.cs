using System.Globalization;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

/// <summary>Puts a script's numbers into the places a message leaves for them, written %.0f, %.2f or %g.</summary>
internal static partial class FalloutMessageWords
{
    [GeneratedRegex(@"%(%|(\d*)(?:\.(\d+))?(?:[fgGeE]|l?[di]))", RegexOptions.CultureInvariant)]
    private static partial Regex Places();

    internal static bool Contains(string text) => Places().IsMatch(text);

    internal static string Fill(string text, IReadOnlyList<double> numbers)
    {
        var next = 0;
        return Places().Replace(text, place =>
        {
            if (place.Value == "%%") return "%";
            // A place with no number shows none, as an unset number does.
            var number = next < numbers.Count ? numbers[next] : 0;
            next++;
            var kind = place.Value[^1];
            var digits = place.Groups[3].Success ? int.Parse(place.Groups[3].Value, CultureInfo.InvariantCulture) : 6;
            var words = kind is 'd' or 'i' ? Math.Truncate(number).ToString("F0", CultureInfo.InvariantCulture)
                : kind is 'f' ? number.ToString("F" + digits, CultureInfo.InvariantCulture) : number.ToString("G" + Math.Max(1, digits), CultureInfo.InvariantCulture);
            return int.TryParse(place.Groups[2].Value, out var width) ? words.PadLeft(width) : words;
        });
    }
}
