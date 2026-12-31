using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Formats.Interplay;

/// <summary>Films made up byte by byte here, and what the reader has to show and sound for each.</summary>
internal static class ClassicFilmProbe
{
    private const int Side = 8;

    internal static void Run()
    {
        DrawsEveryBlock();
        CopiesFromBothPictures();
        KeepsPictureSoundAndPaletteTogether();
        UnwindsAheadOfTheScreen();
        RefusesWhatItDoesNotKnow();
        ReadsWhatLiesOverThePictures();
        ReadsTheCredits();
        Console.WriteLine("OPENNV_CLASSIC_FILM_PASS blocks=true copies=true palette=true sound=true timing=true restart=true reel=true subtitles=true fades=true names=true credits=true invalidRejected=true fixture=true playback=false");
    }

    private static void ReadsTheCredits()
    {
        ClassicCredit[] expected =
        [
            new(ClassicCreditKind.Part, "MAKING"), new(ClassicCreditKind.Name, ""), new(ClassicCreditKind.Role, "Smith"),
            new(ClassicCreditKind.Name, "A. Person"), new(ClassicCreditKind.Name, "B # Person"),
        ];
        if (!ClassicCredit.Read("#MAKING\r\n\r\n@ Smith \r\nA. Person\r\nB # Person\r\n\r\n\r\n").SequenceEqual(expected))
            throw new InvalidOperationException("The credits lost a line, a gap or what a line is.");
    }

    private static void DrawsEveryBlock()
    {
        // Two colours: one pixel a bit, lowest bit first, then two by two pixels a bit.
        Block(0x7, [1, 2, 0b0000_0001, 0, 0, 0, 0, 0, 0, 0b1000_0000], (x, y) => (x, y) is (0, 0) or (7, 7) ? 2 : 1);
        Block(0x7, [2, 1, 0b0000_0001, 0b1000_0000], (x, y) => (x / 2, y / 2) is (0, 0) or (3, 3) ? 1 : 2);

        // Two colours for each quarter, down the left side first; for each half side by side; for each half one above the other.
        Block(0x8, [1, 2, 1, 0, 3, 4, 1, 0, 5, 6, 1, 0, 7, 8, 1, 0], (x, y) => Quarter(x, y) * 2 + (x % 4 + y % 4 == 0 ? 2 : 1));
        Block(0x8, [2, 1, 1, 0, 0, 0, 3, 4, 1, 0, 0, 0], (x, y) => x < 4 ? (x + y == 0 ? 1 : 2) : (x == 4 && y == 0 ? 4 : 3));
        Block(0x8, [2, 1, 1, 0, 0, 0, 4, 3, 1, 0, 0, 0], (x, y) => y < 4 ? (x + y == 0 ? 1 : 2) : (x == 0 && y == 4 ? 3 : 4));

        // Four colours for the block, in cells of 1x1, 2x2, 2x1 and 1x2 pixels.
        const byte firstFour = 0b11_10_01_00;
        Block(0x9, [1, 2, 3, 4, firstFour, .. new byte[15]], (x, y) => y == 0 && x < 4 ? x + 1 : 1);
        Block(0x9, [1, 2, 4, 3, firstFour, 0, 0, 0], (x, y) => y < 2 ? new[] { 1, 2, 4, 3 }[x / 2] : 1);
        Block(0x9, [2, 1, 3, 4, firstFour, 0, 0, 0, 0, 0, 0, 0], (x, y) => y == 0 ? new[] { 2, 1, 3, 4 }[x / 2] : 2);
        Block(0x9, [2, 1, 4, 3, firstFour, 0, 0, 0, 0, 0, 0, 0], (x, y) => y < 2 && x < 4 ? new[] { 2, 1, 4, 3 }[x] : 2);

        // Four colours for each quarter and each half.
        byte[] Part(int first) => [(byte)first, (byte)(first + 1), (byte)(first + 2), (byte)(first + 3), firstFour, 0, 0, 0];
        Block(0xa, [.. Part(1), .. Part(5), .. Part(9), .. Part(13)], (x, y) => Quarter(x, y) * 4 + 1 + (y % 4 == 0 ? x % 4 : 0));
        Block(0xa, [2, 1, 3, 4, firstFour, 0, 0, 0, 0, 0, 0, 0, 5, 6, 7, 8, firstFour, 0, 0, 0, 0, 0, 0, 0],
            (x, y) => x < 4 ? (y == 0 ? new[] { 2, 1, 3, 4 }[x] : 2) : (y == 0 ? x + 1 : 5));
        Block(0xa, [2, 1, 3, 4, firstFour, 0, 0, 0, 0, 0, 0, 0, 6, 5, 7, 8, firstFour, 0, 0, 0, 0, 0, 0, 0],
            (x, y) => (x < 4, y) switch { (true, 0) => new[] { 2, 1, 3, 4 }[x], (true, 4) => new[] { 6, 5, 7, 8 }[x], _ => y < 4 ? 2 : 6 });

        // Whole pixels of three sizes, one colour, and two colours in turn.
        Block(0xb, Counting(64), (x, y) => y * 8 + x);
        Block(0xc, Counting(16), (x, y) => y / 2 * 4 + x / 2);
        Block(0xd, Counting(4), (x, y) => y / 4 * 2 + x / 4);
        Block(0xe, [9], (_, _) => 9);
        Block(0xf, [3, 4], (x, y) => 3 + (x + y) % 2);
    }

