using OpenNV.Runtime.Formats.Tactics;
using static SmallFiles;

/// <summary>Reads a small font made here and lays texts with it.</summary>
internal static class WrittenLetters
{
    private const int LastSign = '~', Gap = 1;

    internal static void Check()
    {
        var font = TacticsFont.Read(Strip(LastSign - ' ' + 1), Gap);
        // Every letter is as wide as its place in the font says: blank 1, exclamation mark 2, and so on up to four, and then again.
        Expect(font['!'] == new TacticsLetter(3, 2) && font.Count == LastSign - ' ' + 1, "where a letter stands");
        Expect(font['\u4e00'] == font['?'], "a sign the font lacks");
        Expect(font.WidthOf("! ") == 2 + 1 + 2 * Gap, "how wide a word is");
        Refused(() => TacticsFont.Read(Strip(3), Gap));
        CheckRows(font);
        CheckColours(font);
    }

    private static void CheckRows(TacticsFont font)
    {
        var word = font.WidthOf("aaa");
        Expect(Words(TacticsWriting.Lay("aaa aaa aaa", font, 2 * word + font.WidthOf(" "))) is ["aaa aaa", "aaa"], "a row ends at a blank");
        Expect(Words(TacticsWriting.Lay("aaaaaa", font, word)) is ["aaa", "aaa"], "a word that is too long is cut");
        Expect(Words(TacticsWriting.Lay("aaa\n\naaa", font, word)) is ["aaa", "", "aaa"], "an empty row stays");
        var centred = TacticsWriting.Lay("<Jc>aaa", font, 3 * word);
        Expect(centred is [[{ Left: var left }]] && left == word && TacticsWriting.WidthOf(centred, font) == 2 * word, "a row in the middle");
    }

    private static void CheckColours(TacticsFont font)
    {
        var rows = TacticsWriting.Lay("a<Cr>b<C->c<rgb:1,2,3>d<b+>e<b->~Fg <cough>", font, int.MaxValue);
        Expect(Words(rows) is ["abcdeFg <cough>"] && rows[0].Select(run => run.Text).SequenceEqual(["a", "b", "c", "d", "eF", "g <cough>"]), "signs are not written, and a word that only looks like one is");
        Expect(rows[0].Select(run => run.Ink).SequenceEqual([null, new(252, 0, 0), null, new(1, 2, 3), TacticsWriting.KeyInk, null]), "colours and keys");
    }

    private static string[] Words(IReadOnlyList<IReadOnlyList<TacticsRun>> rows) => [.. rows.Select(row => string.Concat(row.Select(run => run.Text)))];

    /// <summary>One row of dots with so many letters between magenta lines.</summary>
    private static TacticsPicture Strip(int letters)
    {
        byte[] line = [255, 0, 255, 255], ink = [255, 255, 255, 255];
        var dots = new List<byte>(line);
        for (var letter = 0; letter < letters; letter++)
        {
            for (var column = 0; column <= letter % 4; column++) dots.AddRange(ink);
            dots.AddRange(line);
        }
        return new(dots.Count / 4, 1, [.. dots]);
    }
}
