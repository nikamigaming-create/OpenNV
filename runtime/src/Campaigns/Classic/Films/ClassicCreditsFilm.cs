using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// What an old voice tells before the second game: how the world ended, who crept out of the vaults, what the vault dweller did
/// and where that one settled. All of it is an old strip of film, with the makers' names over it.
/// </summary>
internal sealed partial class ClassicCreditsFilm(ClassicFilmSet set) : ClassicCutFilm(set, Length, darkens: 1.2f)
{
    private const string Machines = "machines", City = "city", Poster = "poster", Cloud = "cloud", Girl = "girl", Ruins = "ruins", Vault = "vault", Vats = "vats", Mutant = "mutant", Canyon = "canyon", Bridge = "bridge", Nothing = "nothing";
    private const float Length = 155.7f, CloudSeen = 21;
    private const string Lieutenant = "res://assets/classic/creatures/lieutenant.glb";

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Machines, new(-.7f, 1.75f, 3.9f), new(.1f, 1.25f, 0), new(-.4f, 1.72f, 3.6f), new(.2f, 1.25f, 0), 42),
        new(8.8f, City, new(-16, 60, 74), new(10, 62, -120), new(-4, 63, 66), new(14, 62, -120), 44),
        new(15, Poster, new(0, 0, 1.34f), Vector3.Zero, new(0, 0, 1.24f), Vector3.Zero, 42),
        new(CloudSeen, Cloud, new(0, 16, 0), new(0, 320, -2200), new(0, 16, 0), new(0, 335, -2200), 21),
        new(30, Girl, new(.26f, 1.30f, 1.06f), new(.14f, 1.23f, 0), new(.25f, 1.30f, 1.02f), new(.14f, 1.23f, 0), 34),
        new(37, Ruins, new(90, 60, 40), new(-60, 5, -170), new(78, 57, 26), new(-72, 5, -178), 40),
        new(50.2f, Nothing, Vector3.Zero, Vector3.Forward, Vector3.Zero, Vector3.Forward, 40),
        new(54, Vault, new(-2.3f, 1.9f, 5.6f), new(-.5f, 2.3f, 0), new(-2.2f, 1.9f, 5.2f), new(-.5f, 2.35f, 0), 50),
        new(81, Vats, new(1.5f, 5.2f, 7.2f), new(2.5f, 5.0f, 12), new(1.6f, 5.2f, 7.5f), new(2.5f, 5.0f, 12), 40),
        new(86.4f, Mutant, Vector3.Back, Vector3.Zero, Vector3.Back, Vector3.Zero, 30),
        new(94.2f, Nothing, Vector3.Zero, Vector3.Forward, Vector3.Zero, Vector3.Forward, 40),
        // These two are photographs. Nothing in them moves, and nobody goes nearer.
        new(119, Canyon, new(20, 95, 285), new(6, 36, 0), new(20, 95, 285), new(6, 36, 0), 34),
        new(134, Bridge, new(1.5f, 5.5f, 17), new(.8f, -1.2f, 0), new(1.5f, 5.5f, 17), new(.8f, -1.2f, 0), 46),
    ];

    /// <summary>When each picture is laid on and taken away.</summary>
    private static readonly (float From, float Until)[] Seen =
        [
            (1.4f, 8.8f),
            (8.8f, 15),
            (15, 21),
            (21, 30),
            (30, 37),
            (37, 50.2f),
            (54, 69.2f),
            (69.2f, 81),
            (81, 86.4f),
            (86.4f, 94.2f),
            (99.6f, 119),
            (119, 134),
            (134, Length)];

    // Moments of films that tell these stories at length. Whoever walks the desert has been caught in the middle of a step.
    private static readonly (float From, float Until, float Begins, float Pace)[] Tales = [(69.2f, 81, 6, 1), (94.2f, 119, 5.6f, 0)];

    private static readonly ClassicFilmName[] Makers =
    [
        new(7, 12.4f, .03f, false, "Lead Programmer", "JESSE REYNOLDS"),
        new(14, 19.8f, .70f, true, "Lead Artists", "GARY PLATNER", "TRAMELL RAY ISAAC"),
        new(22, 28.2f, .03f, false, "Lead Designers", "FEARGUS URQUHART", "MATTHEW J. NORTON"),
        new(30, 36, .66f, true, "Programmers", "THOMAS FRENCH", "CHRIS HOLLAND", "ROBERT HERTENSTEIN", "NICK KESTING", "DAN SPITZLEY"),
        new(38, 43.4f, .03f, false, "Artists", "SCOTT RODENHIZER", "ROBERT COLLIER", "BRIAN K. MENZE", "JEFF McATEER", "CHRISTOPHER JONES"),
        new(46, 52, .70f, true, "Designers", "JOHN DEILEY", "CHRIS AVELLONE", "JASON G SUINN", "DAVID HENDEE", "DAVID \"ZEB\" COOK", "COLIN McCOMB"),
        new(54, 60, .03f, false, "Technical Designer", "SCOTT EVERTS"),
        new(62, 68, .70f, true, "Quality Assurance", "GREG BAUMEISTER", "STEVE McLAFFERTY", "DENNIS PRESNELL", "CHAD NICHOLAS", "EDWARD HYLAND"),
        new(70, 76, .03f, false, "Music", "MARK MORGAN", "RICK JACKSON"),
        new(78, 83, .72f, true, "Audio Director", "CHARLES DEENEN"),
        new(86, 91, .03f, false, "Audio", "CHRIS BORDERS", "PAUL MENICINI", "CRAIG DUMAN", "DAVID FARMER", "KEVIN FRAYSER", "FRANK SZICK", "TIM WALSTON"),
        new(94, 99.4f, .74f, true, "Line Producer", "FRED HATCH"),
        new(102, 107.4f, .03f, false, "Producer", "ERIC DeMILT"),
        new(110, 115.4f, .68f, true, "Black Isle Studios Director", "FEARGUS URQUHART"),
    ];

    // They work through the night: bent over the desks, and only the heads turn to one another.
    private static readonly ClassicBearing[] Working =
    [
        new("Bip01 Spine", new(-14, 0, 0), Wanders: new(2, 3, 2)),
        new("Bip01 Spine1", new(-12, 0, 0), Wanders: new(2, 5, 2)),
        new("Bip01 Neck", new(-8, 0, 0), Wanders: new(4, 12, 3)),
        new("Bip01 Head", new(-8, 0, 0), Wanders: new(5, 18, 4)),
        new("Bip01 R UpperArm", new(34, 0, 0), Wanders: new(5, 0, 0)),
        new("Bip01 R Forearm", new(44, 0, 0), Wanders: new(8, 0, 0)),
        new("Bip01 L UpperArm", new(28, 0, 0), Wanders: new(4, 0, 0)),
        new("Bip01 L Forearm", new(48, 0, 0)),
    ];

    // Too tired to cry. The head leans to one side, the eyes look up, and one hand has come up to the face.
    private static readonly ClassicBearing[] Tired =
    [
        new("Bip01 Spine1", new(-8, 0, -6), Wanders: new(2, 1, 1)),
        new("Bip01 Neck", new(4, 8, -8), Wanders: new(2, 3, 1.5f)),
        new("Bip01 Head", new(14, 14, -10), Wanders: new(3, 5, 2)),
        new("Bip01 R UpperArm", new(58, 0, -26), Wanders: new(1, 0, 0)),
        new("Bip01 R Forearm", new(120, 0, -22), Wanders: new(2, 0, 0)),
    ];

    private static readonly ClassicBearing[] Glowering =
    [
        new("Bip01 Neck", new(-6, 0, 0), Wanders: new(1.5f, 3, 1.5f)),
        new("Bip01 Head", new(2, 0, 4), Wanders: new(2, 6, 3)),
    ];

    private static readonly ClassicBearing[] Given =
    [
        new("head", new(26, 0, 6), Wanders: new(4, 10, 5)),
        new("belly", new(3, 0, 0), Wanders: new(2, 3, 1.5f)),
        new("hips", Vector3.Zero, Wanders: new(0, 3, 1)),
    ];

    private readonly ClassicOldFilm _print = new(grey: 1, soft: 1.7f);
    private readonly ClassicFilmNames _names = new(Makers);
    private readonly ClassicBlastCloud _cloud = new(cap: 350, stem: 1.0f, bright: 1.1f, seed: 5, trunk: .33f, folds: 7) { Position = new(0, 0, -2200) };
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts, Vector3 Looks)> _people = [];
    private ClassicFilmWithin[] _tales = [];
    private ClassicGearDoor _door = null!;
    private ClassicActing _glowers = null!, _hangs = null!;
    private Skeleton3D _mutant = null!;

    protected override void Build()
    {
        Place(Nothing, Indoors(Colors.Black, 0));
        ThinkingMachines();
        OldCity();
        StreetPoster();
        DaylightCloud();
        TiredGirl();
        FlattenedCity();
        Place(Vault, Indoors(new("6a6c6e"), .32f)).AddChild(_door = new(Stage));
        BoundBeforeTheVats();
        MutantFace();
        Mountains();
        BridgeToTheTemple();
        _tales = [new(new ClassicSuitFilm(Stage)), new(new ClassicWalkFilm(Stage, female: false))];
        foreach (var tale in _tales) AddChild(tale);
        AddChild(_print);
        AddChild(_names);
    }

    internal override IEnumerable<TimeSpan> Rehearsal => [.. base.Rehearsal, .. Tales.Select(tale => TimeSpan.FromSeconds(tale.From + .1f))];

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        for (var number = 0; number < _tales.Length; number++)
        {
            var (from, until, begins, pace) = Tales[number];
            if (seconds > from && seconds < until) _tales[number].Show(begins + (seconds - from) * pace); else _tales[number].Rest();
        }
        for (var number = 0; number < _people.Count; number++)
        {
            var (body, acts, looks) = _people[number];
            acts.Play(seconds + number * 13, 0);
            body.Publish(false, 0, looks);
        }
        _cloud.Show((seconds - CloudSeen) * .05f);
        _door.Burn(above: .85f * (.96f + .04f * Mathf.Sin(seconds * 19)), floor: .6f, box: 1.4f);
        _glowers.Play(seconds, 0);
        _hangs.Play(seconds, 0);
        if (Array.FindLast(Cuts, shot => shot.From <= seconds).Place == Mutant) FaceTheMutant(seconds);
        var picture = Seen.Max(row => Mathf.Clamp(Math.Min(seconds - row.From, row.Until - seconds) / .45f, 0, 1));
        _print.Show(seconds, 1, Mathf.SmoothStep(0, 1, picture));
        _names.Show(seconds);
    }

    internal override void Strike()
    {
        foreach (var tale in _tales) tale.Strike();
        base.Strike();
    }

    // From the glass eye to the teeth his face fills the picture, a little from below. He looks toward -Z.
    private void FaceTheMutant(float seconds)
    {
        var head = _mutant.GlobalTransform * _mutant.GetBoneGlobalPose(_mutant.FindBone("Bip01 Head")).Origin;
        var closer = Mathf.Clamp((seconds - 86.4f) / 7.8f, 0, 1);
        Camera.Position = head + new Vector3(-.01f, -.06f, Mathf.Lerp(-.72f, -.64f, closer));
        Camera.LookAt(head + new Vector3(0, .02f, 0));
    }

    private void Employ(Node3D scene, ClassicPlayerBody body, Vector3 at, Vector3 looks, ClassicBearing[] part)
    {
        body.Position = at;
        scene.AddChild(body);
        _people.Add((body, new(body, part), looks));
    }
}
