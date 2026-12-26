using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Master: the bomb goes off below the Cathedral. Its roof bursts against the evening sky, the shock throws
/// the door out and blows in the great window, light grows behind all the others, and then the whole building goes up.
/// </summary>
internal sealed partial class ClassicCathedralFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: 3)
{
    private const float Length = 21.5f, FirstBlast = 3.6f, DoorShock = 6.6f, WindowBlows = 8.5f, Rises = 9.8f, LastBlast = 13.3f;
    // How high the first blast reaches down, and how far the eye is tilted while it looks up at the wall.
    private const float RoofBegins = 24, Tilt = -.36f;
    // The last burst swallows the building for so long before its light blinds the eye.
    private const float Blinds = 1.5f;
    private const string Outside = "Outside", Door = "Door", Nave = "Nave";
    // Open ground in the south, with hills behind it.
    private static readonly Vector2 Spot = new(738, 742);
    private static readonly Color Sunset = new("ff8a45"), Bomb = new("fff0cf"), Ember = new("ff6a2a"), Soot = new("2a1f1c"), SootLit = new("a4623c"), Dirt = new("4a3529"), DirtLit = new("d18a55");
    private static readonly ClassicEvening Evening = new(High: new("2c2e42"), Low: new("d8793a"), Glow: new("ff9c4a"), Shaded: new("4a3a42"), Lit: new("f0915a"), Cover: .55f);

