using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Presentation.Speech;

/// <summary>Optional synthesis. A trusted install profile is separate from game and plugin files.</summary>
internal sealed partial class RuntimeVoiceStudio : Node
{
    private const string NodeName = "LocalVoiceStudio";
    private VoiceStudioPipe? _pipe;
    private bool _announced;
    private const int SynthesisCeiling = 90;
    private int? _savedCeiling;
    private bool _ownsCeiling;

    // Rendering hundreds of redundant frames per second can starve the
    // local inference queue. Limit only uncapped or faster desktop sessions
    // while generating, never takeover of XR frame pacing or a user change.
    private void Pace(bool generating)
    {
        bool desktop = !GetViewport().UseXR && !(XRServer.PrimaryInterface?.IsInitialized() ?? false) &&
            DisplayServer.GetName() != "headless";
        if (generating && desktop)
        {
            if (_savedCeiling is not null) return;
            var original = Engine.MaxFps;
            _savedCeiling = original;
            _ownsCeiling = original == 0 || original > SynthesisCeiling;
            if (_ownsCeiling) Engine.MaxFps = SynthesisCeiling;
        }
        else if (_savedCeiling is { } restore)
        {
            if (_ownsCeiling && Engine.MaxFps == SynthesisCeiling) Engine.MaxFps = restore;
            _ownsCeiling = false;
            _savedCeiling = null;
        }
    }
    internal bool ReadyForLines => _pipe?.Ready == true;
    internal int Pending => _pipe?.Pending ?? 0;
    internal string? Failure => _pipe?.Failure;

    internal static RuntimeVoiceStudio? Start(Node session)
    {
        try
        {
            var studio = System.Environment.GetEnvironmentVariable("OPENNV_VOICE_STUDIO");
            if (studio == "off") return null;
            VoiceStudioPipe.Profile? profile = null;
            if (!string.IsNullOrWhiteSpace(studio))
            {
                var cast = System.Environment.GetEnvironmentVariable("OPENNV_VOICE_CAST") ??
                    Path.GetFullPath(ProjectSettings.GlobalizePath("res://../art/voices"));
                profile = new(studio, cast);
            }
            else if (!OS.HasFeature("editor"))
            {
                var file = Path.Combine(Path.GetDirectoryName(OS.GetExecutablePath())!, "voice-studio.json");
                if (File.Exists(file))
                    profile = JsonSerializer.Deserialize<VoiceStudioPipe.Profile>(File.ReadAllText(file)) ??
                        throw new InvalidDataException("Voice profile is empty.");
            }
            if (profile is null) return null;
            var node = new RuntimeVoiceStudio { Name = NodeName, ProcessMode = ProcessModeEnum.Always };
            session.AddChild(node);
            node._pipe = new(profile);
            node.Pace(true);
            GD.Print("OPENNV_STUDIO warming=local originalRecordings=preferred renderCache=none");
            return node;
        }
        catch (Exception e) when (e is IOException or InvalidDataException or InvalidOperationException or
            UnauthorizedAccessException or ArgumentException or JsonException or System.ComponentModel.Win32Exception)
        {
            GD.PushWarning($"OPENNV_STUDIO unavailable={e.GetType().Name} recordedPlayback=independent");
            return null;
        }
    }

    internal static RuntimeVoiceStudio? Find(Node owner)
    {
        for (Node? ancestor = owner; ancestor is not null; ancestor = ancestor.GetParent())
            if (ancestor.GetNodeOrNull<RuntimeVoiceStudio>(NodeName) is { } studio) return studio;
        return null;
    }

    internal SpatialSpeech? Speak(Node owner, VoiceCasting voice, string text, Func<Vector3?> anchor, float decibels = 0)
    {
        if (_pipe is null || _pipe.Failure is not null || string.IsNullOrWhiteSpace(text)) return null;
        try
        {
            var output = SpatialSpeech.Synthesize(owner, voice, text, anchor, decibels, _pipe);
            Pace(true);
            return output;
        }
        catch (Exception e) when (e is InvalidOperationException or InvalidDataException)
        {
            GD.PushWarning($"OPENNV_STUDIO rejected={e.Message}");
            return null;
        }
    }

    public override void _Process(double delta)
    {
        Pace(_pipe is { Failure: null } && (!ReadyForLines || Pending > 0));
        if (_pipe?.Failure is { } reason)
        {
            GD.PushWarning($"OPENNV_STUDIO unavailable={reason} recordedPlayback=independent");
            SetProcess(false);
        }
        else if (!_announced && ReadyForLines)
        {
            _announced = true;
            GD.Print("OPENNV_STUDIO ready=true rate=48000 transport=memory");
        }
    }

    public override void _ExitTree()
    {
        Pace(false);
        _pipe?.Dispose();
        _pipe = null;
    }
}
