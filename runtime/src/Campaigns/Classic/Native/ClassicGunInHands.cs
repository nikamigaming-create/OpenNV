using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A gun in tracked hands: its loose pieces follow what the hands do, spare magazines hang at the belt, dropped ones fall,
/// and until the gun is ready the next thing to do is written beside it and glows.
/// </summary>
internal sealed partial class ClassicGunInHands : Node3D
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

    private readonly Dictionary<string, (Node3D Node, Transform3D Home)> _pieces = [];
    private readonly List<(Node3D Node, Vector3 Speed, double Left)> _falling = [];
    private Node3D _model = null!, _spare = null!;
    private Label3D _words = null!;
    private MeshInstance3D[] _lit = [];
    private double _pulse;
    private Vector3 _belt;

    internal ClassicWorkedGun Gun { get; private set; } = null!;
    internal string Words => _words.Text;
    internal Vector3 BeltPlace => _belt;
    /// <summary>The gun's own space in the world: X towards the muzzle, Y up.</summary>
    internal Transform3D Frame => _model.GlobalTransform.Orthonormalized();
    internal Node3D Piece(string name) => _pieces[name].Node;
    internal Func<Vector3, float>? Floor { get; set; }
    internal bool Guide { get; set; } = true;

    internal void Configure(Node3D model, ClassicGunHandling how, IClassicGunSupply supply, NativeXrArm? otherArm = null)
    {
        Name = "ClassicGunInHands"; TopLevel = true; ProcessMode = ProcessModeEnum.Always; Gun = new(how, supply);
        var meshes = model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToArray();
        // The body of the gun is the mesh that holds the others.
        _model = meshes.FirstOrDefault(mesh => mesh.GetChildren().OfType<MeshInstance3D>().Any()) ?? throw new InvalidDataException("This gun has no loose pieces.");
        foreach (var name in how.Pieces)
        {
            var piece = meshes.SingleOrDefault(mesh => mesh.Name.ToString().Equals(name, StringComparison.OrdinalIgnoreCase)) ?? throw new InvalidDataException($"The gun has no {name}.");
            _pieces.Add(name, (piece, piece.Transform));
        }
        _spare = Copy(true); AddChild(_spare); _spare.Visible = false;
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
        AddChild(_words); _arm = otherArm; if (_arm is not null) FitHolds(); Show(0, null);
    }

    // The magazine, or a round, as a thing of its own with its own middle in the hand.
    private Node3D Copy(bool full)
    {
        var how = Gun.How; var root = new Node3D(); var grab = ClassicGunHandling.Three(how.Feed.Grab);
        foreach (var name in how.Feed.Kind == "magazine" && how.Round is { } round && full ? new[] { how.Feed.Piece, round } : [how.Feed.Piece])
        {
            var (node, home) = _pieces[name]; var copy = (Node3D)node.Duplicate(); copy.Visible = true; copy.Transform = home; copy.Position -= grab; root.AddChild(copy);
        }
        return root;
    }

    internal void Advance(double seconds, Transform3D head, Transform3D left, Transform3D right, bool leftTracked, bool grip, bool button, float trigger, bool choose = false)
    {
        Space(Frame.AffineInverse() * right.Origin);
        var facing = -head.Basis.Z; facing.Y = 0;
        // Looking straight down at the belt must not spin it round.
        if (facing.LengthSquared() < .05f) { facing = head.Basis.Y; facing.Y = 0; }
        var body = Basis.LookingAt(facing.Normalized(), Vector3.Up);
        _belt = head.Origin + body * Belt; _body = body; _facing = body * new Basis(Vector3.Forward, Vector3.Up, Vector3.Right);
        // What the hand holds is what has to reach the gun, not the palm behind it.
        var other = Frame.AffineInverse() * (Gun.Carrying ? SpareIn(left) : left).Origin;
        var lying = _falling.Where(row => row.Left < 29.5 && row.Node.GlobalPosition.DistanceTo(left.Origin) < .14f).Select(row => row.Node).FirstOrDefault();
        Gun.Advance(new(other, grip, button, left.Origin.DistanceTo(_belt) < BeltReach || lying is not null, seconds, leftTracked, choose));
        // What was dropped can be picked up again. Its rounds went back to the bag, so it counts as any other spare.
        if (lying is { } taken && Gun.Carrying && !_wasCarrying) { _falling.RemoveAll(row => row.Node == taken); taken.QueueFree(); }
        foreach (var what in Gun.Events) if (what is ClassicGunEvent.Eject) Fall(left);
        Show(trigger, left); Hold(left, (float)seconds); Point(left, body); Drop(seconds); _pulse += seconds;
    }

    private bool _wasCarrying;
    private void Show(float trigger, Transform3D? left)
    {
        var how = Gun.How;
        if (how.Work is { } work)
        {
            var (node, home) = _pieces[work.Piece];
            if (work.Degrees != 0)
            {
                var pivot = ClassicGunHandling.Three(work.Pivot!); var turn = new Transform3D(new Basis(ClassicGunHandling.Three(work.Axis!).Normalized(), Mathf.DegToRad(work.Degrees) * Gun.Open), Vector3.Zero);
                node.Transform = new Transform3D(Basis.Identity, pivot) * turn * new Transform3D(Basis.Identity, -pivot) * home;
            }
            else node.Transform = home.Translated(ClassicGunHandling.Three(work.Way) * Gun.Open);
        }
        if (how.Trigger is { } pull)
        {
            var (node, home) = _pieces["trigger"]; var pivot = ClassicGunHandling.Three(pull.Pivot);
            node.Transform = new Transform3D(Basis.Identity, pivot) * new Transform3D(new Basis(Vector3.Back, -Mathf.DegToRad(pull.Degrees) * Math.Clamp(trigger, 0, 1)), Vector3.Zero) * new Transform3D(Basis.Identity, -pivot) * home;
        }
        var magazine = how.Feed.Kind == "magazine";
        if (magazine)
        {
            _pieces[how.Feed.Piece].Node.Visible = Gun.Seated;
            if (how.Round is { } round) _pieces[round].Node.Visible = Gun.Seated && Gun.Rounds > (Gun.Chambered ? 1 : 0);
        }
        // Loose rounds are drawn where they come to lie, but only the hand ever shows them.
        else _pieces[how.Feed.Piece].Node.Visible = false;
        _spare.Visible = Gun.Carrying || Gun.HasSpare;
        if (Gun.Entering is { } way) { var feed = ClassicGunHandling.Three(how.Feed.Way); _spare.GlobalTransform = Frame * new Transform3D(Basis.Identity, ClassicGunHandling.Three(how.Feed.Grab) + feed.Normalized() * way); }
        else if (Gun.Carrying && left is { } hand) _spare.GlobalTransform = SpareIn(hand);
        else _spare.GlobalTransform = BeltSpare;
        _wasCarrying = Gun.Carrying;
    }

    // The part to reach for glows, and says what to do with it.
    private void Point(Transform3D left, Basis body)
    {
        var how = Gun.How; var step = Gun.Step; Node3D? part = null; var at = Vector3.Zero;
        switch (step)
        {
            case ClassicGunStep.TakeSpare or ClassicGunStep.Insert: part = _spare; at = step == ClassicGunStep.Insert ? Frame * ClassicGunHandling.Three(how.Feed.Grab) : _belt; break;
            case ClassicGunStep.Eject: part = _pieces[how.Feed.Piece].Node; at = Frame * ClassicGunHandling.Three(how.Feed.Grab); break;
            case ClassicGunStep.Open or ClassicGunStep.Close or ClassicGunStep.Work or ClassicGunStep.LetGo: part = _pieces[how.Work!.Piece].Node; at = Frame * (ClassicGunHandling.Three(how.Work.Grab) + ClassicGunHandling.Three(how.Work.Way) * Gun.Open); break;
        }
        foreach (var mesh in _lit) if (IsInstanceValid(mesh)) mesh.MaterialOverlay = null;
        _lit = part is null || !Guide ? [] : [.. part.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Concat(part is MeshInstance3D own ? [own] : [])];
        Glow.Value.AlbedoColor = Glow.Value.AlbedoColor with { A = .22f + .16f * MathF.Sin((float)_pulse * 5) };
        foreach (var mesh in _lit) mesh.MaterialOverlay = Glow.Value;
        _words.Visible = Guide && step != ClassicGunStep.Ready; if (!_words.Visible) { _words.Text = ""; return; }
        _words.Text = Say(step, how); if (step == ClassicGunStep.NoAmmunition) at = Frame.Origin;
        // Beside the hands, never across the thing it talks about.
        _words.GlobalPosition = at + Vector3.Up * .13f - body.X * .1f;
    }

    internal static string Say(ClassicGunStep step, ClassicGunHandling how)
    {
        var thing = how.Feed.Piece switch { "cell" => "cell", "shell" => "shell", "rocket" => "rocket", "tank" => "tank", "drum" => "drum", "loader" => "loader", "box" => "belt box", _ => how.Feed.Kind == "rounds" ? "round" : "magazine" };
        var part = how.Work?.Name ?? how.Work?.Piece ?? "action";
        return step switch
        {
            ClassicGunStep.NoAmmunition => "No ammunition",
            ClassicGunStep.Eject => how.Feed.Pull ? $"Pull out the empty {thing}" : $"Press A to drop the empty {thing}",
            ClassicGunStep.TakeSpare => $"Take a {thing} from your belt",
            ClassicGunStep.Insert => $"Push the {thing} home",
            ClassicGunStep.Open => $"Press A to open the {part}",
            ClassicGunStep.Close => $"Close the {part}",
            ClassicGunStep.Work => how.Work!.Springs ? $"Pull the {part} back" : $"Work the {part}",
            ClassicGunStep.LetGo => how.Work!.Springs ? "Let go" : $"Push the {part} back",
            _ => "",
        };
    }

    private void Fall(Transform3D left)
    {
        // From the hand when it was let go there, otherwise out of the gun.
        var how = Gun.How; var hand = _wasCarrying; var dropped = Copy(Gun.HasSpare && hand); AddChild(dropped);
        dropped.GlobalTransform = hand ? _spare.GlobalTransform : Frame * new Transform3D(Basis.Identity, ClassicGunHandling.Three(how.Feed.Grab) + ClassicGunHandling.Three(how.Feed.Way) * .5f);
        _falling.Add((dropped, hand ? Vector3.Zero : Frame.Basis * ClassicGunHandling.Three(how.Feed.Way).Normalized() * .9f, 30));
        if (_falling.Count > 6) { _falling[0].Node.QueueFree(); _falling.RemoveAt(0); }
    }

    private void Drop(double seconds)
    {
        for (var index = _falling.Count - 1; index >= 0; index--)
        {
            var (node, speed, left) = _falling[index]; left -= seconds;
            if (left <= 0) { node.QueueFree(); _falling.RemoveAt(index); continue; }
            var floor = Floor?.Invoke(node.GlobalPosition) ?? node.GlobalPosition.Y - 1; var place = node.GlobalPosition + speed * (float)seconds;
            if (place.Y > floor + .02f) { speed += Vector3.Down * 9.81f * (float)seconds; node.GlobalPosition = place; node.RotateObjectLocal(Vector3.Forward, 2.4f * (float)seconds); }
            else { node.GlobalPosition = new(place.X, floor + .02f, place.Z); speed = Vector3.Zero; }
            _falling[index] = (node, speed, left);
        }
    }
}
