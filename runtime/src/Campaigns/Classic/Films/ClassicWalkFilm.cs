using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the first game: whoever saved the vault is sent away from it and walks into the desert. It is the player's
/// own character on the real land, seen by one camera that stays behind.
/// </summary>
internal sealed partial class ClassicWalkFilm(ClassicFilmSet set, ClassicCountry country, bool female) : ClassicStagedFilm
{
    // A dry lake west of the Hub, with mountains to the north of it.
    private static readonly Vector2 Lake = new(738, 742);
    private static readonly Vector3 Away = Vector3.Forward;
    private const float SetsOff = 2, GetsGoing = 1.2f, Pace = 1.35f, Stride = 1.55f;

    // The wind comes from the left. Two dry bushes cross the lake in it, one near and one far, while nobody else is there.
    private static readonly Tumbler[] Bushes = [new(Begins: 11, From: new(-9, -13), Pace: 2.6f, Size: 1), new(Begins: 19, From: new(-26, -34), Pace: 3.1f, Size: 1.25f)];
    private const string DryBush = "meshes/clutter/tumbleweednv.nif";
    private const float BushRadius = .38f;

    private sealed record Tumbler(float Begins, Vector2 From, float Pace, float Size);

    private readonly List<Node3D> _bushes = [];
    private ClassicPlayerBody _hero = null!;
    private (Node Parent, Vector3 Position, bool Visible) _home;

    public override void _Ready()
    {
        _home = (country.GetParent(), country.Position, country.Visible);
        country.Reparent(this, keepGlobalTransform: false);
        country.Visible = true;
        country.Anchor(Lake, Vector3.Zero);
        country.Look(Vector3.Zero);
        country.Finish();
        AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() });
        var sun = ClassicCountrySky.Sun();
        sun.RotationDegrees = new(-15, -66, 0);
        sun.LightColor = new Color("ffd6a2");
        sun.LightEnergy = 1.75f;
        AddChild(sun);
        _hero = set.Assets.Humanoid(female ? "art/critters/hfjmpsaa.frm" : "art/critters/hmjmpsaa.frm", set.Hero)
            ?? throw new InvalidOperationException("There is nobody to walk into the desert.");
        AddChild(_hero);
        foreach (var bush in Bushes)
        {
            var rolls = new Node3D { Scale = Vector3.One * bush.Size };
            var made = set.Assets.Placed(DryBush);
            made.Position = Vector3.Down * BushRadius;
            rolls.AddChild(made);
            AddChild(rolls);
            _bushes.Add(rolls);
        }
        AddChild(Dust());
        var camera = new Camera3D { Position = new(.16f, 1.28f, .78f), Fov = 40, Near = .03f, Far = 9000 };
        AddChild(camera);
        camera.MakeCurrent();
    }

    internal override void Show(TimeSpan at)
    {
        var gone = Gone((float)at.TotalSeconds - SetsOff);
        _hero.Position = country.Foot(Away * gone);
        _hero.Publish(gone > 0, gone / Stride, Away);
        foreach (var (bush, rolls) in Bushes.Zip(_bushes)) Roll(bush, rolls, (float)at.TotalSeconds - bush.Begins);
    }

    // It leaps and lands, turns as far as it rolls, and gusts push it now more and now less.
    private void Roll(Tumbler bush, Node3D rolls, float seconds)
    {
        rolls.Visible = seconds > 0;
        if (seconds <= 0) return;
        var far = bush.Pace * (seconds + .5f * Mathf.Sin(seconds * 1.1f) - .16f * Mathf.Sin(seconds * 2.7f));
        var radius = BushRadius * bush.Size;
        var leap = Math.Abs(Mathf.Sin(far * .95f)) * (.18f + .22f * Mathf.Sin(far * .31f) * Mathf.Sin(far * .31f));
        rolls.Position = country.Foot(new(bush.From.X + far, 0, bush.From.Y + .8f * Mathf.Sin(far * .2f))) + Vector3.Up * (radius + leap);
        rolls.Basis = new Basis(Vector3.Forward, far / radius) * new Basis(Vector3.Right, far * .23f) * Basis.FromScale(Vector3.One * bush.Size);
    }

    // Thin veils of dust, low over the ground.
    private static GpuParticles3D Dust()
    {
        var fade = NativeHold.Keep(new Gradient { Offsets = [0, .5f, 1], Colors = [new(1, 1, 1, .5f), new(1, 1, 1, .16f), new(1, 1, 1, 0)] });
        var veil = NativeHold.Keep(new StandardMaterial3D
        {
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
            VertexColorUseAsAlbedo = true,
            AlbedoColor = new Color(.80f, .63f, .43f, .10f),
            AlbedoTexture = NativeHold.Keep(new GradientTexture2D { Gradient = fade, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new(.5f, .5f), FillTo = new(1, .5f), Width = 64, Height = 64 }),
            ProximityFadeEnabled = true,
            ProximityFadeDistance = .6f,
        });
        var comes = NativeHold.Keep(new Curve());
        foreach (var (at, value) in new[] { (0f, 0f), (.25f, 1f), (.7f, .8f), (1f, 0f) }) comes.AddPoint(new(at, value));
        return new()
        {
            Amount = 130,
            Lifetime = 7,
            Preprocess = 7,
            Position = new(-8, .25f, -24),
            VisibilityAabb = new(new(-60, -5, -60), new(120, 20, 120)),
            DrawPass1 = NativeHold.Keep(new QuadMesh { Size = new(5, 1.1f), Material = veil }),
            ProcessMaterial = NativeHold.Keep(new ParticleProcessMaterial
            {
                EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
                EmissionBoxExtents = new(26, .2f, 20),
                Direction = Vector3.Right,
                Spread = 6,
                InitialVelocityMin = 1.6f,
                InitialVelocityMax = 3.4f,
                Gravity = Vector3.Zero,
                ScaleMin = .6f,
                ScaleMax = 1.7f,
                AlphaCurve = NativeHold.Keep(new CurveTexture { Curve = comes }),
            }),
        };
    }

    // From standing to an even walk, and never stopping.
    private static float Gone(float seconds) => seconds switch
    {
        <= 0 => 0,
        < GetsGoing => Pace * seconds * seconds / (2 * GetsGoing),
        _ => Pace * (seconds - GetsGoing / 2),
    };

    internal override void Strike()
    {
        country.Reparent(_home.Parent, keepGlobalTransform: false);
        (country.Position, country.Visible) = (_home.Position, _home.Visible);
    }
}
