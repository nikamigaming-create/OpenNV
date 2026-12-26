using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Where the camera is and what it looks at, as two moments it moves between until the next shot begins.</summary>
/// <param name="Dissolves">For how many seconds the shot before still shines through this one. 0 is a plain cut.</param>
internal readonly record struct ClassicShot(float From, string Place, Vector3 Eye, Vector3 Aim, Vector3 LastEye, Vector3 LastAim, float Fov, float Dissolves = 0);

/// <summary>A staged film of several shots in several places. Only the place that the camera is in is seen.</summary>
internal abstract partial class ClassicCutFilm(ClassicFilmSet set, float length, float darkens) : ClassicStagedFilm
{
    private readonly Dictionary<string, (Node3D Scene, Godot.Environment Air, bool Outside)> _places = [];
    private readonly WorldEnvironment _surroundings = new();
    private Fallout1NativeMapObject[]? _garrison;
    private ClassicFilmLand? _land;
    private ClassicFilmDissolve? _dissolve;

    protected ClassicFilmSet Stage { get; } = set;
    protected float Lasts { get; } = length;
    protected abstract ClassicShot[] Shots { get; }
    internal override IEnumerable<float> CutTimes => Shots.Skip(1).Select(shot => shot.From);
    protected Camera3D Camera { get; } = new() { Near = .04f, Far = 9000 };
    protected ClassicFilmLand Land => _land ?? throw new InvalidOperationException("The film has no land.");

    internal override IEnumerable<TimeSpan> Rehearsal => Shots.Select(shot => TimeSpan.FromSeconds(shot.From));

    public override void _Ready()
    {
        AddChild(_surroundings);
        AddChild(Camera);
        Build();
        if (Array.Exists(Shots, shot => shot.Dissolves > 0)) AddChild(_dissolve = new());
        Camera.MakeCurrent();
        Show(TimeSpan.Zero);
    }

    /// <summary>Furnishes every place that the shots name.</summary>
    protected abstract void Build();

    protected Node3D Place(string name, Godot.Environment air)
    {
        var scene = new Node3D { Name = name };
        AddChild(scene);
        _places.Add(name, (scene, NativeHold.Keep(air), false));
        return scene;
    }

    /// <summary>A place out on the real land, with a spot of the world map as its middle.</summary>
    protected Node3D Place(string name, Godot.Environment air, ClassicCountry country, Vector2 spot)
    {
        _land = new(country, this, spot);
        var scene = Place(name, air);
        _places[name] = (scene, air, true);
        return scene;
    }

    /// <summary>The shot of this moment, with the camera where it belongs. The film ends in the dark.</summary>
    protected void Cut(float seconds)
    {
        var number = Array.FindLastIndex(Shots, shot => shot.From <= seconds);
        var shot = Shots[number];
        var ends = number + 1 < Shots.Length ? Shots[number + 1].From : Lasts;
        var way = Mathf.SmoothStep(0, 1, (seconds - shot.From) / (ends - shot.From));
        foreach (var (name, place) in _places) place.Scene.Visible = name == shot.Place;
        var (_, air, outside) = _places[shot.Place];
        if (_land is not null) _land.Seen = outside;
        _surroundings.Environment = air;
        air.AdjustmentEnabled = true;
        air.AdjustmentBrightness = Mathf.Clamp((Lasts - seconds) / darkens, 0, 1);
        var breath = new Vector3(.004f * Mathf.Sin(seconds * .9f), .005f * Mathf.Sin(seconds * 1.3f), 0);
        Camera.Fov = shot.Fov;
        Camera.Position = shot.Eye.Lerp(shot.LastEye, way) + breath;
        Camera.LookAt(shot.Aim.Lerp(shot.LastAim, way));
        _dissolve?.Show(shot.Dissolves > 0 ? Math.Max(0, 1 - (seconds - shot.From) / shot.Dissolves) : 0);
    }

    protected Node3D Stand(Node3D scene, string name, Vector3 at, float turn)
    {
        var made = Stage.Own(name);
        (made.Position, made.Rotation) = (at, new(0, turn, 0));
        scene.AddChild(made);
        return made;
    }

    /// <summary>Somebody of the cast, dressed and grown as they are in the game itself.</summary>
    protected ClassicPlayerBody Person(string campaign, string script, string art, string? idle = null)
    {
        var known = ClassicPeople.Known.First(person => person.Campaign == campaign && person.Script == script);
        return Stage.Assets.Humanoid(art, who: new(script, 0, known.Female, known.Female ? ClassicKind.Woman : ClassicKind.Man, known.Age == "old", known), idle: idle)
            ?? throw new InvalidOperationException($"Nobody plays {known.Who}.");
    }

    /// <summary>Somebody without a name, in the clothes of one of the original's pictures. The number chooses the face.</summary>
    protected ClassicPlayerBody Extra(string art, int number, bool female = false) =>
        Stage.Assets.Humanoid($"art/critters/{art}aa.frm", who: new("film-extra", number, female, female ? ClassicKind.Woman : ClassicKind.Man, false, null))
        ?? throw new InvalidOperationException($"The film has nobody to look like {art}.");

    /// <summary>One of the mutants with miniguns who keep the Military Base, as they stand there.</summary>
    protected ClassicCreatureBody Guard(int number)
    {
        const int Minigun = 9, People = 1;
        _garrison ??=
        [
            .. Stage.Catalog.Load("maps/mbstrg12.map").Objects.TopLevelObjects
                .Where(row => row.Prototype.ObjectType == People && ((row.Fid >> 12) & 0xf) == Minigun)
                .Where(row => Stage.Art.Critter(row.Fid, row.Frame).Path.Contains("mamtn", StringComparison.OrdinalIgnoreCase)),
        ];
        var placed = _garrison[number % _garrison.Length];
        var (path, _) = Stage.Art.Critter(placed.Fid, placed.Frame);
        return Stage.Assets.Creature(path, Stage.Art, placed, ClassicWorldPreview.ReadPolicy()) ?? throw new InvalidOperationException("The mutants have no bodies.");
    }

    protected static Godot.Environment Indoors(Color ambient, float energy) => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = ambient,
        AmbientLightEnergy = energy,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        TonemapExposure = 1.15f,
        GlowEnabled = true,
        GlowIntensity = .4f,
        SsaoEnabled = true,
        SsaoIntensity = 2.2f,
        VolumetricFogEnabled = true,
        VolumetricFogDensity = .02f,
        VolumetricFogAlbedo = new Color("d8d2c8"),
        VolumetricFogLength = 14,
    };

    internal override void Strike() => _land?.Return();
}