    // Outside, an eye is so high above the ground where it stands; what it looks at is measured from the foot of the building.
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Outside, new(10.5f, 1.7f, 8.5f), new(3.2f, 22.5f, -10), new(10, 1.8f, 7.9f), new(3.2f, 24, -10), 44),
        new(5.7f, Door, new(.9f, 1.55f, 6.3f), new(-.1f, 2.7f, 0), new(.75f, 1.55f, 5.9f), new(-.1f, 2.7f, 0), 42),
        new(7.35f, Nave, new(-1.1f, 1.7f, 7.6f), new(.1f, 6.5f, 0), new(-.8f, 1.6f, 7.1f), new(.1f, 6.7f, 0), 52),
        new(Rises, Outside, new(-45, 1.7f, 56), new(0, 25, -8), new(-43.6f, 1.9f, 54.2f), new(0, 25, -8), 46),
    ];

    private ClassicShot[] _shots = Cuts;
    protected override ClassicShot[] Shots => _shots;

    /// <summary>A piece of something that breaks: where it rests, how it is thrown and turned, and when the shock reaches it.</summary>
    private sealed record Shard(Node3D Node, Transform3D Rest, Vector3 Throw, Vector3 Axis, float Spin, float Delay);

    // What the first blast leaves is gone before the building is seen whole.
    private readonly List<(ClassicFireball Fire, float At, float Until)> _fires = [];
    private readonly List<(GpuParticles3D Cloud, float At)> _clouds = [];
    private readonly ClassicLightRays _rays = new(above: .85f, reach: .8f);
    private Shard[] _walls = [], _panes = [], _leaves = [];
    private Godot.Environment _air = null!;
    private OmniLight3D _under = null!, _behindDoor = null!, _candles = null!;
    private SpotLight3D _behindWindow = null!;
    private GpuParticles3D _roof = null!;
    private ShaderMaterial _glass = null!, _windows = null!;
    private Vector3 _foot;

    protected override void Build()
    {
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy) = (new(-5, 168, 0), Sunset, 1.6f);
        var ruins = Place(Outside, _air = Dusk(sun), country, Spot);
        ruins.AddChild(sun);
        // The sky behind the eye still gives the dark side of everything a little shape.
        ruins.AddChild(new DirectionalLight3D { RotationDegrees = new(-22, 62, 0), LightColor = new("b98a8c"), LightEnergy = .34f, LightSpecular = .3f });
        Land.Grown = false;
        _foot = Land.Foot(Vector3.Zero);
        _shots = [.. Cuts.Select(OnLand)];
        Ruins(ruins, sun.Basis.Z);
        Entrance(Place(Door, Dim(new Color("4a3c38"), .16f)));
        Window(Place(Nave, Dim(new Color("4a4450"), .4f)));
        Camera.AddChild(_rays);
    }

    private ClassicShot OnLand(ClassicShot shot) => shot.Place != Outside ? shot : shot with
    {
        Eye = Land.Foot(shot.Eye) + Vector3.Up * shot.Eye.Y,
        LastEye = Land.Foot(shot.LastEye) + Vector3.Up * shot.LastEye.Y,
        Aim = shot.Aim + Vector3.Up * _foot.Y,
        LastAim = shot.LastAim + Vector3.Up * _foot.Y,
    };

    private static Godot.Environment Dusk(DirectionalLight3D sun)
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(Evening, sun.Basis.Z);
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("65566c"), .42f);
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity) = (new("a8653c"), 30, 1500, .85f);
        (air.GlowIntensity, air.GlowBloom, air.GlowHdrThreshold, air.AdjustmentSaturation) = (.7f, .06f, 1, 1.05f);
        return air;
    }

    private static Godot.Environment Dim(Color ambient, float energy)
    {
        var air = Indoors(ambient, energy);
        (air.VolumetricFogLength, air.VolumetricFogDensity, air.GlowIntensity) = (26, .012f, .7f);
        return air;
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        // At first only the roof bursts. The bomb itself comes later and takes all of it.
        var early = seconds < Rises;
        foreach (var shard in _walls) Fly(shard, early ? (shard.Rest.Origin.Y > RoofBegins ? seconds - FirstBlast : 0) : seconds - LastBlast);
        foreach (var leaf in _leaves) Fly(leaf, seconds - DoorShock);
        foreach (var pane in _panes) Fly(pane, seconds - WindowBlows);
        foreach (var (fire, begins, until) in _fires) fire.Show(seconds < until ? seconds - begins : -1);
        foreach (var (cloud, begins) in _clouds) if (seconds >= begins && !cloud.Emitting && seconds < begins + .3f) cloud.Restart();
        Light(seconds, early);
        Tremble(seconds, early);
    }

    private void Light(float seconds, bool early)
    {
        // The light in the windows is a glimmer for long, and then grows fast.
        var grows = Mathf.Pow(Mathf.SmoothStep(Rises, LastBlast, seconds), 1.8f);
        _behindDoor.LightEnergy = .8f * Flicker(seconds) + 40 * Pulse(seconds - DoorShock, 1.6f);
        _behindWindow.LightEnergy = 5 * Flicker(seconds) + 60 * Pulse(seconds - WindowBlows, 1.6f);
        _candles.LightEnergy = 1.1f * Flicker(seconds * 1.3f);
        _glass.SetShaderParameter("power", .8f * Flicker(seconds * .7f) + 9 * Mathf.SmoothStep(WindowBlows - .35f, WindowBlows + .05f, seconds));
        _windows.SetShaderParameter("power", early ? 1.1f : 1.1f + 11 * grows * Flicker(seconds * 1.7f));
        _windows.SetShaderParameter("white", early ? 0 : grows);
        _roof.Visible = early;
        _under.LightEnergy = early ? 60 * Pulse(seconds - FirstBlast, 1.8f) : 5 * grows * Flicker(seconds * 1.7f) + 420 * Pulse(seconds - LastBlast, 2.6f);
        // What is left goes on burning, and lights the rubble before the eye.
        var burns = Mathf.SmoothStep(LastBlast + .8f, LastBlast + 2.4f, seconds);
        _under.LightEnergy += 55 * burns * Flicker(seconds);
        _under.LightColor = Bomb.Lerp(Ember, burns);
        _under.OmniRange = early ? 60 : 190;
        // The flash is more than the eye can bear.
        _air.TonemapExposure = 1.1f * (1 + (early ? .9f * Pulse(seconds - FirstBlast, .9f) : 9 * Pulse(seconds - LastBlast - Blinds, .9f)));
        var (source, strength) = seconds switch
        {
            < 5.7f => (_foot + new Vector3(1, 24, -10), .4f * Pulse(seconds - FirstBlast, 2.6f)),
            < 7.35f => (new Vector3(0, 2.6f, -3), 1.8f * Mathf.SmoothStep(DoorShock - .1f, DoorShock + .1f, seconds)),
            < Rises => (new Vector3(.2f, 7.6f, -4), .06f + 1.9f * Mathf.SmoothStep(WindowBlows - .3f, WindowBlows, seconds)),
            _ => (_foot + new Vector3(0, 13, -10), 2.6f * grows * (1 - Mathf.SmoothStep(LastBlast + .05f, LastBlast + .45f, seconds))),
        };
        _rays.Stream(Camera, source, strength);
    }

    // A flash is there at once and dies away.
    private static float Pulse(float since, float lasts) => since < 0 ? 0 : MathF.Exp(-since / lasts * 2.2f) * Mathf.SmoothStep(0, .06f, since);

    private void Tremble(float seconds, bool early)
    {
        if (early && seconds < Cuts[1].From) Camera.RotateObjectLocal(Vector3.Back, Tilt);
        var strength = new[] { FirstBlast + .1f, DoorShock, WindowBlows, LastBlast + .35f }.Where(begins => seconds > begins).Select(begins => MathF.Exp(-(seconds - begins) * 1.8f)).DefaultIfEmpty(0).Max();
        // Before the end the ground hums, and louder all the time.
        strength = Math.Max(strength, .22f * Mathf.SmoothStep(Rises + 1, LastBlast, seconds));
        Camera.RotateObjectLocal(Vector3.Right, .012f * strength * Mathf.Sin(seconds * 41));
        Camera.RotateObjectLocal(Vector3.Forward, .010f * strength * Mathf.Sin(seconds * 33 + 1));
    }

    private void Ruins(Node3D scene, Vector3 light)
    {
        var building = Stand(scene, "film_cathedral_burst", _foot, 0);
        _walls = Shards(building, "piece_", [new(0, 2, -9), new(0, 10, -16)], force: 34, reach: 26);
        _windows = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Lit }) });
        foreach (var glass in new[] { "glow_warm", "glow_ember", "glow_green" }) Dress(building, glass, _windows);
        // The torn road and the rubble stand before the last shot, on both sides of its eye.
        var before = Stage.Own("film_broken_road");
        foreach (var (part, at, turn) in new[] { ("broken_road", new Vector3(-25, 0, 47), -.45f), ("rubble_bank", new(-43, 0, 42), -.75f) })
        {
            var piece = before.GetNode<Node3D>(part);
            (piece.Position, piece.Rotation) = (Land.Foot(at), new(0, turn, 0));
        }
        scene.AddChild(before);
        foreach (var (model, at, turn) in new[]
        {
            ("ruin_low_block", new Vector3(56, 0, -30), -.7f), ("ruin_tower_frame", new(98, 0, -96), .4f),
            ("ruin_tower_fallen", new(30, 0, -120), -.3f), ("ruin_tower_art_deco", new(-58, 0, -88), .9f),
        })
            Stand(scene, model, Land.Foot(at), turn);
        scene.AddChild(_under = new OmniLight3D { Position = _foot + new Vector3(0, 14, -4), LightColor = Bomb, ShadowEnabled = true, OmniAttenuation = 1.1f });
        foreach (var (at, blaze) in new (Vector3, ClassicBlaze)[]
        {
            (new(1, 29, -11), new(Wide: 13, Bursts: .5f, Cools: 2.4f, Climbs: 3)),
            (new(9, 25, -12), new(Wide: 9, Bursts: .6f, Cools: 2.4f, Climbs: 3)),
            (new(-8, 32, -13), new(Wide: 11, Bursts: .7f, Cools: 2.4f, Climbs: 5)),
            (new(3, 42, -12), new(Wide: 12, Bursts: .8f, Cools: 2.4f, Climbs: 6)),
        })
            Burn(scene, _foot + at, blaze, FirstBlast, light, Soot, SootLit);
        foreach (var (at, blaze, late) in new (Vector3, ClassicBlaze, float)[]
        {
            (new(0, 6, -9), new(Wide: 46, Bursts: 1, Cools: 2.9f, Climbs: 7, Smoulders: .30f), 0),
            (new(-14, 4, -2), new(Wide: 24, Bursts: .9f, Cools: 2.4f, Climbs: 4), .12f),
            (new(17, 5, -12), new(Wide: 26, Bursts: 1, Cools: 2.6f, Climbs: 5), .2f),
            (new(2, 40, -10), new(Wide: 36, Bursts: 1, Cools: 3.1f, Climbs: 9, Smoulders: .24f), .12f),
        })
            Burn(scene, _foot + at, blaze, LastBlast + late, light, Soot, SootLit);
        // Dust rolls outward over the ground all round.
        const int Rolls = 11;
        for (var roll = 0; roll < Rolls; roll++)
        {
            var way = Vector3.Back.Rotated(Vector3.Up, Mathf.Tau * roll / Rolls);
            Burn(scene, _foot + new Vector3(0, -2, -9) + way * (27 + roll % 3 * 4), new(Wide: 17 + roll % 4 * 2, Bursts: 2.6f, Cools: 0, Climbs: .8f, Flat: .62f), LastBlast + .35f, light, Dirt, DirtLit);
        }
        // The first blast tears the slats out of the wall by the hundred.
        _roof = Splinters(_foot + new Vector3(1, 25, -8), around: new(9, 7, 7), throws: 30, size: 1.8f);
        _roof.Amount = 1500;
        Cloud(scene, _roof, FirstBlast);
        Cloud(scene, Splinters(_foot + new Vector3(0, 22, -9), around: new(10, 20, 9), throws: 52, size: 3.4f), LastBlast + .1f);
        var embers = Embers(Land.Foot(new(-34, 0, 42)) + Vector3.Up * 3, around: new(11, 3.5f, 11), size: .055f);
        (embers.Emitting, embers.Preprocess) = (false, 0);
        Cloud(scene, embers, LastBlast + 1);
    }

    private void Entrance(Node3D scene)
    {
        var door = Stand(scene, "film_cathedral_door", Vector3.Zero, 0);
        // The left half comes straight at the eye, the right one goes past it.
        _leaves =
        [
            Leaf(door.GetNode<Node3D>("leaf_left"), way: new(3.4f, .9f, 14), spin: 1.5f),
            Leaf(door.GetNode<Node3D>("leaf_right"), way: new(5.5f, 1.6f, 11), spin: -2.4f),
        ];
        scene.AddChild(Beam(new(-5, 7.5f, 9), new(.2f, 2.2f, 0), Sunset, energy: 11, angle: 26, haze: .5f));
        // Grey daylight from the side gives the stone round the door its shape.
        scene.AddChild(new DirectionalLight3D { RotationDegrees = new(-24, 66, 0), LightColor = new("a3a7ab"), LightEnergy = 1.9f, LightSpecular = .3f, LightVolumetricFogEnergy = 0 });
        scene.AddChild(_behindDoor = new OmniLight3D { Position = new(0, 2.8f, -2), LightColor = Bomb, OmniRange = 16, ShadowEnabled = true, LightVolumetricFogEnergy = 3 });
        Burn(scene, new(0, 2.6f, -4), new(Wide: 4.4f, Bursts: .5f, Cools: 2.2f), DoorShock - .02f, Vector3.Up, Soot, SootLit);
        Cloud(scene, Splinters(new(0, 2.6f, -.4f), around: new(1.7f, 2.4f, .1f), throws: 13, size: .3f), DoorShock);
        scene.AddChild(Motes(new(0, 2, 3.5f), around: new(2.5f, 2, 2)));
    }

    private static Shard Leaf(Node3D leaf, Vector3 way, float spin) => new(leaf, leaf.Transform, way, new Vector3(.25f, 1, 0).Normalized(), spin, 0);

    // The windows of the whole building: coloured at first, and white in the end.
    private const string Lit = """
        shader_type spatial;
        uniform float power;
        uniform float white;
        void fragment() {
            ALBEDO = COLOR.rgb * .05;
            ROUGHNESS = .3;
            vec3 fire = mix(vec3(1., .34, .06), vec3(1., .74, .38), white);
            EMISSION = mix(COLOR.rgb * fire, fire, .55 + .4 * white) * power;
        }
        """;

    // Something burns behind the glass, low and to one side, and its light creeps about.
    private const string Stained = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform float power;
        varying vec3 place;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p);
            f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        void vertex() { place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; }
        void fragment() {
            vec2 from = (place.xy - vec2(.5, 7.2)) * vec2(.34, .24);
            float behind = exp(-dot(from, from)) * (.55 + .9 * grain(place.xy * .8 + vec2(TIME * .5, -TIME * 1.3)));
            float dirt = .55 + .45 * grain(place.xy * 5.) * grain(place.xy * 17.) * 2.;
            vec3 glass = COLOR.rgb * mix(vec3(1.), COLOR.rgb, .5);
            ALBEDO = glass * .05;
            ROUGHNESS = .3;
            EMISSION = glass * vec3(1.15, .8, .5) * (.05 + 2.2 * behind) * dirt * power;
        }
        """;

    private void Window(Node3D scene)
    {
        var nave = Stand(scene, "film_cathedral_nave", Vector3.Zero, 0);
        _panes = Shards(nave, "pane_", [new(0, 5, -4)], force: 17, reach: 9);
        _glass = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Stained }) });
        foreach (var pane in _panes)
        {
            Dress(pane.Node, "lamp_glow", _glass);
            // The light from behind comes through the glass; only the leads stand in its way.
            foreach (var mesh in pane.Node.FindChildren("*", nameof(MeshInstance3D), true, false).Append(pane.Node).OfType<MeshInstance3D>()) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        }
        scene.AddChild(_behindWindow = Beam(new(.4f, 9.5f, -7), new(-.2f, 1, 9), Sunset, energy: 5, angle: 40, haze: 2.4f));
        scene.AddChild(_candles = new OmniLight3D { Position = new(0, 1.2f, 4.6f), LightColor = new("ff9d55"), OmniRange = 7, ShadowEnabled = true });
        Burn(scene, new(0, 7.6f, -8), new(Wide: 8, Bursts: .7f, Cools: 2.4f), WindowBlows - .12f, Vector3.Up, Soot, SootLit);
        Cloud(scene, Splinters(new(0, 8, -.3f), around: new(2.6f, 3.6f, .1f), throws: 15, size: .22f), WindowBlows);
        scene.AddChild(Motes(new(0, 3.5f, 4), around: new(3, 3, 2.5f)));
    }

    private void Burn(Node3D scene, Vector3 at, ClassicBlaze blaze, float begins, Vector3 light, Color smoke, Color lit)
    {
        var fire = new ClassicFireball(at, blaze, light, smoke, lit);
        scene.AddChild(fire);
        _fires.Add((fire, begins, begins < Rises ? Rises : Length));
    }

    private void Cloud(Node3D scene, GpuParticles3D cloud, float begins)
    {
        scene.AddChild(cloud);
        _clouds.Add((cloud, begins));
    }

    // Light pieces near a blast fly farthest, and the shock needs a moment to come to those farther away.
    private static Shard[] Shards(Node3D whole, string named, Vector3[] blasts, float force, float reach)
    {
        var dice = new Random(41);
        float Either(float most) => (dice.NextSingle() * 2 - 1) * most;
        return
        [
            .. whole.FindChildren(named + "*", "Node3D", true, false).OfType<Node3D>().Select(node =>
            {
                var blast = blasts.MinBy(at => at.DistanceTo(node.Position));
                var away = node.Position - blast;
                var size = node.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Append(node as MeshInstance3D).OfType<MeshInstance3D>().Select(mesh => mesh.GetAabb().Volume).DefaultIfEmpty(1).Sum();
                var speed = force * (.75f + .5f * dice.NextSingle()) / (1 + away.Length() / reach) / MathF.Pow(1 + size / 40, .3f);
                var way = (away.Normalized() + new Vector3(Either(.25f), .35f + Either(.2f), Either(.25f))).Normalized();
                return new Shard(node, node.Transform, way * speed, new Vector3(Either(1), Either(1), Either(1) + .01f).Normalized(), Either(4.5f) / MathF.Pow(1 + size / 10, .3f), away.Length() / 90);
            }),
        ];
    }

    // Thrown, it falls, and lies where it comes down.
    private static void Fly(Shard shard, float since)
    {
        const float Weight = 9.8f, Floor = .3f;
        var time = Math.Max(0, since - shard.Delay);
        var height = Math.Max(0, shard.Rest.Origin.Y - Floor);
        var lands = (shard.Throw.Y + MathF.Sqrt(shard.Throw.Y * shard.Throw.Y + 2 * Weight * height)) / Weight;
        time = Math.Min(time, lands);
        shard.Node.Transform = new(new Basis(shard.Axis, shard.Spin * time) * shard.Rest.Basis, shard.Rest.Origin + shard.Throw * time + Vector3.Down * (Weight * time * time / 2));
    }
}
