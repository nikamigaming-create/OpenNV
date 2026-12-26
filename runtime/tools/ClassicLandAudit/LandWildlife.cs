using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicLandAudit
{
    // Metres. As far as this from the middle of a spot its animals are filmed.
    private const float FilmedLand = 190, FluentLand = 400;
    private const int PicturesToSettle = 24, LongestWait = 1200;

    /// <summary>
    /// "wildlife:minutes:wishes:x,y;x,y" films the animals round spots of the map. At each it first lets a second country live the
    /// same minutes ahead of time, and then waits with a long lens where something will happen. Wishes, one shot each, with
    /// commas between: swoop, herd, drift, portrait, walk, flight, and chase, which is a hunt, its end and the meal.
    /// Godot's own movie writer makes the film. The picture is black between two shots, so that they can be told apart.
    /// </summary>
    private async Task Wildlife(ClassicCountry country, string asked, DirectionalLight3D sun)
    {
        var parts = asked.Split(':');
        var seconds = Number(parts[1]) * 60;
        var wishes = parts[2].Split(',');
        var camera = new Camera3D { Far = 9000 };
        AddChild(camera);
        camera.MakeCurrent();
        var curtain = Curtain();
        var lens = new WildlifeLens();
        WildlifeLens.Prepare();
        country.Wildlife.SetProcess(false);
        country.Tumbleweeds.SetProcess(false);
        foreach (var spot in parts[3].Split(';'))
        {
            var at = spot.Split(',');
            await Film(new(Number(at[0]), Number(at[1])));
        }
        GD.Print("OPENNV_CLASSIC_WILDLIFE_PASS");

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
            await Bodies(life);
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

        async Task Bodies(ClassicWildlife life)
        {
            var wanted = life.Awake.Count();
            for (var wait = 0; wait < LongestWait && country.Wildlife.Shown.Count() < wanted; wait++)
            {
                country.Wildlife.ShowAll(0);
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            GD.Print($"OPENNV_WILDLIFE_BODIES {country.Wildlife.Shown.Count()} of {wanted}");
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
                if (wish == "chase") Chase(); else if (Best(wish == "swoop" ? "herd" : wish, wish == "swoop", _ => true) is { } shot) Take(shot);
            }
            return [.. taken.OrderBy(shot => shot.Moment.From)];

            void Take(LandShot shot)
            {
                taken.Add(shot);
                used.Add(shot.Moment.Who[0].Key);
            }

            // The hunt, its end and the meal belong together.
            void Chase()
            {
                if (Best("kill", false, _ => true) is not { } kill) return;
                Take(kill);
                foreach (var part in new[] { "hunt", "feast" })
                    if (Best(part, false, moment => moment.Who[0].Key == kill.Moment.Who[0].Key) is { } shot) Take(shot);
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
                    if (hide.Find(moment, room, last) is not { Clear: > .8f } place || moment.Worth + place.Good <= most) continue;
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
