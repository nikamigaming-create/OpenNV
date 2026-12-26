using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Guns;

/// <summary>
/// A gun in tracked hands: its loose pieces follow what the hands do, spare magazines hang at the belt, dropped ones fall,
/// and until the gun is ready the next thing to do is written beside it and glows.
/// </summary>
internal sealed partial class GunInHands : Node3D
{
    // To the left of the body's middle, below the eyes and in front, where the off hand falls.
    private static readonly Vector3 Belt = new(-.18f, -.45f, -.40f);
    private const float BeltReach = .16f;
    private static readonly Lazy<StandardMaterial3D> Glow = new(() => new()
    {
        AlbedoColor = new(.35f, 1, .45f, .35f),
        Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
        ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
        CullMode = BaseMaterial3D.CullModeEnum.Back,
    });

    private readonly List<(Node3D Node, Vector3 Speed, double Left)> _falling = [];
    private GunBody _body = null!;
    private Node3D _spare = null!;
    private Label3D _words = null!;
    private MeshInstance3D[] _lit = [];
    private double _pulse;
    private Vector3 _belt;

    internal WorkedGun Gun { get; private set; } = null!;
    internal string Words => _words.Text;
    internal Vector3 BeltPlace => _belt;
    internal bool AtBelt(Vector3 hand) => hand.DistanceTo(_belt) < BeltReach;
    /// <summary>The gun's own space in the world: X towards the muzzle, Y up.</summary>
    internal Transform3D Frame => _body.Frame;
    internal Func<Vector3, float>? Floor { get; set; }
    /// <summary>Whether the next thing to do is shown. Asked for once, it holds for every gun.</summary>
    internal static bool Guide { get; set; } = true;

    internal void Configure(GunBody body, GunHandling how, IGunSupply supply, NativeXrArm? otherArm = null)
    {
        Name = "GunInHands";
        TopLevel = true;
        ProcessMode = ProcessModeEnum.Always;
        Gun = new(how, supply);
        _body = body;
        _spare = _body.Copy(true);
        AddChild(_spare);
        _spare.Visible = false;
        _words = new Label3D
        {
            PixelSize = .00034f,
            FontSize = 48,
            OutlineSize = 14,
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
            NoDepthTest = true,
            Modulate = new("b8ffc0"),
            Visible = false,
            RenderPriority = 10,
            OutlineRenderPriority = 9,
        };
        AddChild(_words);
        if (otherArm is not null) BeginHolds(otherArm);
        Show(0, null, 0);
    }

    internal void Advance(double seconds, Transform3D head, Transform3D left, Transform3D right, bool leftTracked, bool grip, bool button, float trigger, bool choose = false)
    {
        if (_menuOpen is { } waiting && (_menuWait -= seconds) <= 0)
        {
            _menuOpen = null;
            _menuTaps = 0;
            waiting();
            return;
        }
        Space(Frame.AffineInverse() * right.Origin);
        var facing = -head.Basis.Z;
        facing.Y = 0;
        // Looking straight down at the belt must not spin it round.
        if (facing.LengthSquared() < .05f)
        {
            facing = head.Basis.Y;
            facing.Y = 0;
        }
        var body = Basis.LookingAt(facing.Normalized(), Vector3.Up);
        _belt = head.Origin + body * Belt;
        _turned = body;
        _facing = body * new Basis(Vector3.Forward, Vector3.Up, Vector3.Right);
        // What the hand holds is what has to reach the gun, not the palm behind it.
        var other = Frame.AffineInverse() * (Gun.Carrying ? SpareIn(left) : left).Origin;
        var lying = _falling.Where(row => row.Left < 29.5 && row.Node.GlobalPosition.DistanceTo(left.Origin) < .14f).Select(row => row.Node).FirstOrDefault();
        Gun.Advance(new(other, grip, button, AtBelt(left.Origin) || lying is not null, seconds, leftTracked, choose));
        // What was dropped can be picked up again. Its rounds went back to the bag, so it counts as any other spare.
        if (lying is { } taken && Gun.Carrying && !_wasCarrying)
        {
            _falling.RemoveAll(row => row.Node == taken);
            taken.QueueFree();
        }
        foreach (var what in Gun.Events) if (what is GunEvent.Eject) Fall(left);
        Show(trigger, left, seconds);
        Hold(left, (float)seconds);
        Point(left, body);
        Drop(seconds);
        _pulse += seconds;
        _told -= seconds;
    }

    private string _tale = "";
    private double _told;
    /// <summary>Says something beside the gun for a moment, where no other display is in sight.</summary>
    internal void Tell(string what)
    {
        _tale = what;
        _told = 1.6;
    }
    private Action? _menuOpen;
    private double _menuWait;
    private int _menuTaps;
    /// <summary>Three quick taps of the menu button show or hide the guide, and it says which. One tap, after a moment, is still the menu.</summary>
    internal string? TapMenu(Action open)
    {
        _menuOpen = open;
        _menuWait = .35;
        if (++_menuTaps < 3) return null;
        _menuTaps = 0;
        _menuOpen = null;
        Guide = !Guide;
        return Guide ? "Reloading guide on." : "Reloading guide off.";
    }

    /// <summary>Where the last thing that was dropped lies, while a hand may pick it up again.</summary>
    internal Vector3? Dropped => _falling.Count > 0 && _falling[^1] is { Left: < 29.5 } last ? last.Node.GlobalPosition : null;
    internal int Lying => _falling.Count;
    private bool _wasCarrying;
    private void Show(float trigger, Transform3D? left, double seconds)
    {
        var how = Gun.How;
        _body.Show(Gun, trigger, seconds);
        _spare.Visible = Gun.Carrying || Gun.HasSpare;
        if (Gun.Entering is { } way)
        {
            var feed = GunHandling.Three(how.Feed.Way);
            _spare.GlobalTransform = Frame * new Transform3D(Basis.Identity, GunHandling.Three(how.Feed.Grab) + feed.Normalized() * way);
        }
        else if (Gun.Carrying && left is { } hand) _spare.GlobalTransform = SpareIn(hand);
        else _spare.GlobalTransform = BeltSpare;
        _wasCarrying = Gun.Carrying;
    }

