using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Drive owned walk samples from the 3D gait, independently of camera visibility.</summary>
internal sealed class ClassicWalkSounds
{
    private readonly RuntimeLiveContentSource _source;
    private readonly FalloutNifTextKeyTimeline _contacts;
    private readonly ClassicSoundSettings _mix;
    private readonly double _duration;
    private readonly Node _owner;
    private readonly Dictionary<(string Surface, string Foot), string[]> _paths = [];
    private readonly Dictionary<string, AudioStreamPlayer> _players = [];
    private double? _last;

    internal ClassicWalkSounds(Node owner, RuntimeLiveContentSource source, RuntimeNativeNifAnimation motion,
        ClassicSoundSettings mix)
    {
        _owner = owner;
        _source = source;
        _mix = mix;
        var sequence = motion.Sequence;
        _duration = (double)sequence.StopTime - sequence.StartTime;
        // The same normalized FRM phase drives the render pose, so the
        // timeline consumes this rescaled clock at frequency one.
        _contacts = new(motion.TextKeys, sequence.StartTime, sequence.StopTime, sequence.CycleType, 1);
    }

    internal int Played { get; private set; }
    internal void Tick(double? phase, string surface)
    {
        if (!phase.HasValue || !_mix.Enabled || _mix.Master == 0 || _mix.Effects == 0)
        {
            _last = null;
            return;
        }
        var now = phase.Value * _duration;
        var before = _last is { } start && start <= now ? start : 0;
        var initial = !_last.HasValue;
        _last = now;
        foreach (var cue in _contacts.Crossed(before, now, initial))
            foreach (var text in cue.Text.Split('\n', StringSplitOptions.TrimEntries))
            {
                if (text.Equals("Enum: Left", StringComparison.OrdinalIgnoreCase)) Play(surface, "left", cue.Cycle);
                if (text.Equals("Enum: Right", StringComparison.OrdinalIgnoreCase)) Play(surface, "right", cue.Cycle);
            }
    }

    private void Play(string surface, string foot, long cycle)
    {
        if (!_paths.TryGetValue((surface, foot), out var paths))
        {
            var directory = $"sound/fx/fst/{surface}/walk/{foot}";
            paths = _source.ResourcePathsUnder(directory).Where(path => path.EndsWith(".wav", StringComparison.OrdinalIgnoreCase)).ToArray();
            if (paths.Length == 0) throw new FileNotFoundException($"No owned foot contact variants in {directory}.");
            _paths.Add((surface, foot), paths);
        }
        var path = paths[(int)((cycle + Played / 2) % paths.Length)];
        if (!_players.TryGetValue(path, out var output))
        {
            if (!_source.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException(path);
            NativeOwnedMediaFormat.ValidateWav(bytes);
            using var options = new Godot.Collections.Dictionary();
            var wave = AudioStreamWav.LoadFromBuffer(bytes, options) ?? throw new InvalidDataException($"Cannot decode {identity}.");
            output = new AudioStreamPlayer { Stream = NativeHold.Keep(wave), VolumeDb = _mix.Decibels, MaxPolyphony = 2 };
            output.SetMeta("opennv_owned_media_source", identity);
            _owner.AddChild(output);
            _players.Add(path, output);
        }
        output.Play();
        Played++;
    }
}
