using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The hall behind the great door of a vault, as it is in the hours when nobody goes out: two hooded lamps, three lights along
/// the floor, and the box that moves the door. The door can roll aside. The wall stands at z = 0, and one looks from +Z.
/// </summary>
internal sealed partial class ClassicGearDoor : Node3D
{
    private const float RollsBy = 4.7f, PullsBy = .16f, WheelRadius = 2.1f, BurnsAbove = 7, BurnsBelow = .7f, BurnsOverBox = 10, BoxGrows = 1.35f;
    /// <summary>The middle of the round opening, and how wide that is.</summary>
    internal static readonly Vector3 Middle = new(0, 2.35f, 0);
    internal const float Opening = 1.72f;
    private static readonly Vector3 Box = new(-3.45f, 1.65f, 1.6f);
    /// <summary>How the box that moves the door hangs. One looks at its face from its own +Z.</summary>
    internal static readonly Transform3D Panel = new(new Basis(Vector3.Up, .34f).Scaled(Vector3.One * BoxGrows), Box);
    private static readonly Color Bulb = new("ffdfae"), Cold = new("e6dcc0"), Sour = new("f2f3a6");

    private readonly Node3D _door;
    private readonly Node3D _glass;
    private readonly Transform3D _shut;
    private readonly List<Light3D> _above = [], _floor = [];
    private readonly List<ShaderMaterial> _hoods = [], _glasses = [];
    private readonly ShaderMaterial _boxBulb;
    private readonly SpotLight3D _overBox;

    internal ClassicGearDoor(ClassicFilmSet set)
    {
        var hall = set.Own("film_gear_hall");
        AddChild(hall);
        _door = hall.GetNode<Node3D>("door");
        _shut = _door.Transform;
        var box = set.Own("film_door_panel");
        box.Transform = Panel;
        AddChild(box);
        // Its red pilot lamp would be the first thing one looks at in the whole hall.
        box.GetNode<Node3D>("pilot").Hide();
        _boxBulb = Shine(box.GetNode<Node3D>("bulb"), "lamp_glow");
        _glass = box.GetNode<Node3D>("eye");
        Shine(_glass, "screen").SetShaderParameter("power", .25f);
        AddChild(_overBox = Beam(Box + new Vector3(.06f, 1.0f, .42f), Box + new Vector3(0, -.4f, .15f), Sour, energy: BurnsOverBox, angle: 46, haze: 1));
        foreach (var side in new[] { 1, 2 })
        {
            var hood = hall.GetNode<Node3D>($"hood_{side}");
            var at = new Vector3(side == 1 ? -2.1f : 2.1f, 4.98f, 1.35f);
            _hoods.Add(Shine(hood, "lamp_glow"));
            var light = Beam(at, new(at.X * .8f, 1.4f, .2f), Bulb, energy: BurnsAbove, angle: 50, haze: 1.6f);
            _above.Add(light);
            AddChild(light);
        }
        foreach (var number in new[] { 1, 2, 3 })
        {
            _glasses.Add(Shine(hall.GetNode<Node3D>($"light_{number}"), "lamp_glow"));
            var light = new OmniLight3D { Position = new((number - 2) * 2.55f, .34f, 1.12f), LightColor = Cold, OmniRange = 2.6f, LightVolumetricFogEnergy = 1.6f };
            _floor.Add(light);
            AddChild(light);
        }
        AddChild(Specks(new(0, 2.4f, 3), around: new(3, 1.6f, 2)));
    }

    /// <summary>What the glass of the box shows.</summary>
    internal void Watch(Material picture) => Dress(_glass, "screen", picture);

    /// <summary>How the lamps burn, each group from 0 to 1.</summary>
    internal void Burn(float above, float floor, float box)
    {
        foreach (var light in _above) light.LightEnergy = BurnsAbove * above;
        foreach (var light in _floor) light.LightEnergy = BurnsBelow * floor;
        foreach (var glass in _hoods) glass.SetShaderParameter("power", 4 * above);
        foreach (var glass in _glasses) glass.SetShaderParameter("power", 2.4f * floor);
        _overBox.LightEnergy = BurnsOverBox * box;
        _boxBulb.SetShaderParameter("power", 3 * box);
    }

    /// <summary>The wheel is first pulled out of the wall and then rolls aside, as far as it turns. Both go from 0 to 1.</summary>
    internal void Move(float pulled, float rolled) => _door.Transform =
        new(new Basis(Vector3.Back, -rolled * RollsBy / WheelRadius) * _shut.Basis, _shut.Origin + new Vector3(rolled * RollsBy, 0, pulled * PullsBy));
}
