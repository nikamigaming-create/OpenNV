using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Shows the animals of the open land: gives each a body, sets its feet on the ground and moves it as it lives.</summary>
internal sealed partial class ClassicCountryWildlife : Node3D
{
    private const int Standing = 0, Walking = 1, Browsing = 10, Hurt = 14, Biting = 16, Running = 19, Falling = 20;
    private const int Lying = ClassicCreatureBody.LiesLeft, LyingOver = ClassicCreatureBody.LiesRight, GoingDown = ClassicCreatureBody.GoesDown;
    /// <summary>From this far on an animal moves with every second frame, twice as far with every third, and so on.</summary>
    private const float Fluent = 45;
    internal const int Clear = 25;
    // How quickly it leans with the ground, as a share of what is left each second.
    private const float Tilts = 6;

    private sealed class Body(ClassicCreatureBody shown)
    {
        internal ClassicCreatureBody Shown => shown;
        internal int[] Habits { get; } = [.. shown.Habits];
        /// <summary>How the ground tilts it, followed softly over every stone.</summary>
        internal Vector3 Up = Vector3.Up;
        internal readonly Dictionary<int, (float Seconds, float Metres)> Clips = new[] { Standing, Walking, Browsing, Hurt, Biting, Running, Lying, LyingOver, GoingDown }.Concat(shown.Habits)
            .Select(state => (State: state, Clip: shown.Clip(state))).Where(row => row.Clip is not null).ToDictionary(row => row.State, row => row.Clip!.Value);
    }

    private readonly Dictionary<ClassicAnimal, Body> _bodies = [];
    private readonly Dictionary<string, Stack<Body>> _spare = new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _missing = new(StringComparer.OrdinalIgnoreCase);
    private ClassicCountry _country = null!;
    private ClassicMapCatalog _catalog = null!;
    private ClassicOwnedWorldAssets _assets = null!;
    private Lazy<(ClassicOwnedWorldAssets Assets, ClassicArtCache Art)> _workshop = null!;
    private Task<(string Kind, ClassicCreatureBody? Made)>? _making;
    private Func<ClassicWildlife> _settle = null!;
    private Vector2 _eye;
    private long _frame;

    internal ClassicWildlife Life { get; private set; } = null!;
    /// <summary>Animals that have a body now, and where they stand in the scene.</summary>
    internal IEnumerable<(ClassicAnimal Animal, Node3D Body)> Shown => _bodies.Select(row => (row.Key, (Node3D)row.Value.Shown));

