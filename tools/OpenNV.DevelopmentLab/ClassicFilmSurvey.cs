using System.Runtime.InteropServices;
using System.Security.Cryptography;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Interplay;

/// <summary>Decodes every film of an installed classic game from its first picture to its last and says how it is made.</summary>
internal static class ClassicFilmSurvey
{
    internal static int Run(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = Open(install, campaign);
        var failed = 0;
        var films = source.EffectiveLogicalPaths("art/cuts/", ".mve").Select(path => Path.GetFileNameWithoutExtension(path)).Order().ToArray();
        foreach (var name in films)
        {
            try { Console.WriteLine(Describe(ClassicFilm.Load(source, campaign, name))); }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                failed++;
                Console.WriteLine($"{name}: {error.Message}");
            }
        }
        Console.WriteLine($"OPENNV_CLASSIC_FILMS campaign={campaign} films={films.Length} failed={failed}");
        return films.Length > 0 && failed == 0 ? 0 : 1;
    }

    /// <summary>
    /// Writes a fingerprint of every picture and of the whole sound, to be held against another decoder's.
    /// No picture leaves the installation.
    /// </summary>
    internal static int Fingerprint(string install, string campaign, string name, string output)
    {
        using IFalloutClassicOwnedSource source = Open(install, campaign);
        using var movie = new InterplayMovie(ClassicFilm.Load(source, campaign, name).File);
        using var lines = new StreamWriter(new FileStream(output, FileMode.CreateNew));
        using var sound = IncrementalHash.CreateHash(HashAlgorithmName.MD5);
        var samples = 0L;
        while (movie.NextPicture())
        {
            lines.WriteLine($"{movie.PictureCount} {Convert.ToHexStringLower(MD5.HashData(Colored(movie)))}");
            sound.AppendData(MemoryMarshal.AsBytes<short>(movie.Sound));
            samples += movie.Sound.Length;
        }
        lines.WriteLine($"sound {samples} {Convert.ToHexStringLower(sound.GetHashAndReset())}");
        return 0;
    }

    private static string Describe(ClassicFilm film)
    {
        var clock = System.Diagnostics.Stopwatch.StartNew();
        using var reel = new ClassicFilmReel(film);
        var (pictures, loudest, size, length) = (0, 0, "", TimeSpan.Zero);
        while (!reel.Ended)
        {
            if (reel.Next() is not { } picture)
            {
                Thread.Yield();
                continue;
            }
            using (picture)
            {
                pictures++;
                size = $"{picture.Width}x{picture.Height}";
                length = picture.Ends;
                foreach (var sample in picture.Sound) loudest = Math.Max(loudest, Math.Abs((int)sample));
            }
        }
        var sound = reel.SoundFormat is { } format ? $"{format.SampleRate}x{format.Channels} loudest={loudest}" : "none";
        return $"{film.Name}: {size} pictures={pictures} seconds={length.TotalSeconds:0.0} bytes={film.File.Length} sound={sound} " +
            $"subtitles={film.Subtitles.Count} fades={film.Fades.Count} milliseconds={clock.Elapsed.TotalMilliseconds / pictures:0.00}";
    }

    private static byte[] Colored(InterplayMovie movie)
    {
        var picture = movie.Picture;
        var colors = new byte[picture.Length * 3];
        for (var index = 0; index < picture.Length; index++)
            for (var channel = 0; channel < 3; channel++)
            {
                var level = movie.Palette[picture[index] * 3 + channel];
                colors[index * 3 + channel] = (byte)(level << 2 | level >> 4);
            }
        return colors;
    }

    private static IFalloutClassicOwnedSource Open(string install, string campaign) => campaign switch
    {
        "fallout-1" => Fallout1OwnedContentSource.LoadInstall(install),
        "fallout-2" => Fo2NativeOwnedSource.LoadInstall(install),
        _ => throw new ArgumentException("The campaign is fallout-1 or fallout-2."),
    };
}
