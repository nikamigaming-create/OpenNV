using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The last moments in a place: the car pulls away with the player in it, or the player walks on, and the view closes.</summary>
internal sealed partial class ClassicDeparture : Node
{
    private const float Turning = .55f;
    private Node3D[] _moving = [];
    private Vector3[] _starts = [];
    private Transform3D[] _placed = [];
    private Vector3 _pivot, _heading;
    private float _turn, _reach, _span, _gone;
    private Action<float, Vector3, Vector3> _follow = null!;
    private Action _left = null!;
    private ColorRect _shade = null!;
    private bool _over;

    /// <summary><c>follow</c> gets how far along it is, where the traveller is and which way they face.</summary>
    internal void Configure(Node3D[] moving, Vector3 pivot, Vector3 heading, float turn, float reach, float span, Action<float, Vector3, Vector3> follow, Action left)
    {
        Name = "ClassicDeparture";
        ProcessMode = ProcessModeEnum.Always;
        (_moving, _pivot, _heading, _turn, _reach, _span, _follow, _left) = (moving, pivot, heading.Normalized(), turn, reach, span, follow, left);
        _placed = [.. moving.Select(node => node.Transform)];
        var layer = new CanvasLayer { Layer = 9 };
        AddChild(layer);
        _shade = new ColorRect { Color = Colors.Transparent, MouseFilter = Control.MouseFilterEnum.Ignore };
        layer.AddChild(_shade);
        _shade.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
    }

    public override void _Process(double delta)
    {
        if (_over)
        {
            // The dark lifts from whatever comes next.
            _shade.Color = _shade.Color with { A = _shade.Color.A - (float)delta / .4f };
            if (_shade.Color.A <= 0) QueueFree();
            return;
        }
        _gone += (float)delta;
        var share = Math.Clamp(_gone / _span, 0, 1);
        // Gathers speed, and turns in within the first half.
        var far = _reach * share * share * (1.6f - .6f * share);
        var turned = _turn * Mathf.SmoothStep(0, Turning, share);
        var course = _heading.Rotated(Vector3.Up, turned * .5f);
        var facing = _heading.Rotated(Vector3.Up, turned);
        var place = _pivot + course * far;
        for (var index = 0; index < _moving.Length; index++)
            if (IsInstanceValid(_moving[index]))
                _moving[index].Transform = new Transform3D(new Basis(Vector3.Up, turned), place) * new Transform3D(Basis.Identity, -_pivot) * _placed[index];
        _follow(share, place, facing);
        _shade.Color = new(0, 0, 0, Mathf.SmoothStep(.68f, 1, share));
        if (share >= 1) Finish();
    }

    public override void _Input(InputEvent input)
    {
        if (_over || _gone < .4f || input is not (InputEventKey { Pressed: true, Echo: false } or InputEventMouseButton { Pressed: true })) return;
        GetViewport().SetInputAsHandled();
        Finish();
    }

    private void Finish()
    {
        if (_over) return;
        _over = true;
        _shade.Color = Colors.Black;
        // Should leaving fail, everything stands where it was.
        for (var index = 0; index < _moving.Length; index++) if (IsInstanceValid(_moving[index])) _moving[index].Transform = _placed[index];
        _left();
    }

    /// <summary>The gentlest turn that leaves the longest clear way ahead.</summary>
    internal static (float Turn, float Reach) Way(ClassicPlayerSession player, Vector3 from, Vector3 heading, float most)
    {
        float Clear(float turn)
        {
            var course = heading.Normalized().Rotated(Vector3.Up, turn);
            var clear = 0f;
            for (var far = 4f; far <= most; far += .5f)
            {
                var tile = Fo1HexMath.NearestTile(from + course * far);
                if (tile < 0 || !player.Walkable.Contains(tile)) break;
                clear = far;
            }
            return clear;
        }
        return new[] { 0f, .25f, -.25f, .5f, -.5f, .8f, -.8f, 1.1f, -1.1f }.Select(turn => (Turn: turn, Reach: Clear(turn * .5f)))
            .MaxBy(row => row.Reach - Math.Abs(row.Turn) * 3) is { Reach: > 5 } way ? way : (0, 7);
    }
}