    internal void Configure(ClassicCountry country, ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryWildlife";
        (_country, _catalog, _assets) = (country, catalog, assets);
        var packs = new ClassicWildPacks(catalog, ClassicWildlifeRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicWildlifeRecipe.Path)));
        _settle = () => new((at, dice) =>
        {
            var spot = ClassicCountryMap.Map(at);
            return packs.Draw((int)spot.X, (int)spot.Y, dice);
        }, Open, seed: 2161);
        Life = _settle();
        _workshop = new(() => (_assets.Again(), new ClassicArtCache(path => _catalog.Read(path, out _))));
    }

    /// <summary>The same animals once more from the start, for whoever wants to know what they will do. Left to themselves both live the same life.</summary>
    internal ClassicWildlife Another() => _settle();

    /// <summary>Has the animals of the country live their life from the start again.</summary>
    internal ClassicWildlife Begin()
    {
        foreach (var gone in _bodies.Keys.ToArray()) PutBack(gone);
        return Life = _settle();
    }

    internal void Look(Vector3 from)
    {
        var local = from - _country.Position;
        _eye = new(local.X, local.Z);
    }

    /// <summary>Somebody goes by here. Returns the animals that go for them, which are here no longer.</summary>
    internal ClassicBeastRecord[]? Pass(Vector3 at, bool driving)
    {
        var local = at - _country.Position;
        if (Life.Pass(new(local.X, local.Z), driving) is not { } pack) return null;
        ClassicBeastRecord[] beasts = [.. pack.Living.Select(animal => animal.Record)];
        Life.Leave(pack);
        return beasts;
    }

    // They keep out of towns and water, off cliffs, and go round whatever stands in their way.
    private bool Open(Vector2 from, Vector2 to, float girth)
    {
        var map = _country.Map;
        var at = ClassicCountryMap.Map(to);
        if (at.X < 6 || at.Y < 6 || at.X > map.Width - 7 || at.Y > map.Height - 7 || !map.Dry(at) || map.Slope(at) > 1.6f) return false;
        if (map.Places.Any(place => ClassicCountryMap.Outside(place, at) < Clear)) return false;
        return !_country.Blocks(at, girth);
    }

    public override void _Process(double delta)
    {
        var passed = (float)Math.Min(delta, .1);
        Life.Advance(passed, _eye);
        ShowAll(passed);
    }

    /// <summary>Gives everybody who is about a body and shows what they do.</summary>
    /// <param name="fluent">Up to how many metres away they move with every frame. A long lens needs more.</param>
    internal void ShowAll(float passed, float fluent = Fluent)
    {
        foreach (var gone in _bodies.Keys.Except(Life.Awake).ToArray()) PutBack(gone);
        TakeNew();
        _frame++;
        var turn = 0;
        foreach (var (animal, body) in _bodies)
        {
            var every = 1 + (int)(animal.At.DistanceTo(_eye) / fluent);
            if ((_frame + turn++) % every == 0) Show(animal, body, passed * every);
        }
    }

    /// <summary>Wait for all animals in view before a survey, without advancing the clock or the simulation.</summary>
    internal void Finish()
    {
        ShowAll(0);
        while (_making is { } work)
        {
            // Building a body can issue render requests that only the main thread can service.
            while (!work.IsCompleted)
            {
                RenderingServer.ForceSync();
                Thread.Yield();
            }
            TakeNew();
        }
        var absent = Life.Awake.Where(animal => !_bodies.ContainsKey(animal)).Select(animal => animal.Record.Kind.Art).Distinct().ToArray();
        if (absent.Length > 0) throw new InvalidDataException($"No body for {string.Join(", ", absent)}.");
    }

    private void PutBack(ClassicAnimal animal)
    {
        _bodies.Remove(animal, out var body);
        body!.Shown.Visible = false;
        Spare(animal.Record.Kind.Art).Push(body);
    }
    private Stack<Body> Spare(string kind) => _spare.TryGetValue(kind, out var spare) ? spare : _spare[kind] = new();

    // Whoever is nearest gets a body first. One more is built at a time, on another thread.
    private void TakeNew()
    {
        if (_making is { IsCompleted: true } ready)
        {
            _making = null;
            var (kind, made) = ready.GetAwaiter().GetResult();
            if (made is null) _missing.Add(kind);
            else
            {
                AddChild(made);
                made.SetProcess(false);
                made.Face(Vector3.Forward);
                made.Visible = false;
                Spare(kind).Push(new(made));
            }
        }
        foreach (var animal in Life.Awake.Where(animal => !_bodies.ContainsKey(animal)).OrderBy(animal => animal.At.DistanceSquaredTo(_eye)))
        {
            var kind = animal.Record.Kind.Art;
            if (_missing.Contains(kind)) continue;
            if (Spare(kind).TryPop(out var body))
            {
                _bodies.Add(animal, body);
                Show(animal, body, 0);
                body.Shown.Visible = true;
                continue;
            }
            _making ??= Task.Run(() => (kind, Make(kind)));
            return;
        }
    }

    private ClassicCreatureBody? Make(string kind)
    {
        var (assets, art) = _workshop.Value;
        try { return assets.Animal(kind, art); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            Console.WriteLine($"OPENNV_CLASSIC_WILDLIFE_MISSING {kind}: {error.Message}");
            return null;
        }
    }

    private void Show(ClassicAnimal animal, Body body, float passed)
    {
        var map = _country.Map;
        var at = ClassicCountryMap.Map(animal.At);
        // It leans with the ground it stands on.
        const float step = .6f;
        float High(Vector2 by) => map.HeightAt(ClassicCountryMap.Map(animal.At + by));
        var up = new Vector3(High(Vector2.Left * step) - High(Vector2.Right * step), 2 * step, High(Vector2.Up * step) - High(Vector2.Down * step)).Normalized();
        body.Up = passed > 0 ? body.Up.Lerp(up, 1 - MathF.Exp(-Tilts * passed)).Normalized() : up;
        body.Shown.Transform = new(Basis.LookingAt(new(animal.Heading.X, 0, animal.Heading.Y), body.Up), new(animal.At.X, map.HeightAt(at), animal.At.Y));
        var (state, phase) = Pose(animal, body);
        body.Shown.PublishPhase(state, phase, passed);
        // What has no clip for lying down is tipped over as a whole.
        body.Shown.Face(Vector3.Forward);
    }

    private static (int State, float Phase) Pose(ClassicAnimal animal, Body body)
    {
        float Once(int state) => body.Clips.TryGetValue(state, out var clip) ? Math.Min(1, animal.Since / clip.Seconds) : Math.Min(1, animal.Since * 2);
        float Again(int state) => animal.Since / body.Clips[state].Seconds % 1;
        // Its feet take it exactly as far as it goes.
        float Pace(int state) => body.Clips[state] is { Metres: > .05f } clip ? animal.Gone / clip.Metres % 1 : Again(state);
        float Down() => Math.Min(1, animal.Since / ClassicWildlife.SecondsToFall);
        int? Habit() => body.Habits.Length == 0 ? null : body.Habits[animal.Habit % body.Habits.Length];
        // Some kinds have only one way to lie, some none; those go over onto their side as they stood.
        int? Side() => new[] { animal.OnItsLeft ? Lying : LyingOver, Lying }.Where(body.Clips.ContainsKey).Cast<int?>().FirstOrDefault();
        return animal.Deed switch
        {
            ClassicDeed.Walk => (Walking, Pace(Walking)),
            ClassicDeed.Run when body.Clips.ContainsKey(Running) => (Running, Pace(Running)),
            ClassicDeed.Run => (Walking, Pace(Walking)),
            ClassicDeed.Browse when body.Clips.ContainsKey(Browsing) => (Browsing, Again(Browsing)),
            ClassicDeed.Habit when Habit() is { } habit && animal.Since < body.Clips[habit].Seconds => (habit, Once(habit)),
            ClassicDeed.Bite or ClassicDeed.Feed => (Biting, Once(Biting)),
            ClassicDeed.Hurt => (Hurt, Once(Hurt)),
            ClassicDeed.Fall when body.Clips.ContainsKey(GoingDown) => (GoingDown, Down()),
            ClassicDeed.Lie when body.Clips.ContainsKey(GoingDown) => (GoingDown, 1),
            ClassicDeed.Fall or ClassicDeed.Lie when Side() is { } side => (side, 0),
            ClassicDeed.Fall => (Falling, Down()),
            ClassicDeed.Lie => (Falling, 1),
            _ => (Standing, Again(Standing)),
        };
    }

    public override void _ExitTree()
    {
        // The other thread waits for the renderer now and then, which only this one can serve.
        while (_making is { IsCompleted: false }) RenderingServer.ForceSync();
        if (_making?.IsCompletedSuccessfully == true) _making.Result.Made?.Free();
        _making = null;
        if (_workshop.IsValueCreated)
        {
            _workshop.Value.Assets.Dispose();
            _workshop = new(() => (_assets.Again(), new ClassicArtCache(path => _catalog.Read(path, out _))));
        }
    }
}
