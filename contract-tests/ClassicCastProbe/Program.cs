using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;

// Without arguments the written cast is checked by itself. With the folders of the owned Fallout, Fallout 2 and Fallout: New Vegas,
// in that order, it is also checked against the people, scripts, faces and clothes those games really have.
if (args.Length is not (0 or 3)) throw new ArgumentException("Give no folders, or those of Fallout, Fallout 2 and Fallout: New Vegas.");

Written.Check(ClassicPeople.Known);
RecordedSpeech.MixedLine();
Console.WriteLine($"OPENNV_CLASSIC_CAST_PASS people={ClassicPeople.Known.Count} unique=true voices=match words=known");
if (args.Length == 0) return;

InTheirGame.Check(Fallout1OwnedContentSource.LoadInstall(args[0]), "fallout-1", companion: "ian");
InTheirGame.Check(Fo2NativeOwnedSource.LoadInstall(args[1]), "fallout-2", companion: "kcsulik");
Wardrobe.Check(args[2]);

internal static class Written
{
    private static readonly string[] Ages = ["child", "young", "adult", "old"];

    /// <summary>Everybody with a talking head and everybody who can travel along and speaks. No two of them may sound the same.</summary>
    private static readonly Dictionary<string, string[]> Prominent = new()
    {
        ["fallout-1"] = ["aradesh", "butch", "cabbot", "decker", "gizmo", "harold", "harry", "ian", "jain", "katja", "killian", "laura", "loxley", "lt",
            "master", "maxson", "morph", "nicole", "over", "rhombus", "set", "tandi", "tycho", "vree"],
        ["fallout-2"] = ["ahelder", "ahhakun", "ccdrill", "ccgguard", "cck9", "dcvic", "gcharold", "gclenny", "gcpacoff", "hcmarcus", "kcsulik", "mcdavin",
            "mcmiria", "nhmyron", "ocgoris", "qcfrank", "qhprzrch", "shtandi", "vccasidy", "vclynett", "wcbrnbot"],
    };

    internal static void Check(IReadOnlyList<ClassicPerson> people)
    {
        Require(people.Count > 0, "The cast is empty.");
        var voices = VoiceSexes();
        foreach (var person in people)
        {
            var name = $"{person.Campaign}/{person.Script}";
            Require(person.Campaign is "fallout-1" or "fallout-2", $"{name} belongs to no campaign.");
            Require(person.Script == person.Script.ToLowerInvariant() && person.Who.Length > 0, $"{name} is not described.");
            Require(Ages.Contains(person.Age), $"{name} has an unknown age.");
            Require(person.Face is null || person.Body is null, $"{name} has both a person's face and a creature's body.");
            Require(person.Face is null || person.Wears is { Length: > 0 }, $"{name} has nothing to wear.");
            Require(person.Face is not null || person.Sculpted is null && person.Head is null && person.Stance is null, $"{name} has no person's frame for their own look to hang on.");
            Require((person.Features ?? []).All(row => ClassicFaceShape.Knows(row.Key) && Math.Abs(row.Value) <= 10), $"{name} has an unknown or impossible feature.");
            Require(person.Shoulders is >= .8f and <= 1.3f && person.Waist is >= .8f and <= 1.2f, $"{name} has a build no body can take.");
            if (person.Voice is not { } voice) continue;
            Require(voices.GetValueOrDefault(voice.Like) == (person.Female ? "f" : "m"), $"{name} has the voice of the other sex, or of nobody.");
            Require(ClassicVoices.IsDepth(voice.Depth), $"{name} speaks at an unknown depth.");
            Require(new[] { voice.Age, voice.Pace, voice.Accent, voice.Manner }.All(word => word.Length > 0), $"{name} has a voice that is only half described.");
        }
        Require(people.DistinctBy(person => person.Who.ToLowerInvariant() + person.Campaign + person.Script).Count() == people.Count, "Somebody is described twice.");
        foreach (var campaign in people.GroupBy(person => person.Campaign))
        {
            RequireOwn(campaign.Where(person => person.Face is not null), person => person.Face.ToString()!);
            RequireOwn(campaign.Where(person => person.Sculpted is not null), person => person.Sculpted!);
            RequireOwn(campaign.Where(person => person.Head is not null), person => person.Head!);
            RequireOwn(campaign.Where(person => person.Body is not null), person => string.Join(' ', [person.Body!.Model, person.Body.Hide ?? "", .. person.Body.Parts ?? []]));
            var absent = Prominent[campaign.Key].Except(campaign.Select(person => person.Script)).ToArray();
            Require(absent.Length == 0, $"{campaign.Key} lacks {string.Join(", ", absent)}.");
            RequireOwn(campaign.Where(person => Prominent[campaign.Key].Contains(person.Script)),
                person => person.Voice is { } voice ? $"{voice.Like} {voice.Depth}" : throw new InvalidDataException($"{person.Script} has no voice."));
        }
    }

