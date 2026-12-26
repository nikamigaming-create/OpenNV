using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Where the player is, as far as the ear is concerned.</summary>
internal readonly record struct ClassicWhereabouts(string Map, bool OnTheRoad, bool Driving);

/// <summary>
/// Plays the music of the place the player is in, over and over, and lets its noises be heard now and then. Going somewhere with
/// other music lets the old piece fade away before the new one begins.
/// </summary>
internal sealed partial class ClassicSurroundings : Node
{
    private const float Silence = -80, SecondsToFade = 2;
    // From memory of the original: a noise every fifteen to twenty seconds.
    private const double LeastPause = 15, MostPause = 20;

    private readonly short[] _bar = new short[4410];
    private ClassicMapCatalog _catalog = null!;
    private Func<ClassicWhereabouts?> _where = null!;
    private Func<ClassicScriptSounds?> _noises = null!;
    private ClassicAcmDecoder? _piece;
    private ClassicFilmSound? _player;
    private byte[]? _packed;
    private string? _playing;
    private float _loudness, _level;
    private double _untilNoise = MostPause;
    private bool _barWaits;

    internal void Configure(ClassicMapCatalog catalog, Func<ClassicWhereabouts?> where, Func<ClassicScriptSounds?> noises) =>
        (_catalog, _where, _noises) = (catalog, where, noises);

    public override void _Process(double delta)
    {
        var place = _where();
        var sounds = place is { } here ? _catalog.Sounds(here.Map) : ClassicMapSounds.Silence;
        var wanted = place is { OnTheRoad: true, Driving: var driving } ? _catalog.RoadMusic(driving) : sounds.Music;
        if (string.Equals(wanted, _playing, StringComparison.OrdinalIgnoreCase)) _level = 1;
        else if ((_level -= (float)delta / SecondsToFade) <= 0 || _player is null) Begin(wanted);
        if (_player is not null)
        {
            _player.Loudness = _loudness + Mathf.LinearToDb(Math.Max(_level, .0001f));
            PlayOn();
        }
        if ((_untilNoise -= delta) > 0) return;
        _untilNoise = LeastPause + Random.Shared.NextDouble() * (MostPause - LeastPause);
        if (sounds.Pick(Random.Shared.Next) is { } noise && _noises() is { } effects) effects.Commit(effects.Prepare([noise]));
    }

    private void Begin(string? song)
    {
        _player?.QueueFree();
        (_player, _piece, _playing, _level, _barWaits) = (null, null, song, 1, false);
        _packed = song is null ? null : _catalog.Song(song);
        GD.Print($"OPENNV_CLASSIC_MUSIC song={song ?? "none"} shipped={_packed is not null}");
        if (_packed is null || _catalog.MusicSettings is not { Enabled: true } mix) return;
        _loudness = Math.Max(Silence, mix.Decibels);
        _piece = new(_packed);
        AddChild(_player = ClassicFilmSound.Create(new(_piece.Header.Channels, _piece.Header.SampleRate), _loudness));
        _player.Start();
    }

    private void PlayOn()
    {
        while (true)
        {
            if (!_barWaits)
            {
                var read = _piece!.Read(_bar);
                if (read == 0) _piece = new(_packed!);
                _bar.AsSpan(read).Clear();
                _barWaits = read > 0;
            }
            if (!_barWaits || !_player!.TryPlay(_bar)) return;
            _barWaits = false;
        }
    }
}