    // The part to reach for glows, and says what to do with it.
    private void Point(Transform3D left, Basis body)
    {
        var how = Gun.How;
        var step = Gun.Step;
        IEnumerable<Node3D> part = [];
        var at = Vector3.Zero;
        switch (step)
        {
            case GunStep.TakeSpare or GunStep.Insert:
                part = [_spare];
                at = step == GunStep.Insert ? Frame * GunHandling.Three(how.Feed.Grab) : _belt;
                break;
            case GunStep.Eject:
                part = _body.Piece(how.Feed.Piece);
                at = Frame * GunHandling.Three(how.Feed.Grab);
                break;
            case GunStep.Open or GunStep.Close or GunStep.Work or GunStep.LetGo:
                part = _body.Piece(how.Work!.Piece);
                at = Frame * (GunHandling.Three(how.Work.Grab) + GunHandling.Three(how.Work.Way) * Gun.Open);
                break;
        }
        foreach (var mesh in _lit) if (IsInstanceValid(mesh)) mesh.MaterialOverlay = null;
        _lit = !Guide ? [] : [.. part.SelectMany(node => node.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Concat(node is MeshInstance3D own ? [own] : []))];
        Glow.Value.AlbedoColor = Glow.Value.AlbedoColor with { A = .22f + .16f * MathF.Sin((float)_pulse * 5) };
        foreach (var mesh in _lit) mesh.MaterialOverlay = Glow.Value;
        var told = _told > 0;
        _words.Visible = told || Guide && step != GunStep.Ready;
        if (!_words.Visible)
        {
            _words.Text = "";
            return;
        }
        _words.Text = told ? _tale : Say(step, how);
        if (step is GunStep.NoAmmunition or GunStep.Ready || told) at = Frame.Origin;
        // Beside the hands, never across the thing it talks about.
        _words.GlobalPosition = at + Vector3.Up * .13f - body.X * .1f;
    }

    internal static string Say(GunStep step, GunHandling how)
    {
        var piece = how.Feed.Piece;
        bool Is(string word) => piece.Contains(word, StringComparison.OrdinalIgnoreCase);
        var single = how.Feed.Kind == "rounds";
        var thing = Is("cell") || Is("battery") ? "cell" : Is("shells") && !single ? "pair of shells" : Is("shell") ? "shell" : Is("rocket") ? "rocket" : Is("tank") ? "tank" : Is("drum") ? "drum" : Is("loader") ? "speed loader" : Is("box") || Is("ammo") ? "belt box" :
            piece is "clip" or "##CClip" ? "clip" : Is("needles") ? "needle pack" : Is("spike") ? "handful of spikes" : Is("carton") ? "carton" : Is("round") || single ? "round" : "magazine";
        var part = how.Work?.Name ?? how.Work?.Piece ?? "action";
        return step switch
        {
            GunStep.NoAmmunition => "No ammunition",
            GunStep.Eject => how.Feed.Pull ? $"Pull out the empty {thing}" : $"Press A to drop the empty {thing}",
            GunStep.TakeSpare => $"Take a {thing} from your belt",
            GunStep.Insert => $"Push the {thing} home",
            GunStep.Open => how.Work is { Chambers: true } or { Springs: true } ? $"Pull the {part} back" : $"Press A to open the {part}",
            GunStep.Close => $"Close the {part}",
            GunStep.Work => how.Work!.Springs ? $"Pull the {part} back" : $"Work the {part}",
            GunStep.LetGo => how.Work!.Springs ? "Let go" : $"Push the {part} forward again",
            _ => "",
        };
    }

    private void Fall(Transform3D left)
    {
        // From the hand when it was let go there, otherwise out of the gun.
        var how = Gun.How;
        var hand = _wasCarrying;
        var dropped = _body.Copy(Gun.HasSpare && hand);
        AddChild(dropped);
        dropped.GlobalTransform = hand ? _spare.GlobalTransform : Frame * new Transform3D(Basis.Identity, GunHandling.Three(how.Feed.Grab) + GunHandling.Three(how.Feed.Way) * .5f);
        _falling.Add((dropped, hand ? Vector3.Zero : Frame.Basis * GunHandling.Three(how.Feed.Way).Normalized() * .9f, 30));
        if (_falling.Count > 6)
        {
            _falling[0].Node.QueueFree();
            _falling.RemoveAt(0);
        }
    }

    private void Drop(double seconds)
    {
        for (var index = _falling.Count - 1; index >= 0; index--)
        {
            var (node, speed, left) = _falling[index];
            left -= seconds;
            if (left <= 0)
            {
                node.QueueFree();
                _falling.RemoveAt(index);
                continue;
            }
            var floor = Floor?.Invoke(node.GlobalPosition) ?? node.GlobalPosition.Y - 1;
            var place = node.GlobalPosition + speed * (float)seconds;
            if (place.Y > floor + .02f)
            {
                speed += Vector3.Down * 9.81f * (float)seconds;
                node.GlobalPosition = place;
                node.RotateObjectLocal(Vector3.Forward, 2.4f * (float)seconds);
            }
            else
            {
                node.GlobalPosition = new(place.X, floor + .02f, place.Z);
                speed = Vector3.Zero;
            }
            _falling[index] = (node, speed, left);
        }
    }
}