    // Quarters are written down the left side, then down the right.
    private static int Quarter(int x, int y) => x / 4 * 2 + y / 4;

    private static void Block(int encoding, byte[] data, Func<int, int, int> expected)
    {
        using var movie = new InterplayMovie(new FilmWriter().Start(Side, Side).Picture([encoding], data, swap: false).End());
        Require(movie.NextPicture(), "a picture");
        for (var y = 0; y < Side; y++)
            for (var x = 0; x < Side; x++)
                Require(movie.Picture[y * Side + x] == expected(x, y), $"block 0x{encoding:x} at {x},{y}");
        Require(!movie.NextPicture(), "one picture only");
    }

    private static void CopiesFromBothPictures()
    {
        // Two blocks wide and two high. Every block of the first picture has a colour of its own.
        var film = new FilmWriter().Start(16, 16)
            .Picture([0xe, 0xe, 0xe, 0xe], [1, 2, 3, 4], swap: false)
            // The same place of the last picture; eight to the left in it; eight up in it; and by any distance.
            .Picture([0x0, 0x4, 0x4, 0x5], [0x80, 0x08, unchecked((byte)-8), unchecked((byte)-8)], swap: true)
            // Untouched, so what this place held two pictures ago; then three new blocks.
            .Picture([0x1, 0xe, 0xe, 0xe], [6, 7, 8], swap: true)
            // Copied within the picture being drawn: what is new to the left and above.
            .Picture([0xe, 0x3, 0x3, 0x3], [9, 0, 70, 0], swap: true)
            // Copied from what still lies ahead there, which is two pictures old.
            .Picture([0x2, 0xe, 0xe, 0xe], [0, 1, 2, 3], swap: true)
            .End();
        using var movie = new InterplayMovie(film);
        Colors(movie, 1, 2, 3, 4);
        Colors(movie, 1, 1, 1, 1);
        Colors(movie, 1, 6, 7, 8);
        Colors(movie, 9, 9, 9, 9);
        Colors(movie, 6, 1, 2, 3);
    }

    private static void Colors(InterplayMovie movie, params int[] expected)
    {
        Require(movie.NextPicture(), "another picture");
        for (var block = 0; block < expected.Length; block++)
        {
            var corner = block / 2 * Side * movie.Width + block % 2 * Side;
            Require(movie.Picture[corner] == expected[block] && movie.Picture[corner + 7 * movie.Width + 7] == expected[block],
                $"block {block} of picture {movie.PictureCount}");
        }
    }