    /// <summary>One person may be behind two scripts and then has one description. Two people never share a look or a voice.</summary>
    private static void RequireOwn(IEnumerable<ClassicPerson> people, Func<ClassicPerson, string> mark)
    {
        foreach (var same in people.GroupBy(mark))
            Require(same.DistinctBy(person => person.Who).Count() == 1, $"These people cannot be told apart: {string.Join(", ", same.Select(person => person.Script))}.");
    }

    private static Dictionary<string, string> VoiceSexes()
    {
        using var stream = typeof(VoiceCasting).Assembly.GetManifestResourceStream("OpenNV.OriginalVoices") ?? throw new InvalidDataException("The voices are absent.");
        using var registry = JsonDocument.Parse(stream);
        return registry.RootElement.GetProperty("references").EnumerateArray().ToDictionary(row => row.GetProperty("id").GetString()!, row => row.GetProperty("sex").GetString()!);
    }

    internal static void Require(bool holds, string complaint)
    {
        if (!holds) throw new InvalidDataException(complaint);
    }
}

internal static class InTheirGame
{
    internal static void Check(IFalloutClassicOwnedSource source, string campaign, string companion)
    {
        using var catalog = new ClassicMapCatalog(source, campaign);
        if (Environment.GetEnvironmentVariable("OPENNV_AUDIT_SPEECH") == "1")
        {
            RecordedSpeech.Check(source, campaign);
            RecordedPortraits.Check(source, catalog, campaign);
        }
        MapSounds.Check(catalog);
        var known = ClassicPeople.Known.Where(person => person.Campaign == campaign).ToArray();
        var scripts = Fallout1NativeLists.Read(catalog.Read("scripts/scripts.lst", out _))
            .Select(row => Path.GetFileNameWithoutExtension(row.Split(' ', ';')[0])).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var absent = known.Where(person => !scripts.Contains(person.Script)).Select(person => person.Script).ToArray();
        Written.Require(absent.Length == 0, $"{campaign} has no such scripts: {string.Join(", ", absent)}.");

        var met = new Dictionary<string, (ClassicIdentity Who, VoiceCasting Voice, string? Name)>();
        var metAgain = 0;
        var wrong = new List<string>();
        foreach (var map in catalog.Maps)
        {
            var level = catalog.Load(map);
            foreach (var critter in level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1))
            {
                var who = catalog.People.Who(level, critter);
                if (who.Person is not { } person) continue;
                if (who.Female != person.Female) wrong.Add($"{person.Script} on {map} is {(who.Female ? "a woman" : "a man")}");
                var seen = (who, ClassicVoices.For(campaign, who), catalog.People.Name(level, critter));
                if (met.TryAdd(who.Key, seen)) continue;
                metAgain++;
                Written.Require(met[who.Key] == seen, $"{person.Script} is somebody else on {map}: {met[who.Key]} and {seen}.");
            }
        }
        Written.Require(wrong.Count == 0, string.Join("; ", wrong));
        CheckCompanion(catalog, companion);
        Console.WriteLine($"OPENNV_CLASSIC_CAST_GAME_PASS campaign={campaign} scripts={known.Length} met={met.Count} metAgain={metAgain} " +
            $"notPlacedOnAMap={string.Join(',', known.Where(person => met.Values.All(row => row.Who.Person != person)).Select(person => person.Script))}");
    }

    /// <summary>Whoever walks along is the same person on the next map.</summary>
    private static void CheckCompanion(ClassicMapCatalog catalog, string script)
    {
        var residents = new ClassicMapResidents(catalog);
        var (home, body) = catalog.Maps.Select(residents.Load)
            .SelectMany(level => level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1).Select(row => (level, row)))
            .First(place => catalog.People.Who(place.level, place.row).Key == script);
        var before = catalog.People.Who(home, body);
        var next = catalog.StartingMap;
        var serial = residents.Follow(home.Path, body.Serial, next, body.Tile, body.Elevation);
        var level = residents.Load(next);
        Written.Require(catalog.People.Who(level, level.Objects.TopLevelObjects.Single(row => row.Serial == serial)) == before, $"{script} became somebody else on the way.");
    }
}

