using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Content;

/// <summary>Takes every sound but music slowly down to nothing, as before a film. The film gives them back.</summary>
internal sealed partial class NativeSoundHush : Node
{
    /// <summary>The group of whatever plays music or belongs to a film.</summary>
    internal const string Music = "opennv_music";
    private const string Effects = "Effects";
    private const float SilentDb = -80;
    private static NativeSoundHush? _now;
    private float _seconds, _elapsed;

    internal static void Begin(Node owner, float seconds)
    {
        if (!float.IsFinite(seconds) || seconds < 0) throw new InvalidDataException("Sounds cannot fade for less than no time.");
        End();
        owner.AddChild(_now = new() { Name = "SoundHush", _seconds = seconds });
    }

    internal static void End()
    {
        if (_now is { } hush && IsInstanceValid(hush)) hush.Free();
        _now = null;
    }

    public override void _EnterTree()
    {
        if (AudioServer.GetBusIndex(Effects) < 0)
        {
            AudioServer.AddBus();
            AudioServer.SetBusName(AudioServer.BusCount - 1, Effects);
        }
        foreach (var node in GetTree().Root.FindChildren("*", "", true, false)) Take(node);
        SceneTreeWatch.Observe(GetTree());
        SceneTreeWatch.Entered += Take;
    }

    public override void _ExitTree()
    {
        SceneTreeWatch.Entered -= Take;
        Loudness(0);
    }

    public override void _Process(double delta)
    {
        _elapsed += (float)delta;
        Loudness(_elapsed >= _seconds ? SilentDb : Mathf.LinearToDb(1 - _elapsed / _seconds));
        if (_elapsed >= _seconds) SetProcess(false);
    }

    private static void Take(Node node)
    {
        if (node.IsInGroup(Music)) return;
        if (node is AudioStreamPlayer flat) flat.Bus = Effects;
        else if (node is AudioStreamPlayer3D placed) placed.Bus = Effects;
    }

    private static void Loudness(float decibels) => AudioServer.SetBusVolumeDb(AudioServer.GetBusIndex(Effects), decibels);
}
