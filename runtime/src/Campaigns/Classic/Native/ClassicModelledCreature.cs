using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Creatures that neither later game has. Their bodies, bones and motions are our own; their size, colour and place come from
/// the original picture, and the original's clock says how far along a motion is.
/// </summary>
internal sealed partial class ClassicCreatureBody
{
    private Node3D? _own;
    private AnimationPlayer? _player;
    private string _clip = "idle";
    private bool _armed;

    internal void ConfigureOwn(ClassicCreatureBinding binding, Node3D model, Fallout1NativeMapObject placed, Fallout1NativeFrmFrame frame,
        (ImageTexture Texture, Fallout1NativeFrmFrame Frame) reference, ClassicBlockoutPolicy policy)
    {
        _own = model;
        AddChild(model);
        _binding = binding;
        _player = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault()
            ?? throw new InvalidDataException("A creature of our own has no motions: " + binding.Model);
        _player.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
        if (binding.Speech is { } speech) _face = new(model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().Single(), Vector3.Back, speech, axis => axis, model);
        _restState = (int)((placed.Fid >> 16) & 0xff);
        _armed = ((placed.Fid >> 12) & 0xf) != 0 && _player.HasAnimation("armed");
        Seek("idle", 0);
        var least = new Vector2(1e9f, 1e9f);
        var most = -least;
        float low = 1e9f, high = -1e9f, left = 1e9f, right = -1e9f;
        var side = Basis.LookingAt(-new Vector3(.8660254f, 0, .5f), Vector3.Up);
        foreach (var mesh in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
                foreach (var point in mesh.Mesh.SurfaceGetArrays(surface)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                {
                    var turned = side * point;
                    var seen = new Vector2(ClassicSceneryPlacement.ScreenX.Dot(turned), ClassicSceneryPlacement.ScreenY(policy.PixelsPerMeter).Dot(turned));
                    least = least.Min(seen);
                    most = most.Max(seen);
                    low = Math.Min(low, point.Y);
                    high = Math.Max(high, point.Y);
                    left = Math.Min(left, point.X);
                    right = Math.Max(right, point.X);
                }
        var picture = ClassicDrawnProps.Unshadowed(reference.Texture, reference.Frame);
        var wide = reference.Frame.Width;
        var shown = Enumerable.Range(0, picture.Length).Where(index => picture[index]).ToArray();
        if (shown.Length == 0) throw new InvalidDataException("Creature has no source picture.");
        var outline = most - least;
        var tall = (shown[^1] / wide - shown[0] / wide + 1) / outline.Y;
        var broad = (shown.Max(index => index % wide) - shown.Min(index => index % wide) + 1) / outline.X;
        _size = binding.Scale > 0 ? binding.Scale : MathF.Sqrt(tall * broad) * 1.08f;
        PresentationHeight = (high - low) * _size;
        _foot = -low * _size;
        _girth = (right - left) * _size * .42f;
        ClassicDonorPresentation.BindEnvironment(model, new Vector3(.22f, .23f, .20f));
        _idle = _restState == 0;
        var neighbor = ClassicHexGrid.Neighbor(placed.Tile, placed.Rotation);
        Face(neighbor < 0 ? Vector3.Forward : Fo1HexMath.Center(neighbor) - Fo1HexMath.Center(placed.Tile));
        // No two of them move in step.
        _idleClock = placed.Serial * .37 % 5;
        PublishOwn(null, _restState >= 48 ? 1 : 0);
        SetMeta("owned_model", binding.Model);
        SetMeta("source_serial", placed.Serial);
        SetMeta("source_tile", placed.Tile);
        SetMeta("source_rotation", placed.Rotation);
        SetMeta("source_fid", placed.Fid.ToString("x8"));
        SetMeta("source_script", placed.ScriptId.ToString("x8"));
        SetMeta("source_art", binding.ArtBase);
        SetMeta("source_animation", _restState);
        SetMeta("presentation", "authored-skinned-creature");
    }

    private double _idleClock;
    private void Seek(string clip, double share)
    {
        if (!_player!.HasAnimation(clip)) clip = "idle";
        if (_clip != clip || _player.CurrentAnimation != clip)
        {
            _player.Play(clip);
            _clip = clip;
        }
        _face?.Restore();
        _player.Seek(Math.Clamp(share, 0, 1) * _player.GetAnimation(clip).Length, true);
        _face?.Apply();
        SetMeta("owned_animation", clip);
        SetMeta("owned_animation_seconds", share);
    }

    private void PassIdle(double delta)
    {
        var clip = _armed ? "armed" : "idle";
        var length = _player!.GetAnimation(clip).Length;
        _idleClock += delta;
        Seek(clip, _idleClock % length / length);
    }

    /// <summary>The motion of our own models for one of the original's animation numbers. Nothing is standing about.</summary>
    internal static string? OwnClip(int animation) => animation switch
    {
        1 or 19 => "walk",
        13 or 14 or 15 => "hit",
        (>= 16 and <= 18) or (>= 41 and <= 47) => "attack",
        >= 20 and <= 37 => "death",
        _ => null,
    };

    private void PublishOwn(int? action, double phase)
    {
        var state = action ?? _restState;
        var kind = state is >= 48 and < 64 ? state - 28 : state;
        var clip = OwnClip(kind) ?? (_armed ? "armed" : "idle");
        if (clip is "idle" or "armed")
        {
            PassIdle(IsInsideTree() ? GetProcessDeltaTime() : 0);
            return;
        }
        if (clip == "death") phase = state >= 48 ? 1 : kind is 36 or 37 ? 1 - phase : phase;
        Seek(clip, phase);
    }
}