    private static void KeepsPictureSoundAndPaletteTogether()
    {
        // Ten pictures a second and a hundred samples a second: ten samples lie under each picture.
        var film = new FilmWriter().Start(Side, Side, microseconds: 100_000).StartSound(rate: 100)
            .Sound(first: 100, steps: [1, 2, 255, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
            .Palette(first: 2, [63, 0, 10])
            .Picture([0xe], [2], swap: false)
            .Silence(samples: 4)
            .Repeat()
            // The sound begins again here, and whatever waited is dropped.
            .Sound(first: 5, steps: [0, 0, 0])
            .StartSound(rate: 100)
            .Sound(first: -7, steps: [])
            .Repeat()
            .End();
        using var movie = new InterplayMovie(film);
        Require(movie.NextPicture() && movie.PictureTime == TimeSpan.FromMilliseconds(100), "the time of a picture");
        Require(movie.Palette[..9].SequenceEqual(new byte[] { 0, 0, 0, 0, 0, 0, 63, 0, 10 }), "the palette");
        Require(movie.Sound.SequenceEqual(new short[] { 100, 101, 103, 102, 102, 102, 102, 102, 102, 102 }), "the first sound");
        Require(movie.NextPicture() && movie.Picture[0] == 2, "a repeated picture");
        Require(movie.Sound.SequenceEqual(new short[] { 102, 102, 102, 102, 102, 0, 0, 0, 0, 0 }), "sound across two pieces, then silence");
        Require(movie.NextPicture() && movie.Sound[0] == -7 && movie.Sound.Skip(1).All(sample => sample == 0), "sound begun again");
        Require(!movie.NextPicture() && movie.PictureCount == 3, "the end");
    }

    private static void UnwindsAheadOfTheScreen()
    {
        var writer = new FilmWriter().Start(Side, Side).Palette(first: 1, [63, 32, 0]);
        for (var picture = 0; picture < 20; picture++) writer.Picture([0xe], [(byte)(picture % 2)], swap: true);
        var film = new ClassicFilm("made up", writer.End(), ClassicFilmSubtitles.Parse(""), ClassicFilmFades.Parse(""), [], Music: null);
        using (var reel = new ClassicFilmReel(film))
        {
            for (var number = 1; number <= 20; number++)
            {
                ClassicFilmPicture? picture;
                while ((picture = reel.Next()) is null) Thread.Yield();
                using (picture)
                {
                    Require(picture.Number == number && picture.Ends == number * TimeSpan.FromMilliseconds(100), "the order of pictures");
                    Require(picture.Rgba[..4].SequenceEqual(number % 2 == 0 ? new byte[] { 255, 130, 0, 255 } : [0, 0, 0, 255]), "full colour");
                }
            }
            while (!reel.Ended) Thread.Yield();
            Require(reel.SoundFormat is null, "a silent film");
        }
        // Skipped with most of it still to come.
        new ClassicFilmReel(film).Dispose();
        using var torn = new ClassicFilmReel(film with { File = film.File[..^8] });
        Throws<InvalidDataException>(() =>
        {
            while (!torn.Ended) torn.Next()?.Dispose();
        });
    }

    private static void RefusesWhatItDoesNotKnow()
    {
        var whole = new FilmWriter().Start(Side, Side).Picture([0xe], [1], swap: false).End();
        Reject(whole[1..]);
        Reject(whole[..^6]);
        Reject(whole[..^3]);
        Reject(whole[..^8]);
        Reject(new FilmWriter().Start(Side, Side).Picture([0x6], [], swap: false).End());
        Reject(new FilmWriter().Start(Side, Side).Picture([0xb], [1, 2, 3], swap: false).End());
        Reject(new FilmWriter().Start(Side, Side).Picture([0x2], [0], swap: false).End());
        Reject(new FilmWriter().Picture([0xe], [1], swap: false).End());
        Reject(new FilmWriter().Start(Side, Side).Unknown().End());
        Throws<NotSupportedException>(() => ClassicFilms.Name("fallout-1", 14));
        Throws<NotSupportedException>(() => ClassicFilms.Name("fallout-2", -1));
        Throws<InvalidDataException>(() => ClassicFilmSubtitles.Parse("no number"));
        Throws<InvalidDataException>(() => ClassicFilmFades.Parse("[info]\ntotal_effects=2\neffect_frames=5\n"));
    }

    private static void ReadsWhatLiesOverThePictures()
    {
        Require(ClassicFilms.Name("fallout-1", 5) == ClassicFilms.NewGame("fallout-1"), "the first game's new game film");
        Require(ClassicFilms.Name("fallout-2", 2) == ClassicFilms.NewGame("fallout-2"), "the second game's new game film");

        var subtitles = ClassicFilmSubtitles.Parse("3: Made up: a line.\r\n\r\n10:\r\n12:Another.\r\n");
        Require(subtitles.At(2) == "" && subtitles.At(3) == "Made up: a line." && subtitles.At(9) == "Made up: a line.", "a subtitle");
        Require(subtitles.At(10) == "" && subtitles.At(500) == "Another.", "the subtitles after it");

        var fades = ClassicFilmFades.Parse("""
            [info]          ; a remark
            total_effects=2
            effect_frames=10,30
            [10]
            fade_type=in
            fade_color=0,0,0
            fade_steps=4
            [30]
            fade_type=out
            fade_color=63,0,0
            fade_steps=10
            """);
        Require(fades.At(9).Amount == 0 && fades.At(10).Amount == 1 && fades.At(12).Amount == .5f && fades.At(14).Amount == 0, "a fade in");
        Require(fades.At(35) == new ClassicFilmShade(1, 0, 0, .5f) && fades.At(99).Amount == 1, "a fade out that stays");
        Require(ClassicFilmFades.Parse("").At(1).Amount == 0, "no fades");
    }

    private static byte[] Counting(int count) => [.. Enumerable.Range(0, count).Select(value => (byte)value)];

    private static void Reject(byte[] film) => Throws<Exception>(() =>
    {
        using var movie = new InterplayMovie(film);
        while (movie.NextPicture()) { }
    });

    private static void Throws<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (Exception error) when (error is T and (InvalidDataException or NotSupportedException)) { return; }
        throw new Exception("A film that cannot be right was taken.");
    }

    private static void Require(bool holds, string what)
    {
        if (!holds) throw new Exception("The film reader is wrong about " + what + ".");
    }

    /// <summary>Writes a film instruction by instruction, each picture in a chunk of its own.</summary>
    private sealed class FilmWriter
    {
        private readonly List<byte> _film = [.. "Interplay MVE File\u001a\0"u8, .. Words(0x1a, 0x100, 0x1133)];
        private readonly List<byte> _chunk = [];

        internal FilmWriter Start(int width, int height, int microseconds = 100_000) => this
            .Add(0x02, 0, [.. BitConverter.GetBytes(microseconds / 8), .. Words(8)])
            .Add(0x05, 2, Words(width / Side, height / Side, 1, 0));

        internal FilmWriter StartSound(int rate) => Add(0x03, 1, Words(0, 0b110, rate, 0, 0));

        internal FilmWriter Sound(short first, byte[] steps) =>
            Add(0x08, 0, [.. Words(0, 1, (steps.Length + 1) * sizeof(short)), .. BitConverter.GetBytes(first), .. steps]);

        internal FilmWriter Silence(int samples) => Add(0x09, 0, Words(0, 1, samples * sizeof(short)));

        internal FilmWriter Palette(int first, byte[] colors) => Add(0x0c, 0, [.. Words(first, colors.Length / 3), .. colors]);

        internal FilmWriter Picture(int[] encodings, byte[] data, bool swap)
        {
            var map = new byte[(encodings.Length + 1) / 2];
            for (var block = 0; block < encodings.Length; block++) map[block / 2] |= (byte)(encodings[block] << block % 2 * 4);
            return Add(0x0f, 0, map).Add(0x11, 0, [.. Words(0, 0, 0, 0, 0, 0, swap ? 1 : 0), .. data]).Repeat();
        }

        internal FilmWriter Repeat()
        {
            Add(0x07, 0, Words(0, 0)).Add(0x01, 0, []);
            _film.AddRange([.. Words(_chunk.Count, 3), .. _chunk]);
            _chunk.Clear();
            return this;
        }

        internal FilmWriter Unknown() => Add(0x55, 0, []);

        internal byte[] End()
        {
            Add(0x00, 0, []);
            return [.. _film, .. Words(_chunk.Count, 5), .. _chunk];
        }

        private FilmWriter Add(byte kind, byte version, byte[] payload)
        {
            _chunk.AddRange([.. Words(payload.Length), kind, version, .. payload]);
            return this;
        }

        private static byte[] Words(params int[] values) => [.. values.SelectMany(value => BitConverter.GetBytes((ushort)value))];
    }
}
