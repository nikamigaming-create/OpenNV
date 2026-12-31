using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World;

/// <summary>What there is to hear at a spot by itself.</summary>
internal sealed record RuntimeNativeHearing(FalloutCellDefinition Cell, IReadOnlyList<FalloutFormKey> Regions, FalloutFormKey? Room,
    FalloutClimateLighting Climate, uint Weather, float Hour);

/// <summary>The sound of the country and of rooms: what always hums, and what is heard now and then around the listener.</summary>
internal sealed partial class RuntimeNativeWorldSounds(FalloutPluginStack records, RuntimeLiveContentSource content, float unitsToMetres,
    Func<RuntimeNativeHearing?> hearing) : Node
{
    // How often a stretch of country has something to say, and how many of its voices may sound together, is not written anywhere: these are ours.
    private const double LookSeconds = .5, TurnSeconds = 1;
    private const int MostVoices = 6;
    private const float SilentDb = -60, ShareOfReach = .5f;

    private sealed class Voice
    {
        internal required Node Player;
        internal required FalloutSoundRecord Source;
        internal float GainDb;
        internal float Level;
        internal bool Wanted = true;
    }

    private readonly FalloutSoundRandomState _random = new((ulong)Time.GetTicksUsec() | 1);
    private readonly Dictionary<FalloutFormKey, Voice> _hums = [];
    private readonly List<Voice> _passing = [];
    private readonly Dictionary<FalloutFormKey, FalloutRegionAudio> _regions = [];
    private readonly Dictionary<FalloutFormKey, FalloutAcousticSpace> _rooms = [];
    private readonly Dictionary<FalloutFormKey, FalloutSoundRecord> _sounds = [];
    private readonly HashSet<string> _refused = new(StringComparer.Ordinal);
    private double _look, _turn;
    private int _heard;

    /// <summary>What is heard at the moment, for tools.</summary>
    internal string State => $"hums={string.Join(',', _hums.Values.Select(voice => $"{voice.Source.EditorId}@{voice.Level:0.00}"))} passing={string.Join(',', _passing.Select(voice => voice.Source.EditorId))} heard={_heard} refused={_refused.Count}";

    internal FalloutRegionAudio Region(FalloutFormKey key)
    {
        if (!_regions.TryGetValue(key, out var region)) _regions.Add(key, region = FalloutRegionAudio.Read(records.GetEffective(key)));
        return region;
    }

    private FalloutAcousticSpace Room(FalloutFormKey form)
    {
        if (!_rooms.TryGetValue(form, out var room)) _rooms.Add(form, room = FalloutAcousticSpace.Read(records.GetEffective(form)));
        return room;
    }

    /// <summary>What is heard of the country one stands in and of the region a room, or in New Vegas a stretch of open land, takes its sounds from.</summary>
    internal IReadOnlyList<FalloutRegionAudio> Regions(IReadOnlyList<FalloutFormKey> country, FalloutFormKey? room) =>
        FalloutRegionAudio.Heard((room is { } form && Room(form).Region is { } lent ? country.Prepend(lent).Distinct() : country).Select(Region));

    public override void _Process(double delta)
    {
        Fade(delta);
        if ((_look -= delta) > 0) return;
        _look = LookSeconds;
        _turn += LookSeconds;
        try
        {
            if (hearing() is not { } here)
            {
                foreach (var voice in _hums.Values) voice.Wanted = false;
                return;
            }
            var room = here.Room is { } form ? Room(form) : null;
            var regions = Regions(here.Regions, here.Room);
            var listed = regions.SelectMany(region => region.Sounds).Where(sound => (sound.Weather & here.Weather) != 0 && sound.ChancePercent > 0)
                .DistinctBy(sound => sound.Sound).Select(sound => (sound, source: Sound(sound.Sound))).Where(row => row.source is not null && FalloutAcousticSpace.AtThisHour(row.source, here.Hour)).ToArray();
            var hums = listed.Where(row => row.source!.IsLooping).Select(row => row.source!).ToList();
            if (room?.Loop(here.Climate, here.Hour) is { } tone && Sound(tone) is { } always) hums.Add(always);
            foreach (var (key, voice) in _hums) voice.Wanted = hums.Any(source => source.FormKey == key);
            foreach (var source in hums) if (!_hums.ContainsKey(source.FormKey) && Start(source, looping: true) is { } voice) _hums.Add(source.FormKey, voice);
            if (_turn < TurnSeconds) return;
            _turn = 0;
            var passing = listed.Where(row => !row.source!.IsLooping && _passing.All(voice => voice.Source.FormKey != row.source.FormKey)).ToArray();
            if (passing.Length == 0 || _passing.Count >= MostVoices) return;
            // One of them has its turn, and its chance decides.
            var (turn, chosen) = passing[_random.NextBounded((uint)passing.Length)];
            if (_random.NextUnitFloat() * 100 < turn.ChancePercent && Start(chosen!, looping: false) is { } once)
            {
                _passing.Add(once);
                _heard++;
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            Refuse(error.Message);
        }
    }

    private FalloutSoundRecord? Sound(FalloutFormKey key)
    {
        if (_sounds.TryGetValue(key, out var source)) return source;
        try { source = FalloutSoundRecordReader.Read(records, key); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            Refuse($"{key}: {error.Message}");
        }
        _sounds.Add(key, source!);
        return source;
    }

    private Voice? Start(FalloutSoundRecord source, bool looping)
    {
        try
        {
            var selected = FalloutAnimationSound.Select(source with { RandomChancePercent = looping ? (byte)0 : source.RandomChancePercent },
                FalloutAnimationSound.Variants(source, source.HasExactFile ? [] : content.ResourcePathsUnder(source.LogicalPath)), _random, looping,
                AudioServer.GetSpeakerMode() == AudioServer.SpeakerMode.ModeStereo, looping);
            if (selected.Path is null) return null;
            var stream = NativeOwnedMediaLoader.LoadAudio(selected.Path);
            if (looping) stream = Endless(stream, source);
            var flat = looping || source.IsTwoDimensional;
            Node player = flat ? new AudioStreamPlayer { Stream = stream, PitchScale = selected.PitchScale, VolumeDb = looping ? SilentDb : selected.GainDb }
                : new AudioStreamPlayer3D
                {
                    Stream = stream,
                    PitchScale = selected.PitchScale,
                    AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.Disabled,
                    AreaMask = 0,
                    MaxDistance = source.MaximumDistanceGameUnits * unitsToMetres,
                    TopLevel = true
                };
            player.Name = "Heard_" + source.EditorId;
            AddChild(player);
            var voice = new Voice { Player = player, Source = source, GainDb = selected.GainDb, Level = looping ? 0 : 1 };
            if (player is AudioStreamPlayer3D spatial)
            {
                Scatter(spatial, source);
                Place(voice, spatial);
                spatial.Play();
            }
            else ((AudioStreamPlayer)player).Play();
            return voice;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            Refuse($"{source.EditorId}: {error.Message}");
            _sounds[source.FormKey] = null!;
            return null;
        }
    }

    private static AudioStream Endless(AudioStream stream, FalloutSoundRecord source)
    {
        switch (stream)
        {
            case AudioStreamWav: return NativeOwnedSoundPlayback.CreateLoopStream(stream, FalloutSoundLoop.Read(source));
            case AudioStreamMP3 mp3:
                mp3.Loop = true;
                break;
            case AudioStreamOggVorbis ogg:
                ogg.Loop = true;
                break;
        }
        return stream;
    }

    // Somewhere around the listener, near enough to be heard.
    private void Scatter(AudioStreamPlayer3D player, FalloutSoundRecord source)
    {
        float near = source.MinimumDistanceGameUnits * unitsToMetres, far = MathF.Max(near + 1, source.MaximumDistanceGameUnits * unitsToMetres * ShareOfReach);
        var turn = _random.NextUnitFloat() * MathF.Tau;
        var away = Mathf.Lerp(near, far, _random.NextUnitFloat());
        player.GlobalPosition = (Ear() ?? Vector3.Zero) + new Vector3(MathF.Cos(turn) * away, 1 + _random.NextUnitFloat() * 2, MathF.Sin(turn) * away);
    }

    private Vector3? Ear() => ((Node3D?)GetViewport().GetAudioListener3D() ?? GetViewport().GetCamera3D())?.GlobalPosition;

    private void Place(Voice voice, AudioStreamPlayer3D player) => player.VolumeDb = Ear() is { } ear
        ? voice.GainDb + voice.Source.AttenuationDbAtDistanceGameUnits(player.GlobalPosition.DistanceTo(ear) / unitsToMetres) : SilentDb;

    private double FadeSeconds(string name, double missing)
    {
        try { return Math.Max(.01, FalloutInstallationSettings.Read(content).NumericIni.Read(name)); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            Refuse($"{name}: {error.Message}");
            return missing;
        }
    }

    private double _in, _out;
    private void Fade(double delta)
    {
        if (_in == 0)
        {
            _in = FadeSeconds("fRegionLoopFadeInTime:Audio", 5);
            _out = FadeSeconds("fRegionLoopFadeOutTime:Audio", 5);
        }
        foreach (var (key, voice) in _hums)
        {
            var level = (float)Math.Clamp(voice.Level + (voice.Wanted ? delta / _in : -delta / _out), 0, 1);
            if (level != voice.Level)
            {
                voice.Level = level;
                ((AudioStreamPlayer)voice.Player).VolumeDb = level <= 0 ? SilentDb : MathF.Max(SilentDb, voice.GainDb + Mathf.LinearToDb(level));
            }
            if (level > 0 || voice.Wanted) continue;
            voice.Player.QueueFree();
            _hums.Remove(key);
        }
        for (var index = _passing.Count - 1; index >= 0; index--)
        {
            var voice = _passing[index];
            if (voice.Player is AudioStreamPlayer3D spatial ? spatial.Playing || spatial.StreamPaused : ((AudioStreamPlayer)voice.Player) is { } flat && (flat.Playing || flat.StreamPaused))
            {
                if (voice.Player is AudioStreamPlayer3D moving) Place(voice, moving);
                continue;
            }
            voice.Player.QueueFree();
            _passing.RemoveAt(index);
        }
    }

    private void Refuse(string message)
    {
        if (_refused.Add(message)) GD.PushWarning($"OPENNV_WORLD_SOUND_DIVERGENCE {message}");
    }
}
