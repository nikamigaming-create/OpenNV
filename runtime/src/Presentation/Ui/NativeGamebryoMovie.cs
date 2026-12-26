using OpenNV.Runtime.SceneGraph;
using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeGamebryoMovie : CanvasLayer
{
    private readonly OwnedMovieDecoder _decoder = new();
    private readonly List<(Node Node, ProcessModeEnum Mode, bool Paused)> _audioOwners = [];
    private FalloutMovieCommand _command = null!;
    private Action<bool> _completed = null!;
    private string? _file;
    private TextureRect _picture = null!;
    private ImageTexture? _texture;
    private AudioStreamPlayer? _audio;
    private AudioStreamGeneratorPlayback? _playback;
    private OwnedMovieVideoFrame? _nextFrame;
    private float[]? _nextAudio;
    private long _startTimestamp;
    private long _lastFrame = -1;
    private long _queuedAudioFrames;
    private readonly CancellationTokenSource _audioStop = new();
    private Task? _audioPump;
    private bool? _disable3DBeforeMovie;
    private double _seconds;
    private bool _ready;
    private bool _started;
    private bool _finished;
    private readonly RuntimeMoviePause _worldPause = new();
    private bool _failed;
    internal string? Error { get; private set; }
    internal bool OwnsWorldPause => _worldPause.Active;
    internal bool RebaseLoadingPause(bool pausedAfterLoading) => _worldPause.RebaseLoadingPause(pausedAfterLoading);

    /// <param name="file">The film itself, for games that do not keep their films where the later ones do.</param>
    internal void Configure(FalloutMovieCommand command, Action<bool> completed, string? file = null)
    {
        _file = file;
        _command = command;
        _completed = completed;
        Name = "NativeMovie";
        Layer = 110;
        ProcessMode = ProcessModeEnum.Always;
    }

    /// <summary>
    /// Retail PlayBink resolves relative to Data/Video and reads loose
    /// files. It does not load Bink movies from BSA members.
    /// </summary>
    private static string InVideoFolder(string name)
    {
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned movie source is absent.");
        return source.TryResolve("video/" + name, null, out var path) && File.Exists(path) ? path : throw new FileNotFoundException($"Owned Bink movie is missing: video/{name}");
    }

    private string SourceName => _file is null ? "video/" + _command.FileName : _command.FileName;

    public override async void _Ready()
    {
        var background = new ColorRect { Color = Colors.Black, MouseFilter = Control.MouseFilterEnum.Stop };
        background.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(background);
        _picture = new TextureRect
        {
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = _command.Letterboxed ? TextureRect.StretchModeEnum.KeepAspectCentered : TextureRect.StretchModeEnum.Scale,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        _picture.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        background.AddChild(_picture);
        _worldPause.Acquire(GetTree().Paused);
        // Stereo projects the canvas on a 3D surface. Disabling that viewport
        // would also remove the movie from both eyes.
        if (!GetViewport().UseXR)
        {
            _disable3DBeforeMovie = GetViewport().Disable3D;
            GetViewport().Disable3D = true;
        }
        foreach (var node in GetTree().Root.FindChildren("*", "", true, false)
            .Where(node => node is AudioStreamPlayer or AudioStreamPlayer3D or AudioStreamPlayer2D))
        {
            _audioOwners.Add((node, node.ProcessMode, node.Get("stream_paused").AsBool()));
            var pause = node.IsInGroup(NativeSoundHush.Music) ? _command.PauseMusic : _command.MuteWorldAudio;
            if (pause)
                node.Set("stream_paused", true);
            else
                node.ProcessMode = ProcessModeEnum.Always;
        }
        GetTree().Paused = true;
        try
        {
            await _decoder.OpenAsync(_file ?? InVideoFolder(_command.FileName));
            if (_finished || !IsInsideTree())
                return;
            if (_decoder.Info.AudioChannels != 0)
            {
                _audio = new AudioStreamPlayer
                {
                    Name = "MovieSoundtrack",
                    ProcessMode = ProcessModeEnum.Always,
                    Stream = NativeHold.Keep(new AudioStreamGenerator
                    {
                        MixRateMode = AudioStreamGenerator.AudioStreamGeneratorMixRate.Custom,
                        MixRate = _decoder.Info.AudioRate,
                        BufferLength = 0.5f
                    }),
                };
                _audio.AddToGroup(NativeSoundHush.Music);
                AddChild(_audio);
            }
            _ready = true;
            SetMeta("opennv_movie_source", SourceName);
            SetMeta("opennv_movie_frame_count", _decoder.Info.FrameCount);
            SetMeta("opennv_movie_rate_numerator", _decoder.Info.RateNumerator);
            SetMeta("opennv_movie_rate_denominator", _decoder.Info.RateDenominator);
            SetMeta("opennv_movie_decoder", "ffmpeg-bink; retail decoded-byte correspondence unmeasured");
            GD.Print($"OPENNV_MOVIE_READY source={SourceName} frames={_decoder.Info.FrameCount} " +
                $"rate={_decoder.Info.RateNumerator}/{_decoder.Info.RateDenominator} interruptible={_command.Interruptible}");
        }
        catch (Exception error)
        {
            if (!_finished && IsInsideTree())
                Fail(error);
        }
    }

    public override void _Process(double delta)
    {
        _ = delta;
        if (!_ready || _finished || _failed)
            return;
        try { ProcessMovie(); }
        catch (Exception error) { Fail(error); }
    }

    private void ProcessMovie()
    {
        if (_decoder.Failure is { } error)
        {
            Fail(error);
            return;
        }
        _nextFrame ??= _decoder.Video.TryRead(out var nextFrame) ? nextFrame : null;
        if (!_started) _nextAudio ??= _decoder.Audio.TryRead(out var nextAudio) ? nextAudio : null;
        if (_audioPump?.IsFaulted == true) throw _audioPump.Exception!.GetBaseException();
        if (!_started)
        {
            if (_nextFrame is null || (_audio is not null && _nextAudio is null))
                return;
            _audio?.Play();
            _playback = _audio?.GetStreamPlayback() as AudioStreamGeneratorPlayback;
            if (_audio is not null && _playback is null)
                throw new InvalidOperationException("Movie audio playback could not start.");
            _startTimestamp = Stopwatch.GetTimestamp();
            _started = true;
            if (_playback is not null)
            {
                var first = _nextAudio!;
                _nextAudio = null;
                _audioPump = Task.Run(() => PumpAudio(first, _audioStop.Token));
            }
        }
        var clockSeconds = _audio is null
            ? Stopwatch.GetElapsedTime(_startTimestamp).TotalSeconds
            : Math.Max(0.0, _audio.GetPlaybackPosition() + AudioServer.GetTimeSinceLastMix() - AudioServer.GetOutputLatency());
        // AudioServer publishes mix positions in blocks; do not move the movie
        // backwards when a newly published block changes the interpolation.
        var seconds = _seconds = Math.Max(_seconds, clockSeconds);
        OwnedMovieVideoFrame? presented = null;
        while (_nextFrame is not null && _nextFrame.Index * _decoder.Info.FrameSeconds <= seconds)
        {
            presented = _nextFrame;
            _nextFrame = _decoder.Video.TryRead(out nextFrame) ? nextFrame : null;
        }
        // One texture upload per draw. Intermediate decoded frames retain their
        // source clock but need no redundant GPU uploads after a delayed draw.
        if (presented is not null)
        {
            using var frame = Image.CreateFromData(_decoder.Info.Width, _decoder.Info.Height, false, Image.Format.Rgba8, presented.Rgba);
            if (_texture is null)
            {
                _texture = ImageTexture.CreateFromImage(frame);
                _picture.Texture = _texture;
            }
            else
                _texture.Update(frame);
            _lastFrame = presented.Index;
        }
        SetMeta("opennv_movie_frame", _lastFrame);
        SetMeta("opennv_movie_seconds", seconds);
        SetMeta("opennv_movie_audio_underruns", _playback?.GetSkips() ?? 0);
        SetMeta("opennv_movie_audio_frames_queued", Interlocked.Read(ref _queuedAudioFrames));
        var soundtrackSeconds = _decoder.Info.AudioRate == 0 ? 0 : (double)Interlocked.Read(ref _queuedAudioFrames) / _decoder.Info.AudioRate;
        if (_decoder.DecodingComplete && (_audioPump is null || _audioPump.IsCompletedSuccessfully) &&
            _lastFrame == _decoder.Info.FrameCount - 1 && seconds >= Math.Max(_decoder.Info.DurationSeconds, soundtrackSeconds))
            Finish(interrupted: false);
    }

    private async Task PumpAudio(float[] first, CancellationToken cancellation)
    {
        var next = first;
        while (true)
        {
            cancellation.ThrowIfCancellationRequested();
            var count = next.Length / _decoder.Info.AudioChannels;
            var samples = new Vector2[count];
            for (var index = 0; index < count; index++)
            {
                var left = next[index * _decoder.Info.AudioChannels];
                samples[index] = new(left, _decoder.Info.AudioChannels == 1 ? left : next[index * 2 + 1]);
            }
            // The generator ring buffer has a single producer and is designed
            // for threaded feeding. No scene-tree API is used by this worker.
            while (!_playback!.CanPushBuffer(count)) await Task.Delay(2, cancellation).ConfigureAwait(false);
            if (!_playback.PushBuffer(samples)) throw new InvalidOperationException("Movie PCM buffer rejected available space.");
            Interlocked.Add(ref _queuedAudioFrames, count);
            if (!await _decoder.Audio.WaitToReadAsync(cancellation).ConfigureAwait(false)) return;
            if (!_decoder.Audio.TryRead(out next!)) throw new InvalidOperationException("Movie PCM queue lost its single reader.");
        }
    }

    private void StopAudioPump()
    {
        _audioStop.Cancel();
        try { _audioPump?.GetAwaiter().GetResult(); }
        catch (OperationCanceledException) { }
        catch (Exception error) { GD.PushError($"OPENNV_MOVIE_AUDIO_PUMP_FAILED {error.Message}"); }
        _audioPump = null;
    }

    public override void _Input(InputEvent inputEvent)
    {
        if (_finished || _failed || _decoder.Failure is not null || !_command.Interruptible ||
            inputEvent is not InputEventKey { Pressed: true, Echo: false } key ||
            (key.PhysicalKeycode != Key.Escape && key.Keycode != Key.Escape))
            return;
        GetViewport().SetInputAsHandled();
        Finish(interrupted: true);
    }

    private void Finish(bool interrupted)
    {
        if (_finished)
            return;
        _finished = true;
        StopAudioPump();
        _decoder.Dispose();
        _audio?.Stop();
        RestoreWorld();
        GD.Print($"OPENNV_MOVIE_COMPLETE source={_command.FileName} frame={_lastFrame} interrupted={interrupted}");
        QueueFree();
        _completed(interrupted);
    }

    private void Fail(Exception error)
    {
        if (_failed || _finished)
            return;
        _failed = true;
        Error = error.Message;
        StopAudioPump();
        _decoder.Dispose();
        _audio?.Stop();
        SetMeta("opennv_movie_error", error.Message);
        GD.PushError($"OPENNV_MOVIE_FAILED {error}");
        var label = new Label { Text = $"Unable to play {_command.FileName}: {error.Message}", AutowrapMode = TextServer.AutowrapMode.WordSmart };
        label.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(label);
    }

    private void RestoreWorld()
    {
        if (_worldPause.Release() is not { } pausedBefore)
            return;
        GetTree().Paused = pausedBefore;
        NativeSoundHush.End();
        if (_disable3DBeforeMovie is { } disabled) GetViewport().Disable3D = disabled;
        foreach (var owner in _audioOwners.Where(owner => IsInstanceValid(owner.Node)))
        {
            owner.Node.ProcessMode = owner.Mode;
            owner.Node.Set("stream_paused", owner.Paused);
        }
    }

    public override void _ExitTree()
    {
        _finished = true;
        StopAudioPump();
        _decoder.Dispose();
        RestoreWorld();
    }
}
