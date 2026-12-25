using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Master: the bomb goes off below the Cathedral. A shock runs through its door and its great window, light
/// grows behind all the others, and the whole building is thrown into the evening sky.
/// </summary>
internal sealed partial class ClassicCathedralFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: 3)
{
    private const float Length = 21.5f, FirstBlast = 4.3f, DoorShock = 6.1f, WindowBlows = 8.8f, Rises = 11.2f, LastBlast = 14.2f;
    private const string Outside = "Outside", Door = "Door", Nave = "Nave";
    // Open ground in the south, with hills behind it.
    private static readonly Vector2 Spot = new(738, 742);
    private static readonly Color Evening = new("ff9a55"), Bomb = new("fff0cf"), Ember = new("ff6a2a");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Outside, new(17, 1.4f, 24), new(1, 27, -8), new(16.4f, 1.5f, 23), new(1, 29, -8), 52),
        new(5.7f, Door, new(.5f, 1.5f, 9), new(0, 3.4f, 0), new(.4f, 1.5f, 8.6f), new(0, 3.4f, 0), 42),
        new(7.2f, Nave, new(-1.2f, 1.7f, 9.5f), new(0, 6.6f, 0), new(-.8f, 1.7f, 9), new(0, 6.6f, 0), 48),
        new(10.3f, Outside, new(-62, 4.5f, 118), new(-6, 24, 0), new(-60, 4.8f, 114), new(-6, 24, 0), 38),
    ];

    /// <summary>A piece of something that breaks: where it rests, how it is thrown and turned, and when the shock reaches it.</summary>
    private sealed record Shard(Node3D Node, Transform3D Rest, Vector3 Throw, Vector3 Axis, float Spin, float Delay);

    private Shard[] _walls = [], _panes = [];
    private Node3D _leftLeaf = null!, _rightLeaf = null!;
    private OmniLight3D _under = null!, _behindDoor = null!, _behindWindow = null!;
    private readonly List<(GpuParticles3D Cloud, float At)> _clouds = [];
    private DirectionalLight3D _sun = null!;
    private ShaderMaterial _glass = null!;

    protected override void Build()
    {
        Ruins(Place(Outside, ClassicCountrySky.Air(), country, Spot));
        Entrance(Place(Door, Indoors(new Color("6a5140"), .35f)));
        Window(Place(Nave, Indoors(new Color("41363a"), .22f)));
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        // At first only the roof bursts. The bomb itself comes later and takes all of it.
        var early = seconds < Cuts[^1].From;
        foreach (var shard in _walls) Fly(shard, early ? (shard.Rest.Origin.Y > 24 ? seconds - FirstBlast : 0) : seconds - LastBlast);
        foreach (var pane in _panes) Fly(pane, seconds - WindowBlows);
        var shock = Math.Max(0, seconds - DoorShock);
        var swing = .34f * MathF.Exp(-1.6f * shock) * Mathf.Sin(shock * 11);
        (_leftLeaf.Rotation, _rightLeaf.Rotation) = (new(0, -Math.Abs(swing), 0), new(0, Math.Abs(swing), 0));
        _behindDoor.LightEnergy = 26 * Pulse(shock, 1.1f);
        _behindWindow.LightEnergy = 1.6f * Flicker(seconds) + 60 * Pulse(seconds - WindowBlows, .7f);
        _glass.SetShaderParameter("power", .9f * Flicker(seconds) + 7 * Mathf.SmoothStep(WindowBlows - .5f, WindowBlows + .05f, seconds));
        _under.LightEnergy = early ? 40 * Pulse(seconds - FirstBlast, .8f) : 26 * Mathf.SmoothStep(Rises, LastBlast, seconds) * Flicker(seconds * 1.7f) + 400 * Pulse(seconds - LastBlast, 1.6f);
        _under.OmniRange = early ? 60 : 190;
        _sun.LightEnergy = early ? 1.5f : .75f;
        foreach (var (cloud, begins) in _clouds) if (seconds >= begins && !cloud.Emitting && seconds < begins + .3f) cloud.Restart();
        Shake(seconds);
    }

    // A flash is there at once and dies away.
    private static float Pulse(float since, float lasts) => since < 0 ? 0 : MathF.Exp(-since / lasts * 2.2f) * Mathf.SmoothStep(0, .06f, since);

    private void Shake(float seconds)
    {
        var strength = new[] { FirstBlast + .1f, DoorShock, WindowBlows, LastBlast + .35f }.Where(begins => seconds > begins).Select(begins => MathF.Exp(-(seconds - begins) * 1.8f)).DefaultIfEmpty(0).Max();
        Camera.RotateObjectLocal(Vector3.Right, .012f * strength * Mathf.Sin(seconds * 41));
        Camera.RotateObjectLocal(Vector3.Forward, .010f * strength * Mathf.Sin(seconds * 33 + 1));
    }

    private void Ruins(Node3D scene)
    {
        _sun = ClassicCountrySky.Sun();
        _sun.RotationDegrees = new(-9, 118, 0);
        _sun.LightColor = Evening;
        scene.AddChild(_sun);
        var building = Stand(scene, "film_cathedral_burst", Land.Foot(Vector3.Zero), 0);
        _walls = Shards(building, "piece_", [new(0, 2, -9), new(0, 10, -16)], force: 34, reach: 26);
        Stand(scene, "ruin_street", Land.Foot(new(34, 0, 34)), .5f);
        Stand(scene, "ruin_low_block", Land.Foot(new(52, 0, -6)), -.7f);
        Stand(scene, "ruin_tower_frame", Land.Foot(new(-70, 0, -90)), .4f);
        Stand(scene, "ruin_tower_fallen", Land.Foot(new(78, 0, -70)), -.3f);
        scene.AddChild(_under = new OmniLight3D { Position = Land.Foot(Vector3.Zero) + new Vector3(0, 6, -9), LightColor = Bomb, ShadowEnabled = true, OmniAttenuation = 1.1f });
        Cloud(scene, Burst(new(0, 27, -10), size: 7, Ember), FirstBlast);
        Cloud(scene, Dust(new(0, 24, -10), size: 9), FirstBlast + .15f);
        Cloud(scene, Burst(new(0, 14, -9), size: 24, Bomb), LastBlast);
        Cloud(scene, Dust(new(0, 6, -9), size: 34), LastBlast + .25f);
    }

    private void Entrance(Node3D scene)
    {
        var door = Stand(scene, "film_cathedral_door", Vector3.Zero, 0);
        (_leftLeaf, _rightLeaf) = (door.GetNode<Node3D>("leaf_left"), door.GetNode<Node3D>("leaf_right"));
        scene.AddChild(Beam(new(-6, 7, 11), new(.3f, 3, 0), Evening, energy: 14, angle: 34, haze: .7f));
        scene.AddChild(_behindDoor = new OmniLight3D { Position = new(0, 2.5f, -2.2f), LightColor = Bomb, OmniRange = 14, ShadowEnabled = true, LightVolumetricFogEnergy = 3 });
        Cloud(scene, Dust(new(0, 5.5f, .8f), size: 1.6f), DoorShock);
    }

    private void Window(Node3D scene)
    {
        var nave = Stand(scene, "film_cathedral_nave", Vector3.Zero, 0);
        _glass = Shine(nave, "lamp_glow");
        _panes = Shards(nave, "pane_", [new(0, 5, -4)], force: 17, reach: 9);
        scene.AddChild(_behindWindow = new OmniLight3D { Position = new(0, 7, -3), LightColor = Ember, OmniRange = 26, ShadowEnabled = true, LightVolumetricFogEnergy = 2.4f });
        foreach (var side in new[] { -4.2f, 4.2f })
        {
            scene.AddChild(Flames(new(side, 1.5f, 2.4f)));
            scene.AddChild(new OmniLight3D { Position = new(side, 1.9f, 2.4f), LightColor = new("ffb27a"), LightEnergy = 1.3f, OmniRange = 8, ShadowEnabled = true });
        }
        Cloud(scene, Burst(new(0, 6, -2.5f), size: 5, Bomb), WindowBlows);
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
