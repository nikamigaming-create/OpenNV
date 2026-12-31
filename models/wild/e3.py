import re,shutil,glob
exec(open('D:/code/OpenNV/local/wild/e1.py').read().split("p='runtime")[0])
T='runtime/tools/ClassicLandAudit/'
def edit(p,rows):
    s=open(p,encoding='utf8').read()
    for a,b,*n in rows:
        n=n[0] if n else 1
        assert s.count(a)==n,(p,s.count(a),a); s=s.replace(a,b)
    save(p,s)
d=open('local/wild/draft/ClassicTumbleweeds.cs',encoding='utf8').read()
d=d.replace("""MathF.Sqrt(_dice.NextSingle()));
        for (var left""","""MathF.Sqrt(_dice.NextSingle()));
        if (fresh) foreach (var weed in _all) weed.Age = LongThere;
        for (var left""").replace("LongestStep = 1 / 60f, SecondsBetween = 2.5f;","LongestStep = 1 / 60f, SecondsBetween = 2.5f, LongThere = 60;")
save('runtime/src/Campaigns/Classic/Native/ClassicTumbleweeds.cs',d)
save('runtime/src/Campaigns/Classic/Native/ClassicCountryTumbleweeds.cs',open('local/wild/draft/ClassicCountryTumbleweeds.cs',encoding='utf8').read())
edit('runtime/src/Campaigns/Classic/Native/ClassicCountry.cs',[
("    internal ClassicCountryWildlife Wildlife { get; private set; } = null!;\n","    internal ClassicCountryWildlife Wildlife { get; private set; } = null!;\n    internal ClassicCountryTumbleweeds Tumbleweeds { get; private set; } = null!;\n"),
("        Wildlife.Configure(this, catalog, assets);\n","        Wildlife.Configure(this, catalog, assets);\n        Tumbleweeds = new();\n        AddChild(Tumbleweeds);\n        Tumbleweeds.Configure(this, assets);\n"),
("        Wildlife.Look(from);\n","        Wildlife.Look(from);\n        Tumbleweeds.Look(from);\n"),
])
save(T+'LandActor.cs','''using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Somebody or something the camera may follow, whose whole way is known.</summary>
/// <param name="Key">What it is in the land itself.</param>
/// <param name="Way">The middle of its body on the ground plan of the land at a time, and how high over the ground.</param>
internal sealed record LandActor(object Key, string Kind, float Tall, float Long, Func<float, (Vector2 At, float Over)> Way);
''')
edit(T+'LandMoments.cs',[
("float From, float To, ClassicAnimal[] Who, float Worth","float From, float To, LandActor[] Who, float Worth"),
("    internal static LandMoment[] Of(LandDiary diary) =>\n        [.. Kills(diary)","    internal static LandMoment[] Of(LandDiary diary) =>\n        [.. Drifts(diary).Concat(Kills(diary))"),
("[victim, killer], 8)","Cast(victim, killer), 8)"),
("[victim, killer], 10)","Cast(victim, killer), 10)"),
("[victim, .. guests.Take(4)]","Cast([victim, .. guests.Take(4)])"),
("[.. pack.OrderBy(animal => diary[animal, from]!.Value.At.DistanceTo(middle))]","Cast([.. pack.OrderBy(animal => diary[animal, from]!.Value.At.DistanceTo(middle))])"),
("Seconds(begins) + Portrait, [animal],","Seconds(begins) + Portrait, Cast(animal),"),
("Seconds(from) + Walk), [animal],","Seconds(from) + Walk), Cast(animal),"),
("[first, .. along.Where(animal => animal != first)]","Cast([first, .. along.Where(animal => animal != first)])"),
("    private static IEnumerable<LandMoment> Kills(","""    // A dry bush on its way, the farther the better.
    private static IEnumerable<LandMoment> Drifts(LandDiary diary)
    {
        foreach (var bush in diary.Bushes)
        {
            LandMoment? best = null;
            for (var from = bush.From; from + Notes(Drift) < bush.From + bush.Way.Count; from += Notes(1))
            {
                var way = bush.Way.GetRange(from - bush.From, Notes(Drift));
                var gone = way[0].DistanceTo(way[^1]);
                var springs = way.Zip(way.Skip(1)).Count(pair => pair.Second.Y - pair.First.Y > .05f);
                var worth = Math.Min(gone, 45) * .1f + Math.Min(springs, 20) * .15f;
                if (gone > 14 && worth > (best?.Worth ?? 0)) best = new("drift", Seconds(from), Seconds(from) + Drift, [diary.Actor(bush)], worth);
            }
            if (best is not null) yield return best;
        }
    }

    private static IEnumerable<LandMoment> Kills("""),
("    private static int Notes(","""    private const float Drift = 9;

    private static int Notes("""),
("    internal static LandMoment[] Of(LandDiary diary) =>\n        [.. Drifts(diary).Concat(Kills(diary)).Concat(Herds(diary)).Concat(Portraits(diary)).Concat(Walks(diary)).Concat(Flights(diary))];","""    internal static LandMoment[] Of(LandDiary diary)
    {
        return [.. Drifts(diary).Concat(Kills(diary)).Concat(Herds(diary)).Concat(Portraits(diary)).Concat(Walks(diary)).Concat(Flights(diary))];
    }

    private static LandActor[] Cast(LandDiary diary, params ClassicAnimal[] animals) => [.. animals.Select(diary.Actor)];"""),
])
s=open(T+'LandMoments.cs',encoding='utf8').read(); s=re.sub(r'(?<!LandActor\[\] )\bCast\((?!LandDiary)','Cast(diary, ',s); save(T+'LandMoments.cs',s)
edit(T+'LandDiary.cs',[
("    internal LandDiary(ClassicWildlife ahead, Vector2 middle, float seconds)\n","""    /// <summary>The way of one dry bush, a note at a time, from the note at which it came.</summary>
    internal sealed record Bush(ClassicTumbleweed Key, int From, List<Vector3> Way);
    private readonly Dictionary<ClassicTumbleweed, Bush> _bushes = [];
    private readonly Func<ClassicAnimal, float> _tall;
    internal IEnumerable<Bush> Bushes => _bushes.Values;

    /// <param name="tall">How high an animal stands, in metres.</param>
    internal LandDiary(ClassicWildlife ahead, ClassicTumbleweeds bushes, Vector2 middle, float seconds, Func<ClassicAnimal, float> tall)
"""),
("        ahead.Advance(0, middle);\n","        _tall = tall;\n        ahead.Advance(0, middle);\n        bushes.Advance(0, middle);\n"),
("            for (var step = 0; step < StepsANote; step++) ahead.Advance(Step, middle);\n","""            foreach (var bush in bushes.All) Row(bush, note).Way.Add(bush.At);
            for (var step = 0; step < StepsANote; step++)
            {
                ahead.Advance(Step, middle);
                bushes.Advance(Step, middle);
            }
"""),
("    private static LandNote Note(","""    private Bush Row(ClassicTumbleweed bush, int note) => _bushes.TryGetValue(bush, out var row) ? row : _bushes[bush] = new(bush, note, []);

    internal LandActor Actor(ClassicAnimal animal) =>
        new(animal, animal.Record.Kind.Art, _tall(animal), animal.Record.Kind.Girth * 2.4f, seconds => (At(animal, seconds), _tall(animal) * .5f));

    internal LandActor Actor(Bush bush)
    {
        return new(bush.Key, "tumbleweed", bush.Key.Round * 2, bush.Key.Round * 2, Way);

        (Vector2, float) Way(float seconds)
        {
            var note = Math.Clamp(seconds / Pause - bush.From, 0, bush.Way.Count - 1);
            var first = Mathf.FloorToInt(note);
            var at = bush.Way[first].Lerp(bush.Way[Math.Min(first + 1, bush.Way.Count - 1)], note - first);
            return (new(at.X, at.Z), bush.Key.Round);
        }
    }

    private static LandNote Note("""),
])
edit(T+'LandHide.cs',[
("ClassicCountry country, LandDiary diary, Func<ClassicAnimal, float> tall, Vector3 sun","ClassicCountry country, Vector3 sun"),
("    /// <summary>Where an animal's body is at a time: its middle.</summary>\n    internal Vector3 Body(ClassicAnimal animal, float seconds)\n    {\n        var at = diary.At(animal, seconds);\n","    /// <summary>Where a body is at a time: its middle.</summary>\n    internal Vector3 Body(LandActor actor, float seconds)\n    {\n        var (at, over) = actor.Way(seconds);\n"),
("Vector3.Up * tall(animal) * .5f;","Vector3.Up * over;"),
])
edit(T+'LandShot.cs',[
("LandHide hide, ClassicCountry country, Func<ClassicAnimal, float> tall, bool swoop)","LandHide hide, ClassicCountry country, bool swoop)"),
("Frame(moment, hide, tall, place.Eye,","Frame(moment, hide, place.Eye,"),
("LandHide hide, Func<ClassicAnimal, float> tall, Vector3 eye, float seconds)","LandHide hide, Vector3 eye, float seconds)"),
("moment.Who.Select(animal => (At: hide.Body(animal, seconds), Long: animal.Record.Kind.Girth * 2.4f))","moment.Who.Select(actor => (At: hide.Body(actor, seconds), actor.Long))"),
("tall(moment.Who[0]) * Room(moment.Kind)","moment.Who[0].Tall * Room(moment.Kind)"),
('"walk" => 2.4f,','"walk" => 2.4f, "drift" => 4.2f,'),
])
edit(T+'LandWildlife.cs',[
("commas between: swoop, herd, portrait,","commas between: swoop, herd, drift, portrait,"),
("        country.Wildlife.SetProcess(false);\n","        country.Wildlife.SetProcess(false);\n        country.Tumbleweeds.SetProcess(false);\n"),
("""            var diary = new LandDiary(country.Wildlife.Another(), middle, seconds);
            GD.Print($"OPENNV_WILDLIFE_DIARY spot={spot} animals={diary.Animals.Count()} took={clock.Elapsed.TotalSeconds:f1}s");
            var life = country.Wildlife.Begin();
            life.Advance(0, middle);
            await Bodies(diary.Animals);
            var heights""","""            var life = country.Wildlife.Begin();
            var bushes = country.Tumbleweeds.Begin();
            life.Advance(0, middle);
            bushes.Advance(0, middle);
            await Bodies(life);
            var heights"""),
("            LandScreen[] screens","""            clock.Restart();
            var diary = new LandDiary(country.Wildlife.Another(), country.Tumbleweeds.Another(), middle, seconds, Tall);
            GD.Print($"OPENNV_WILDLIFE_DIARY spot={spot} animals={diary.Animals.Count()} took={clock.Elapsed.TotalSeconds:f1}s");
            LandScreen[] screens"""),
("            var clock = System.Diagnostics.Stopwatch.StartNew();\n            var life","            var clock = System.Diagnostics.Stopwatch.StartNew();\n            var life"),
("new LandHide(country, diary, Tall, sun.GlobalBasis.Z, screens)","new LandHide(country, sun.GlobalBasis.Z, screens)"),
("Choose(diary, hide, Tall)","Choose(diary, hide)"),
("            var twins = Twins(diary, life);\n",""),
("            foreach (var shot in shots)\n            {\n                for (; steps < (int)MathF.Round(shot.Moment.From / LandDiary.Step); steps++) life.Advance(LandDiary.Step, middle);","            foreach (var shot in shots)\n            {\n                while (steps < (int)MathF.Round(shot.Moment.From / LandDiary.Step)) Pass();"),
("animal => animal.Record.Kind.Art))} \" +","actor => actor.Kind))} \" +"),
(" off={twins[shot.Moment.Who[0]].At.DistanceTo(diary.At(shot.Moment.Who[0], steps * LandDiary.Step)):f3}m"," off={Off(shot.Moment.Who[0], steps * LandDiary.Step):f3}m"),
("                    life.Advance(LandDiary.Step, middle);\n                    steps++;\n","                    Pass();\n"),
("                await Frames(4);\n            }\n        }\n","""                await Frames(4);
            }

            void Pass()
            {
                life.Advance(LandDiary.Step, middle);
                bushes.Advance(LandDiary.Step, middle);
                steps++;
            }

            // How far the one that is filmed is from where the diary has it. Both live the same life, so it ought to be nothing.
            float Off(LandActor actor, float now) => actor.Key switch
            {
                ClassicAnimal animal => life.Awake.First(other => Same(animal, other)).At.DistanceTo(actor.Way(now).At),
                _ => bushes.All.Min(bush => new Vector2(bush.At.X, bush.At.Z).DistanceTo(actor.Way(now).At))
            };
        }
"""),
("            country.Wildlife.ShowAll(passed, FluentLand);\n","            country.Wildlife.ShowAll(passed, FluentLand);\n            country.Tumbleweeds.ShowAll();\n"),
("        async Task Bodies(IEnumerable<ClassicAnimal> all)\n        {\n            var wanted = all.Count();","        async Task Bodies(ClassicWildlife life)\n        {\n            var wanted = life.Awake.Count();"),
("LandShot[] Choose(LandDiary diary, LandHide hide, Func<ClassicAnimal, float> tall)","LandShot[] Choose(LandDiary diary, LandHide hide)"),
("var used = new HashSet<ClassicAnimal>();","var used = new HashSet<object>();"),
("used.Add(shot.Moment.Who[0]);","used.Add(shot.Moment.Who[0].Key);"),
("moment => moment.Who[0] == kill.Moment.Who[0]","moment => moment.Who[0].Key == kill.Moment.Who[0].Key"),
("!used.Contains(moment.Who[0])","!used.Contains(moment.Who[0].Key)"),
("Math.Clamp(tall(moment.Who[0]), .7f, 2)","Math.Clamp(moment.Who[0].Tall, .7f, 2)"),
("hide, country, tall, swoop)","hide, country, swoop)"),
("""    // Animals of the diary and those that are filmed live the same life, so they come in the same order.
    private static Dictionary<ClassicAnimal, ClassicAnimal> Twins(LandDiary diary, ClassicWildlife life) =>
        diary.Animals.Where(animal => life.Awake.Any(other => Same(animal, other))).ToDictionary(animal => animal, animal => life.Awake.First(other => Same(animal, other)));

""",""),
])
# The hide is shared with the later games.
edit(T+'LandShot.cs',[("LandHide.Place","WildlifeHide.Place",2)])
save('runtime/tools/FlightAudit/WildlifeHide.cs',open('local/wild/draft/WildlifeHide.cs',encoding='utf8').read())
save(T+'LandHide.cs',open('local/wild/draft/LandHide.cs',encoding='utf8').read())
s=open(T+'LandWildlife.cs',encoding='utf8').read()
s=s.replace("LandScreen","WildlifeScreen")
a="hide.Find(moment, room) is not"
assert a in s
s=s.replace(a,"hide.Find(moment, room, last) is not")
s=s.replace("                    var room = Math.Clamp(moment","                    var last = taken.FirstOrDefault(other => other.Moment.Who[0].Key == moment.Who[0].Key)?.Place.Eye;\n                    var room = Math.Clamp(moment")
save(T+'LandWildlife.cs',s)