internal static class MapSounds
{
    /// <summary>Every map has music, all but one misspelt piece are there, and every noise around a map can be rolled.</summary>
    internal static void Check(ClassicMapCatalog catalog)
    {
        var sounds = catalog.Maps.Select(catalog.Sounds).ToArray();
        var absent = sounds.Select(row => row.Music).OfType<string>().Distinct(StringComparer.OrdinalIgnoreCase).Where(song => catalog.Song(song) is null).ToArray();
        Written.Require(absent is [] or ["13carvrvn"], $"These pieces are missing: {string.Join(", ", absent)}.");
        foreach (var row in sounds.Where(row => row.Around.Count > 0))
        {
            Written.Require(row.Pick(_ => 0) == row.Around.First(noise => noise.Share > 0).Effect, "The lowest roll is the first noise.");
            Written.Require(row.Pick(sum => sum - 1) == row.Around.Last(noise => noise.Share > 0).Effect, "The highest roll is the last noise.");
        }
        foreach (var driving in new[] { false, true }) Written.Require(catalog.Song(catalog.RoadMusic(driving)) is not null, "The road has no music.");
        Console.WriteLine($"OPENNV_CLASSIC_MAP_SOUNDS_PASS campaign={catalog.Campaign} maps={sounds.Length} silent={sounds.Count(row => row.Music is null)} noisy={sounds.Count(row => row.Around.Count > 0)}");
    }
}

internal static class Wardrobe
{
    /// <summary>Everybody can be put together out of the owned game, with nothing worn on top of something else.</summary>
    internal static void Check(string root)
    {
        using var source = RuntimeLiveContentSource.Open(root, RuntimeLiveContentSource.FalloutNewVegasGame,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        using var records = FalloutPluginStack.Load(source.PluginSources);
        var likeness = new ClassicLikeness(source, records);
        var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "classic-humanoids-v1.json")));
        var ours = recipe!.OwnOutfits!;
        var dressed = 0;
        foreach (var person in ClassicPeople.Known)
        {
            var models = person.Body is { } body ? [body.Model, .. body.Parts ?? []] : Array.Empty<string>();
            foreach (var model in models.Where(model => !model.StartsWith("own:", StringComparison.Ordinal)))
                Written.Require(source.TryRead(model, null, out _, out _), $"{person.Script} needs the absent {model}.");
            if (person.Face is null) continue;
            var appearance = likeness.Resolve(person, [.. person.Wears!.Select(name => ours.TryGetValue(name, out var made) ? made.Over : name).OfType<string>().Select(name => FalloutDialogueTopic.Find(records, "ARMO", name).FormKey)]);
            Written.Require(appearance.CanConstruct, $"{person.Script}: {string.Join("; ", appearance.Blockers)}");
            dressed++;
        }
        Console.WriteLine($"OPENNV_CLASSIC_CAST_WARDROBE_PASS dressed={dressed}");
    }
}
