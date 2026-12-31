using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A door has to be a way through, a listed picture a thing somebody can build, and a stranger nobody we know.</summary>
internal static class ClassicWallProbe
{
    private static readonly string[] Kinds = ["arch", "doorway", "hatch", "portal", "bay", "pane", "brace", "louvres", "signal", "logs", "gate", "wheel", "window",
        "post", "corner", "lamps ahead", "lamps behind", "slots", "slot", "pier", "column", "entrance", "house door", "shop front", "shop window", "shutter", "lift door", "round door", "glass", "bunker door", "breach", "great gate", "porch", "round window"];

    internal static void Run()
    {
        foreach (var kind in Kinds) Open(ClassicWallFeature.Of(kind, .4f, alongX: true));
        Listed();
        Strangers();
    }

    // The faces of a wall cover all of it but its holes, and never reach into one.
    private static void Open(ClassicWallFeature feature)
    {
        const float from = -3, to = 4, high = 2.6f, area = (to - from) * high;
        var lines = ClassicWallSkin.Lines(from, to, .3f, feature.Holes);
        float covered = 0, missing = 0;
        foreach (var patch in ClassicWallSkin.Patches(lines, feature.Holes, 0, high, .4f))
        {
            float a = lines[patch.Line], b = lines[patch.Line + 1], middle = (a + b) / 2, up = (patch.LowA + patch.LowB + patch.HighA + patch.HighB) / 4;
            covered += (b - a) * (patch.HighA - patch.LowA + patch.HighB - patch.LowB) / 2;
            if (feature.Holes.Any(hole => middle > hole.From && middle < hole.To && up > hole.Low(middle) + .01f && up < hole.High(middle) - .01f))
                throw new InvalidDataException($"A {feature.Kind} is walled up.");
        }
        foreach (var hole in feature.Holes)
            for (var line = 0; line + 1 < lines.Count; line++)
                if ((lines[line] + lines[line + 1]) / 2 is var middle && middle > hole.From && middle < hole.To)
                    missing += (lines[line + 1] - lines[line]) * (hole.High(lines[line]) - hole.Low(lines[line]) + hole.High(lines[line + 1]) - hole.Low(lines[line + 1])) / 2;
        if (Math.Abs(covered + missing - area) > .01f) throw new InvalidDataException($"The wall round a {feature.Kind} covers {covered:0.00} of {area - missing:0.00} square metres.");
        if (feature.Door && !feature.Holes.Any(hole => hole.Low(hole.Middle) < .15f && hole.High(hole.Middle) > 1.95f && hole.To - hole.From > .9f))
            throw new InvalidDataException($"Nobody can walk through a {feature.Kind}.");
    }

    private static void Listed()
    {
        var folder = AppContext.BaseDirectory;
        while (!File.Exists(Path.Combine(folder, "runtime", "config", "classic-town-walls-v1.json")))
            folder = Path.GetDirectoryName(folder) ?? throw new FileNotFoundException("The list of town walls is absent.");
        var recipe = JsonSerializer.Deserialize<ClassicTownWallRecipe>(File.ReadAllText(Path.Combine(folder, "runtime", "config", "classic-town-walls-v1.json")))!;
        foreach (var wall in recipe.Walls)
        {
            if (wall.Pieces is not null && !wall.Listed) throw new InvalidDataException($"Nobody reads the pieces of {wall.Pattern}.");
            foreach (var piece in wall.Pieces ?? [])
                if (piece.Kind is { } kind && kind != ClassicWallPiece.Above) ClassicWallFeature.Of(kind, 0, alongX: false);
        }
        var kit = JsonSerializer.Deserialize<ClassicInteriorRecipe>(File.ReadAllText(Path.Combine(folder, "runtime", "config", "classic-interior-kit-v1.json")))!;
        if (kit.Bindings.FirstOrDefault(binding => binding.Carved is { } carved && !ClassicCarvedPost.Knows(carved)) is { } strange) throw new InvalidDataException($"Nobody carves a {strange.Carved} for {strange.Art}.");
    }

    private static void Strangers()
    {
        static float Apart(IReadOnlyDictionary<string, float> one, IReadOnlyDictionary<string, float> two) => MathF.Sqrt(one.Sum(row => MathF.Pow(row.Value - two[row.Key], 2)));
        var crowd = Enumerable.Range(0, 200).Select(number => ClassicFaceShape.Invented($"stranger {number}")).ToArray();
        if (Apart(crowd[7], ClassicFaceShape.Invented("stranger 7")) != 0) throw new InvalidDataException("Somebody has changed their face.");
        if (crowd.Any(face => face.Keys.Any(word => !ClassicFaceShape.Knows(word)) || face.Values.Any(amount => Math.Abs(amount) > 5))) throw new InvalidDataException("A stranger is a caricature.");
        for (var one = 0; one < crowd.Length; one++)
            for (var two = one + 1; two < crowd.Length; two++)
                if (Apart(crowd[one], crowd[two]) < 3) throw new InvalidDataException("Two strangers look the same.");
        if (ClassicFaceShape.Invented("stranger 7", ghoul: true)["CheeksHollow"] < 4) throw new InvalidDataException("A ghoul is too well fed.");
    }
}
