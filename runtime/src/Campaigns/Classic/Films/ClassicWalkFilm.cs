using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the first game: whoever saved the vault is sent away from it and walks into the desert. It is the player's
/// own character, seen by one camera that stays behind, and later follows a little way and sinks to the ground.
/// </summary>
internal sealed partial class ClassicWalkFilm(ClassicFilmSet set, bool female) : ClassicStagedFilm
{
    private static readonly Vector3 Away = Vector3.Forward;
    // Somebody tired is slow. Once they stop with both feet on the ground, look back, and go on.
    private const float Pace = .92f, Stride = 1.5f, FeetApart = .25f, SetsOff = 2, GetsGoing = 1.5f, Stops = 1.3f, LooksBackFor = 2.1f;
    private const int StepsBeforeRest = 9;
    private const float RestsAt = SetsOff + GetsGoing / 2 + StepsBeforeRest * Stride / 2 / Pace - Stops / 2;
    // Where the eye stands, how far it follows, and how low it is in the end.
    private const float EyeHigh = 1.42f, EyeLow = .62f, Follows = 14, FollowsFor = 21, Behind = .62f, Tips = -4.2f, TipsLow = .4f;
    private const float FollowPace = .40f, GetsFollowing = 5;
    private static readonly ClassicEvening Morning = new(High: new("26323f"), Low: new("a3abb0"), Glow: new("d3bd9c"), Shaded: new("6f7780"), Lit: new("b3b0a8"), Cover: .22f);

    // Shoulders that hang, a head held low against the sun. What a loud word does to others, the look back does here.
    private static readonly ClassicBearing[] Weary =
    [
        new("Bip01 Spine", new(-4, 0, 0), Stresses: new(1, 5, 0)),
        new("Bip01 Spine1", new(-6, 0, 0), Stresses: new(3, 9, 0), Wanders: new(1, 1, 0)),
        new("Bip01 Spine2", new(-7, 0, 0), Stresses: new(4, 12, 0), Wanders: new(1, 1.5f, 0)),
        new("Bip01 Neck", new(-8, 0, 0), Stresses: new(6, 20, 0), Wanders: new(1.5f, 2, 1)),
        new("Bip01 Head", new(-6, 0, 0), Stresses: new(5, 32, 3), Wanders: new(2.5f, 4, 1.5f)),
        new("Bip01 L Clavicle", new(0, 0, 8)),
        new("Bip01 R Clavicle", new(0, 0, -8)),
        new("Bip01 L UpperArm", new(4, 0, -3), Wanders: new(2, 0, 0)),
        new("Bip01 R UpperArm", new(4, 0, 3), Wanders: new(2, 0, 0)),
    ];

    // The wind comes from the left. Two dry bushes cross the lake in it, one near and one far.
    private static readonly Tumbler[] Bushes = [new(Begins: 15, From: new(-9, -11), Pace: 2.6f, Size: 1), new(Begins: 23, From: new(-26, -34), Pace: 3.1f, Size: 1.25f)];
    private const string DryBush = "meshes/clutter/tumbleweednv.nif";
    private const float BushRadius = .38f;

    private sealed record Tumbler(float Begins, Vector2 From, float Pace, float Size);

    private static readonly string[] Suit = ["Body", "Arms"];

    // Dust of the way: on the boots and legs most, and on what looks upward.
    private const string Dusty = """
        shader_type spatial;
        render_mode blend_mix, depth_draw_never;
        varying float high;
        varying float up;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p);
            f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        void vertex() {
            high = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
            up = normalize(MODEL_NORMAL_MATRIX * NORMAL).y;
        }
        void fragment() {
            float blotches = grain(UV * 14.) * .5 + grain(UV * 37.) * .3 + grain(UV * 90.) * .2;
            float much = .10 + .62 * smoothstep(.85, .05, high) + .16 * smoothstep(.3, .9, up);
            ALBEDO = mix(vec3(.10, .065, .04), vec3(.42, .30, .19), blotches);
            ROUGHNESS = 1.;
            SPECULAR = 0.;
            ALPHA = clamp(much * smoothstep(.28, .72, blotches + much * .28), 0., .82);
        }
        """;

    private readonly List<Node3D> _bushes = [];
    private ClassicPlayerBody _hero = null!;
    private ClassicActing _acting = null!;
    private ClassicDryLake _lake = null!;
    private GpuParticles3D _kicked = null!;
    private Camera3D _eye = null!;

