using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicLandAudit
{
    // Metres. As far as this from the middle of a spot its animals are filmed.
    private const float FilmedLand = 190, FluentLand = 400;
    private const int PicturesToSettle = 24;

    // Find stretches of observable behaviour without recording frames or disturbing a pack.
    private static void Prospect(ClassicCountry country, string asked)
    {
        var parts = asked.Split(':');
        var seconds = float.Parse(parts[1], CultureInfo.InvariantCulture) * 60;
        country.Wildlife.SetProcess(false);
        country.Tumbleweeds.SetProcess(false);
        var spots = parts[2].StartsWith("near=", StringComparison.Ordinal)
            ? Neighbours(country, parts[2][5..])
            : parts[2].Split(';');
        foreach (var pair in spots)
        {
            var xy = pair.Split(',');
            var spot = new Vector2(float.Parse(xy[0], CultureInfo.InvariantCulture), float.Parse(xy[1], CultureInfo.InvariantCulture));
            country.Anchor(spot, Vector3.Zero);
            country.Look(Vector3.Zero);
            country.Finish();
            var middle = ClassicCountryMap.Ground(spot);
            var diary = new LandDiary(country.Wildlife.Another(), country.Tumbleweeds.Another(), middle, seconds, animal => animal.Record.Kind.Girth * 1.6f);
            var seen = LandMoments.Of(diary).Where(moment => moment.Who[0].Way(moment.From).At.DistanceTo(middle) < FilmedLand);
            GD.Print($"OPENNV_WILDLIFE_SCOUT {pair} animals={string.Join(',', diary.Animals.GroupBy(animal => animal.Record.Kind.Art).Select(group => $"{group.Key}*{group.Count()}"))} " +
                string.Join(' ', seen.Select(moment => $"{moment.Kind}@{string.Join('+', moment.Who.Select(actor => actor.Kind).Distinct())}").Distinct()));
        }
    }

    // Survey another instance of the same country. Look for nearby hunting grounds, then let each
    // candidate play out from the beginning, exactly as it does in the camera run. No pack is moved.
    private static string[] Neighbours(ClassicCountry country, string asked)
    {
        var kinds = asked.Split('+', StringSplitOptions.RemoveEmptyEntries);
        if (kinds.Length < 2) throw new ArgumentException("Give a hunter and its prey, for example near=magcko+mascrp+mascp2.");
        country.Finish();
        var scouting = country.Wildlife.Another();
        var homes = new HashSet<ClassicPack>();
        var step = ClassicWildlife.Reach / (2 * ClassicCountryMap.Metres);
        for (float y = 0; y < country.Map.Height + step; y += step)
            for (float x = 0; x < country.Map.Width + step; x += step)
            {
                scouting.Advance(0, ClassicCountryMap.Ground(new(x, y)));
                foreach (var animal in scouting.Awake) homes.Add(animal.Pack);
            }
        var hunters = homes.Where(pack => pack.Kind.Art == kinds[0]).ToArray();
        var prey = homes.Where(pack => kinds.Skip(1).Contains(pack.Kind.Art)).ToArray();
        var choices = (from hunter in hunters
                       from pack in prey
                       let distance = hunter.Home.DistanceTo(pack.Home)
                       where distance < FilmedLand * 1.6f
                       let at = ClassicCountryMap.Map((hunter.Home + pack.Home) * .5f).Round()
                       orderby distance, at.Y, at.X
                       select FormattableString.Invariant($"{at.X:0},{at.Y:0}")).Distinct().Take(20).ToArray();
        GD.Print($"OPENNV_WILDLIFE_NEAR kinds={asked} packs={homes.Count} hunters={hunters.Length} prey={prey.Length} choices={string.Join(';', choices)}");
        if (choices.Length == 0) throw new InvalidOperationException($"No neighbouring packs of {asked}.");
        return choices;
    }

    /// <summary>
    /// "wildlife:minutes:wishes:x,y;x,y" films the animals round spots of the map. At each it first lets a second country live the
    /// same minutes ahead of time, and then waits with a long lens where something will happen. Wishes, one shot each, with
    /// commas between: swoop, herd, drift, portrait, walk, flight, and chase, which is a hunt, its end and the meal.
    /// A meal requires a visible kill and feeding on that same prey. An optional @art or @prey+predator
    /// restricts a wish. Append :first to stop at the first spot with all wishes. Godot writes black between shots.
    /// </summary>
    private async Task Wildlife(ClassicCountry country, string asked, DirectionalLight3D sun)
    {
        var parts = asked.Split(':');
        var seconds = Number(parts[1]) * 60;
        var wishes = parts[2].Split(',');
        var first = parts.Length == 5 && parts[4] == "first";
        if (parts.Length != 4 && !first) throw new ArgumentException("Expected wildlife:minutes:wishes:spots[:first].");
        var camera = new Camera3D { Far = 9000 };
        AddChild(camera);
        camera.MakeCurrent();
        var curtain = Curtain();
        var lens = new WildlifeLens();
        var recorded = 0;
        WildlifeLens.Prepare();
        country.Wildlife.SetProcess(false);
        country.Tumbleweeds.SetProcess(false);
        foreach (var spot in parts[3].Split(';'))
        {
            var at = spot.Split(',');
            await Film(new(Number(at[0]), Number(at[1])));
            if (first && recorded != 0) break;
        }
        if (recorded == 0) throw new InvalidOperationException("No requested wildlife shot was visible.");
        GD.Print($"OPENNV_CLASSIC_WILDLIFE_PASS shots={recorded}");

        static float Number(string text) => float.Parse(text, CultureInfo.InvariantCulture);

        async Task Film(Vector2 spot)
        {
            country.Anchor(spot, Vector3.Zero);
            country.Look(Vector3.Zero);
            country.Finish();
            var middle = ClassicCountryMap.Ground(spot);
            var clock = System.Diagnostics.Stopwatch.StartNew();
            var life = country.Wildlife.Begin();
            var bushes = country.Tumbleweeds.Begin();
            life.Advance(0, middle);
            bushes.Advance(0, middle);
            country.Wildlife.Finish();
            GD.Print($"OPENNV_WILDLIFE_BODIES {country.Wildlife.Shown.Count()} of {life.Awake.Count()}");
            if (country.Wildlife.Shown.Count() != life.Awake.Count())
                throw new InvalidOperationException("Not every animal has a body in the shot.");
            var heights = country.Wildlife.Shown.GroupBy(row => row.Animal.Record.Kind.Art).ToDictionary(kind => kind.Key, kind => ((ClassicCreatureBody)kind.First().Body).PresentationHeight);
            float Tall(ClassicAnimal animal) => heights.GetValueOrDefault(animal.Record.Kind.Art, animal.Record.Kind.Girth * 1.6f);
            clock.Restart();
            var diary = new LandDiary(country.Wildlife.Another(), country.Tumbleweeds.Another(), middle, seconds, Tall);
            GD.Print($"OPENNV_WILDLIFE_DIARY spot={spot} animals={diary.Animals.Count()} took={clock.Elapsed.TotalSeconds:f1}s");
            WildlifeScreen[] screens = [.. country.Growth.Standing().Select(plant => (Box: country.Transform * plant.Place * plant.Shape.GetAabb(), plant.Model))
                .Where(plant => new Vector2(plant.Box.GetCenter().X, plant.Box.GetCenter().Z).Length() < FilmedLand + 120)
                .Select(plant => new WildlifeScreen(plant.Box.GetCenter(), plant.Box.Size / 2))];
            var hide = new LandHide(country, sun.GlobalBasis.Z, screens);
            clock.Restart();
            var shots = Choose(diary, hide);
            GD.Print($"OPENNV_WILDLIFE_PLAN shots={shots.Length} took={clock.Elapsed.TotalSeconds:f1}s");
            var steps = 0;
            foreach (var shot in shots)
            {
                while (steps < (int)MathF.Round(shot.Moment.From / LandDiary.Step)) Pass();
                await Settle(shot);
                GD.Print($"OPENNV_WILDLIFE_SHOT frame={Engine.GetFramesDrawn()} spot={spot} at={shot.Moment.From:f1}s long={shot.Moment.Length:f1}s {shot.Moment.Kind} {string.Join('+', shot.Moment.Who.Select(actor => actor.Kind))} " +
                    $"clear={shot.Place.Clear:f2} good={shot.Place.Good:f1} eye={shot.Place.Eye} off={Off(shot.Moment.Who[0], steps * LandDiary.Step):f3}m");
                curtain.Visible = false;
                foreach (var view in shot.Way)
                {
                    Show(view, LandDiary.Step);
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Pass();
                }
                curtain.Visible = true;
                await Frames(4);
                recorded++;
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

        void Show(WildlifeView view, float passed)
        {
            country.Look(view.Eye);
            lens.Point(camera, view);
            country.Wildlife.ShowAll(passed, FluentLand);
            country.Tumbleweeds.ShowAll();
        }

        // Grass, bodies and light stand before the curtain goes up.
        async Task Settle(LandShot shot)
        {
            Show(shot.Way[0], 0);
            country.Finish();
            for (var wait = 0; wait < PicturesToSettle; wait++)
            {
                Show(shot.Way[0], 0);
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
        }

        async Task Frames(int count)
        {
            for (var frame = 0; frame < count; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }

        LandShot[] Choose(LandDiary diary, LandHide hide)
        {
            var moments = LandMoments.Of(diary).Where(moment => hide.Body(moment.Who[0], moment.From).Length() < FilmedLand).ToArray();
            foreach (var kind in moments.GroupBy(moment => moment.Kind)) GD.Print($"OPENNV_WILDLIFE_MOMENTS {kind.Key} {kind.Count()} best={kind.Max(moment => moment.Worth):f1}");
            var taken = new List<LandShot>();
            var used = new HashSet<object>();
            foreach (var wish in wishes)
            {
                var before = taken.Count;
                var parts = wish.Split('@', 2);
                var kinds = parts.Length == 1 ? [] : parts[1].Split('+');
                bool Match(LandMoment moment) => moment.Who.Length >= kinds.Length &&
                    kinds.Select((kind, i) => moment.Who[i].Kind.Equals(kind, StringComparison.OrdinalIgnoreCase)).All(match => match);
                if (parts[0] == "chase") Chase(Match);
                else if (parts[0] == "meal") Meal(Match);
                else if (Best(parts[0] == "swoop" ? "herd" : parts[0], parts[0] == "swoop", Match) is { } shot) Take(shot);
                if (first && before == taken.Count) return [];
            }
            return [.. taken.OrderBy(shot => shot.Moment.From)];

            void Take(LandShot shot)
            {
                taken.Add(shot);
                used.Add(shot.Moment.Who[0].Key);
            }

            // The hunt, its end and the meal belong together.
            void Chase(Func<LandMoment, bool> match)
            {
                if (Best("kill", false, match) is not { } kill) return;
                Take(kill);
                foreach (var part in new[] { "hunt", "feast" })
                    if (Best(part, false, moment => moment.Who[0].Key == kill.Moment.Who[0].Key) is { } shot) Take(shot);
            }

            // Try other observed kills if the first one was hidden or the pack never fed.
            void Meal(Func<LandMoment, bool> match)
            {
                foreach (var victim in moments.Where(moment => moment.Kind == "feast" && match(moment))
                    .OrderByDescending(moment => moment.Worth).Select(moment => moment.Who[0].Key).Distinct())
                {
                    if (Best("kill", false, moment => moment.Who[0].Key == victim && match(moment)) is not { } kill) continue;
                    if (Best("feast", false, moment => moment.Who[0].Key == victim && moment.From >= kill.Moment.To - .01f) is not { } meal) continue;
                    Take(kill);
                    Take(meal);
                    return;
                }
                GD.Print("OPENNV_WILDLIFE_NONE meal");
            }

            LandShot? Best(string kind, bool swoop, Func<LandMoment, bool> fits)
            {
                const float lead = 7;
                LandShot? best = null;
                var most = float.NegativeInfinity;
                foreach (var found in moments.Where(moment => moment.Kind == kind && fits(moment) && (kind is not ("portrait" or "walk" or "herd") || !used.Contains(moment.Who[0].Key))).OrderByDescending(moment => moment.Worth).Take(14))
                {
                    var moment = swoop ? found with { From = found.From - lead } : found;
                    if (moment.From < 1 || taken.Any(other => moment.From < other.Moment.To - .01f && other.Moment.From < moment.To - .01f)) continue;
                    var last = taken.FirstOrDefault(other => other.Moment.Who[0].Key == moment.Who[0].Key)?.Place.Eye;
                    var room = Math.Clamp(moment.Who[0].Tall, .7f, 2);
                    var view = hide.Find(moment, room, last);
                    if (view is not { Clear: > .8f } place)
                    {
                        if (kind is "kill" or "feast")
                            GD.Print($"OPENNV_WILDLIFE_BLOCKED {kind} at={moment.From:f1}s clear={view?.Clear ?? 0:f2}");
                        continue;
                    }
                    if (moment.Worth + place.Good <= most) continue;
                    most = moment.Worth + place.Good;
                    best = new(moment, place, hide, country, swoop);
                }
                if (best is null) GD.Print($"OPENNV_WILDLIFE_NONE {kind}");
                return best;
            }
        }
    }

    private static bool Same(ClassicAnimal one, ClassicAnimal other) =>
        one.Pack.Home == other.Pack.Home && one.Pack.Members.IndexOf(one) == other.Pack.Members.IndexOf(other);

    private ColorRect Curtain()
    {
        var front = new CanvasLayer { Layer = 100 };
        var curtain = new ColorRect { Color = Colors.Black };
        curtain.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        front.AddChild(curtain);
        AddChild(front);
        return curtain;
    }
}
