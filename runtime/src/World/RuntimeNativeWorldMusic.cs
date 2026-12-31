using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World;

/// <summary>What the music has to go by.</summary>
internal sealed record RuntimeNativeMusicPlace(FalloutCellDefinition Cell, float X, float Y, float Z, float Hour, bool Fighting, bool Hunted, bool Dead,
    bool Elsewhere, IReadOnlyList<FalloutRegionAudio> Regions, IReadOnlyList<FalloutMusicMarker> Markers);

/// <summary>The music of the world: of a place and how near its middle one is, of a fight, of a death, and now and then of the open country.</summary>
internal sealed partial class RuntimeNativeWorldMusic(FalloutPluginStack records, RuntimeLiveContentSource content,
    Func<RuntimeNativeMusicPlace?> place, Func<FalloutFormKey, uint?> standing) : Node
{
    private const double LookSeconds = .25, PlainFadeSeconds = 2, FightFadeSeconds = .5, FightEndSeconds = 3, LayerFadeSeconds = 3;
    private const float SilentDb = -60;

    private sealed record Wish(string Of, IReadOnlyList<string> Pieces, float GainDb, double FadeSeconds, double LeastSeconds = 0, bool Together = false, bool Once = false);
    private sealed class Voice
    {
        internal required AudioStreamPlayer Player;
        internal required Wish Wish;
        internal required string Piece;
        internal float Level;
        internal double Fade;
        internal bool Wanted = true;
    }

    private readonly Random _random = new();
    private readonly List<Voice> _voices = [];
    private readonly Dictionary<FalloutFormKey, FalloutMediaSet?> _sets = [];
    private readonly Dictionary<FalloutFormKey, FalloutMediaLocation?> _locations = [];
    private readonly Dictionary<FalloutFormKey, FalloutFormKey> _chosen = [];
    private readonly Dictionary<FalloutFormKey, (IReadOnlyList<string> Files, float GainDb)> _pieces = [];
    private readonly HashSet<string> _refused = new(StringComparer.Ordinal);
    private Voice? _now;
    private Task<AudioStream>? _reading;
    private (Wish Wish, string Piece, double From)? _next;
    private FalloutMediaSet? _fight;
    private string? _silent;
    private double _look, _played, _sinceFight = double.PositiveInfinity, _untilStinger = double.NaN;
    private float? _volume;

    /// <summary>What plays at the moment, for tools.</summary>
    internal string State => $"now={_now?.Wish.Of ?? "nothing"} piece={_now?.Piece} level={_now?.Level:0.00} voices={_voices.Count} stinger={(double.IsNaN(_untilStinger) ? "-" : $"{_untilStinger:0}s")} refused={_refused.Count}";

    public override void _Ready() => ProcessMode = ProcessModeEnum.Always;

    public override void _Process(double delta)
    {
        Fade(delta);
        _played += delta;
        try
        {
            if (_reading is { IsCompleted: true } read)
            {
                _reading = null;
                var (wish, piece, from) = _next!.Value;
                _next = null;
                if (read.IsFaulted)
                {
                    Refuse(read.Exception!.InnerException!.Message);
                    _silent = wish.Of;
                }
                else Begin(wish, piece, from, read.Result);
            }
            if ((_look -= delta) > 0) return;
            _look = LookSeconds;
            if (place() is not { } here) return;
            _sinceFight = here.Fighting ? 0 : _sinceFight + LookSeconds;
            var wished = Wanted(here);
            Follow(wished);
            Stinger(here, wished);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException or InvalidOperationException)
        {
            Refuse(error.Message);
        }
    }

    private Wish? Wanted(RuntimeNativeMusicPlace here)
    {
        if (here.Elsewhere) return null;
        if (here.Dead) return FalloutWorldMusic.DeathOf(records) is { } death ? Plain(death, "death", .2) is { } last ? last with { Once = true } : null : null;
        var near = here.Markers.Select(marker => (marker, share: marker.Share(here.X, here.Y, here.Z))).Where(row => row.share <= 1).OrderBy(row => row.share).Select(row => ((FalloutMusicMarker, float)?)row).FirstOrDefault();
        var location = near is { } found ? Location(found.Item1.Location) : null;
        var set = location is null ? null : Choose(location.Form, location.For(location.Faction is { } faction ? standing(faction) : null));
        if (_sinceFight <= (_fight?.Times[2] is { } calm and > 0 ? calm : FightEndSeconds))
        {
            if (set is { Kind: FalloutMediaSetKind.Dungeon } dungeon && dungeon.Files[0] is { } loud) return new($"{dungeon.Form}/fight", [loud], dungeon.GainsDb[0], FightFadeSeconds);
            if (here.Fighting && _fight is null)
            {
                var sets = location is { Battle.Count: > 0 } ? location.Battle : here.Regions.FirstOrDefault(region => region.Battle.Count != 0)?.Battle ?? [];
                if (sets.Count != 0) _fight = Set(sets[_random.Next(sets.Count)]);
            }
            if (_fight?.Files[0] is { } loop) return new($"{_fight.Form}/fight", [loop], _fight.GainsDb[0], FightFadeSeconds);
            if (FalloutWorldMusic.BattleOf(records) is { } usual && Plain(usual, "fight", FightFadeSeconds) is { } plain) return plain;
        }
        else _fight = null;
        if (location is not null)
        {
            // A place without music of its own is one where it falls silent.
            if (set is null) return null;
            if (set.Kind == FalloutMediaSetKind.Dungeon)
            {
                var part = here.Hunted && set.Files[2] is not null ? 2 : 1;
                return set.Files[part] is { } file ? new($"{set.Form}/{part}", [file], set.GainsDb[part], Math.Max(.1, set.Times[2] > 0 ? set.Times[2] : LayerFadeSeconds), set.Times[0], Together: true) : null;
            }
            var layer = set.Layer(location.Day(here.Hour), near!.Value.Item2, near.Value.Item1.SecondLayer, near.Value.Item1.ThirdLayer);
            return set.Files[layer] is { } piece ? new($"{set.Form}/{layer}", [piece], set.GainsDb[layer], LayerFadeSeconds, set.Times[0], Together: true) : null;
        }
        return FalloutWorldMusic.Of(records, here.Cell) is { } music ? Plain(music, "place", PlainFadeSeconds) : null;
    }

    private Wish? Plain(FalloutFormKey music, string why, double fade)
    {
        if (!_pieces.TryGetValue(music, out var kind)) _pieces.Add(music, kind = FalloutWorldMusic.Pieces(records, music, content.ResourcePathsUnder));
        return kind.Files.Count == 0 ? null : new($"{music}/{why}", kind.Files, kind.GainDb, fade);
    }

    private FalloutMediaSet? Choose(FalloutFormKey location, IReadOnlyList<FalloutFormKey> sets)
    {
        if (sets.Count == 0) return null;
        // A place keeps the music it was entered with; with another standing it changes.
        if (!_chosen.TryGetValue(location, out var form) || !sets.Contains(form)) _chosen[location] = form = sets[_random.Next(sets.Count)];
        return Set(form);
    }

    private FalloutMediaSet? Set(FalloutFormKey form) => Read(_sets, form, FalloutMediaSet.Read);
    private FalloutMediaLocation? Location(FalloutFormKey form) => Read(_locations, form, FalloutMediaLocation.Read);

    private T? Read<T>(Dictionary<FalloutFormKey, T?> known, FalloutFormKey form, Func<FalloutPluginRecord, T> read) where T : class
    {
        if (known.TryGetValue(form, out var result)) return result;
        try { result = read(records.GetEffective(form)); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            Refuse($"{form}: {error.Message}");
        }
        known.Add(form, result);
        return result;
    }

    private void Follow(Wish? wished)
    {
        if (_reading is not null) return;
        if (wished?.Of != _silent) _silent = null;
        if (wished is null)
        {
            if (_now is not null)
            {
                _now.Wanted = false;
                _now = null;
            }
            return;
        }
        var same = _now?.Wish.Of == wished.Of;
        if (same && _now!.Player.Playing || _silent == wished.Of) return;
        if (same && wished.Once) return;
        if (!same && _now is not null && _played < _now.Wish.LeastSeconds && wished.Together) return;
        var others = wished.Pieces.Where(piece => piece != _now?.Piece).ToArray();
        var next = wished.Pieces.Count == 1 || others.Length == 0 ? wished.Pieces[0] : others[_random.Next(others.Length)];
        // The layers of a place are one piece played softer or louder: the next one takes over where the last one was.
        var from = !same && wished.Together && _now is { } last && last.Wish.Together && last.Player.Playing ? last.Player.GetPlaybackPosition() : 0;
        _next = (wished, next, from);
        _reading = Task.Run(() => NativeOwnedMediaLoader.LoadAudio(next));
    }

    private void Begin(Wish wish, string piece, double from, AudioStream stream)
    {
        var alone = wish.Pieces.Count == 1 && !wish.Once;
        if (stream is AudioStreamMP3 mp3) mp3.Loop = alone; else if (stream is AudioStreamOggVorbis ogg) ogg.Loop = alone;
        var again = _now?.Wish.Of == wish.Of;
        if (_now is not null)
        {
            _now.Wanted = false;
            _now.Fade = Math.Min(_now.Fade, wish.FadeSeconds);
        }
        var player = new AudioStreamPlayer { Name = "WorldMusic", Stream = stream, VolumeDb = SilentDb };
        player.AddToGroup(NativeSoundHush.Music);
        AddChild(player);
        player.Play(from < stream.GetLength() ? (float)from : 0);
        _voices.Add(_now = new() { Player = player, Wish = wish, Piece = piece, Fade = again ? .1 : wish.FadeSeconds });
        _played = 0;
        GD.Print($"OPENNV_WORLD_MUSIC of={wish.Of} piece={piece} from={from:0.0} seconds={stream.GetLength():0}");
    }

    // Out in the open, where no place's music reaches, New Vegas has a few bars every few minutes.
    private void Stinger(RuntimeNativeMusicPlace here, Wish? wished)
    {
        if (wished is not null || here.Elsewhere || here.Dead || here.Regions.Select(region => region.Incidental).FirstOrDefault(form => form is not null) is not { } form || Set(form) is not { } set)
        {
            _untilStinger = double.NaN;
            return;
        }
        var day = here.Hour is >= 6 and < 18;
        double least = set.Times[day ? 0 : 1] * 60, most = set.Times[day ? 2 : 3] * 60;
        if (most < least) most = least;
        if (double.IsNaN(_untilStinger))
        {
            _untilStinger = least + _random.NextDouble() * (most - least);
            return;
        }
        if ((_untilStinger -= LookSeconds) > 0 || _reading is not null) return;
        _untilStinger = double.NaN;
        if ((day ? set.First : set.Last) is not { } sound || FalloutSoundRecordReader.Read(records, sound) is not { } source) return;
        var pieces = FalloutAnimationSound.Variants(source, source.HasExactFile ? [] : content.ResourcePathsUnder(source.LogicalPath));
        if (pieces.Count == 0) return;
        var player = new AudioStreamPlayer { Name = "WorldStinger", Stream = NativeOwnedMediaLoader.LoadAudio(pieces[_random.Next(pieces.Count)]), VolumeDb = Volume() - source.StaticAttenuationDb };
        player.Finished += player.QueueFree;
        player.AddToGroup(NativeSoundHush.Music);
        AddChild(player);
        player.Play();
        GD.Print($"OPENNV_WORLD_MUSIC_STINGER set={set.Form} sound={source.EditorId}");
    }

    private float Volume()
    {
        if (_volume is { } known) return known;
        try
        {
            _volume = Mathf.LinearToDb(Math.Clamp((float)FalloutInstallationSettings.Read(content).NumericIni.Read("fDefaultMusicVolume:Audio"), .01f, 1));
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            Refuse(error.Message);
            _volume = Mathf.LinearToDb(.5f);
        }
        return _volume.Value;
    }

    private void Fade(double delta)
    {
        for (var index = _voices.Count - 1; index >= 0; index--)
        {
            var voice = _voices[index];
            voice.Level = (float)Math.Clamp(voice.Level + (voice.Wanted ? delta : -delta) / Math.Max(.05, voice.Fade), 0, 1);
            voice.Player.VolumeDb = voice.Level <= 0 ? SilentDb : MathF.Max(SilentDb, voice.Wish.GainDb + Volume() + Mathf.LinearToDb(voice.Level));
            if (voice.Wanted || voice.Level > 0) continue;
            voice.Player.QueueFree();
            _voices.RemoveAt(index);
        }
    }

    private void Refuse(string message)
    {
        if (_refused.Add(message)) GD.PushWarning($"OPENNV_WORLD_MUSIC_DIVERGENCE {message}");
    }
}