    public override void _Ready()
    {
        // A low sun from the left: it draws every crack of the ground, and a long shadow beside whoever walks.
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy, sun.ShadowBlur) = (new(-16.5f, -80, 0), new("ffdcb4"), 2.5f, .7f);
        (sun.DirectionalShadowMaxDistance, sun.DirectionalShadowSplit1, sun.DirectionalShadowSplit2, sun.DirectionalShadowSplit3) = (220, .02f, .08f, .3f);
        AddChild(sun);
        AddChild(new WorldEnvironment { Environment = Air(sun) });
        AddChild(_lake = new(set));
        Hero();
        foreach (var bush in Bushes)
        {
            var rolls = new Node3D { Scale = Vector3.One * bush.Size };
            var made = set.Assets.Placed(DryBush);
            made.Position = Vector3.Down * BushRadius;
            rolls.AddChild(made);
            AddChild(rolls);
            _bushes.Add(rolls);
        }
        AddChild(Veils());
        AddChild(_kicked = Kicked());
        AddChild(_eye = new() { Fov = 40, Near = .03f, Far = 9000 });
        _eye.MakeCurrent();
    }

    private static Godot.Environment Air(DirectionalLight3D sun)
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(Morning, sun.Basis.Z);
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("8c97a6"), .36f);
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity, air.FogDepthCurve) = (new("858f99"), 8, 1000, .66f, .42f);
        (air.AdjustmentSaturation, air.AdjustmentContrast) = (.95f, 1.08f);
        return air;
    }

    private void Hero()
    {
        _hero = set.Assets.Humanoid(female ? "art/critters/hfjmpsaa.frm" : "art/critters/hmjmpsaa.frm", set.Hero)
            ?? throw new InvalidOperationException("There is nobody to walk into the desert.");
        AddChild(_hero);
        _acting = new(_hero, Weary);
        var dust = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Dusty }) });
        // Hair is made of thin sheets, and no dust lies on eyes; so it goes on the suit alone.
        foreach (var mesh in _hero.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().Where(mesh => Suit.Any(part => mesh.Name.ToString().Contains(part, StringComparison.OrdinalIgnoreCase))))
            mesh.MaterialOverlay = dust;
        _hero.Wear(set.Own("film_hip_holster"), "Bip01 Pelvis", new Basis(Vector3.Up, Mathf.Pi / 2), new(.185f, .06f, .01f));
        _hero.Wear(set.Own("film_shoulder_pad"), "Bip01 L Clavicle", new Basis(Vector3.Up, Mathf.Pi) * new Basis(Vector3.Forward, .24f) * Basis.FromScale(Vector3.One * 1.42f), new(-.125f, .015f, .029f));
        // Strap and pouches are cut to the body, so they hardly need a way from their joint. A woman's strap is a little narrower.
        _hero.Wear(set.Own("film_walk_strap"), "Bip01 Spine2", Basis.FromScale(Vector3.One * (female ? .93f : 1)), female ? new(0, -.012f, .004f) : new(0, 0, .014f));
        _hero.Wear(set.Own("film_walk_pouches"), "Bip01 Pelvis", Basis.Identity, Vector3.Zero);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var gone = Gone(seconds);
        var step = FeetApart + gone / Stride;
        _acting.Play(seconds, Mathf.SmoothStep(RestsAt + Stops * .6f, RestsAt + Stops + .5f, seconds) - Mathf.SmoothStep(RestsAt + Stops + LooksBackFor - .6f, RestsAt + Stops + LooksBackFor + .4f, seconds));
        var rests = _hero.Bearing!;
        // The trunk leans over the foot that carries it, and sinks a little whenever one comes down.
        var (side, sinks) = (Mathf.Cos(step * Mathf.Tau), Mathf.Cos(step * 2 * Mathf.Tau));
        _hero.Bearing = joint => rests(joint) + (joint == "Bip01 Spine" ? new Vector3(1.2f * sinks, 0, 2.2f * side) : joint == "Bip01 Neck" ? new Vector3(1.6f * sinks, 0, -1.4f * side) : Vector3.Zero);
        _hero.Position = _lake.Foot(Away * gone);
        _hero.Publish(true, step, Away);
        // Every foot that comes down throws up a little dust. Whoever stands throws up none.
        _kicked.Position = _hero.Position + Vector3.Up * .05f;
        _kicked.AmountRatio = Gone(seconds + .1f) > gone + .02f ? .25f + .75f * Math.Max(0, sinks) : 0;
        Look(seconds);
        foreach (var (bush, rolls) in Bushes.Zip(_bushes)) Roll(bush, rolls, seconds - bush.Begins);
    }

    private void Look(float seconds)
    {
        var sunk = Mathf.SmoothStep(Follows, Follows + FollowsFor, seconds);
        var ground = _lake.Foot(new(-.05f, 0, Behind - FollowPace * Eased(seconds - Follows, GetsFollowing)));
        _eye.Position = ground + Vector3.Up * Mathf.Lerp(EyeHigh, EyeLow, sunk);
        _eye.RotationDegrees = new(Mathf.Lerp(Tips, TipsLow, sunk), 0, 0);
    }

    // It leaps and lands, turns as far as it rolls, and gusts push it now more and now less.
    private void Roll(Tumbler bush, Node3D rolls, float seconds)
    {
        rolls.Visible = seconds > 0;
        if (seconds <= 0) return;
        var far = bush.Pace * (seconds + .5f * Mathf.Sin(seconds * 1.1f) - .16f * Mathf.Sin(seconds * 2.7f));
        var radius = BushRadius * bush.Size;
        var leap = Math.Abs(Mathf.Sin(far * .95f)) * (.18f + .22f * Mathf.Sin(far * .31f) * Mathf.Sin(far * .31f));
        rolls.Position = _lake.Foot(new(bush.From.X + far, 0, bush.From.Y + .8f * Mathf.Sin(far * .2f))) + Vector3.Up * (radius + leap);
        rolls.Basis = new Basis(Vector3.Forward, far / radius) * new Basis(Vector3.Right, far * .23f) * Basis.FromScale(Vector3.One * bush.Size);
    }

    // Thin veils of dust that the wind drives low over the ground.
    private static GpuParticles3D Veils()
    {
        var veils = Clouds(amount: 170, lasts: 7, wide: new(5, 1.1f), thick: .12f, new()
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
        });
        (veils.Position, veils.Preprocess) = (new(-8, .25f, -24), veils.Lifetime);
        return veils;
    }

    // What a boot throws up hangs for a while, and the wind takes it along.
    private static GpuParticles3D Kicked() => Clouds(amount: 60, lasts: 2.4f, wide: new(.55f, .36f), thick: .22f, new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = .12f,
        Direction = new(.6f, .5f, .4f),
        Spread = 40,
        InitialVelocityMin = .15f,
        InitialVelocityMax = .55f,
        Gravity = new(.25f, .02f, 0),
        ScaleMin = .5f,
        ScaleMax = 1.5f,
    });

    /// <param name="thick">How much of what lies behind one cloud it hides.</param>
    private static GpuParticles3D Clouds(int amount, float lasts, Vector2 wide, float thick, ParticleProcessMaterial moves)
    {
        var fade = NativeHold.Keep(new Gradient { Offsets = [0, .5f, 1], Colors = [new(1, 1, 1, .5f), new(1, 1, 1, .16f), new(1, 1, 1, 0)] });
        var look = NativeHold.Keep(new StandardMaterial3D
        {
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
            VertexColorUseAsAlbedo = true,
            AlbedoColor = new Color(.86f, .74f, .60f, thick),
            AlbedoTexture = NativeHold.Keep(new GradientTexture2D { Gradient = fade, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new(.5f, .5f), FillTo = new(1, .5f), Width = 64, Height = 64 }),
            ProximityFadeEnabled = true,
            ProximityFadeDistance = wide.Y / 2,
        });
        var comes = NativeHold.Keep(new Curve());
        foreach (var (at, value) in new[] { (0f, 0f), (.25f, 1f), (.7f, .8f), (1f, 0f) }) comes.AddPoint(new(at, value));
        moves.AlphaCurve = NativeHold.Keep(new CurveTexture { Curve = comes });
        return new()
        {
            Amount = amount,
            Lifetime = lasts,
            VisibilityAabb = new(new(-60, -5, -60), new(120, 20, 120)),
            DrawPass1 = NativeHold.Keep(new QuadMesh { Size = wide, Material = look }),
            ProcessMaterial = NativeHold.Keep(moves),
        };
    }

    /// <summary>How far they have come: they set off, stop once, and set off again.</summary>
    private static float Gone(float seconds) =>
        Pace * (Eased(seconds - SetsOff, GetsGoing) - Eased(seconds - RestsAt, Stops) + Eased(seconds - RestsAt - Stops - LooksBackFor, GetsGoing));

    // The way that something has gone which came to full speed softly.
    private static float Eased(float since, float within)
    {
        var part = Mathf.Clamp(since / within, 0, 1);
        return within * part * part * part * (1 - part / 2) + Math.Max(0, since - within);
    }
}
