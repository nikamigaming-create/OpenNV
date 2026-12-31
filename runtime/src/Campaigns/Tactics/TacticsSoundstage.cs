using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Lets a mission be heard: shots, blows, doors, cries and voices, each from its own place.</summary>
internal sealed partial class TacticsSoundstage(TacticsSetup setup, TacticsPeople people) : Node3D
{
    private const float HeardFrom = 60, AtFullStrength = 8;

    private readonly RandomNumberGenerator _chance = new();
    private readonly AudioStreamPlayer _voice = new();
    private readonly TacticsSpeechClock _clock = new();
    private readonly HashSet<string> _missing = new(StringComparer.OrdinalIgnoreCase);
    private double _latency;

    public override void _Ready() => AddChild(_voice);

    public override void _ExitTree() => Hush();

    internal void Hear(TacticsHappening happening, TacticsPlay play)
    {
        switch (happening)
        {
            case TacticsAttacked attack:
                if (TacticsReaction.Attack(attack, play, setup.Content) is { } voice) Cry(voice);
                else Sound(attack.Weapon.Sound, attack.Mode.Movement, PlaceOf(play, attack.Attacker));
                break;
            case TacticsReloaded reloaded: SoundOfWeapon(play, reloaded.Soldier, "Reload"); break;
            case TacticsRefused { Why: TacticsRefusal.NoAmmunition } refused: SoundOfWeapon(play, refused.Soldier, "OutOfAmmo"); break;
            case TacticsGateMoved moved when play.Gate(moved.Gate) is { } gate: Sound(gate.Sound, moved.Open ? "Open" : "Close", gate.Box.From.Metres()); break;
            case TacticsSounded sounded: _ = Start(sounded.File, play.Tagged(sounded.AtTag).FirstOrDefault()?.Spot.Metres()); break;
            case TacticsSpoke spoke: Say(spoke.Text, spoke.Soldier); break;
        }
        if (TacticsReaction.From(happening, play, setup.Content) is { } reaction) Cry(reaction);
    }

    private static Vector3 PlaceOf(TacticsPlay play, int soldier) => play.Soldier(soldier)!.Spot.Metres() + Vector3.Up;

    private void SoundOfWeapon(TacticsPlay play, int soldier, string happening) => Sound(play.Soldier(soldier)!.Weapon?.Kind.Weapon?.Sound ?? "", happening, PlaceOf(play, soldier));

    private void Cry(TacticsReaction reaction)
    {
        var soldier = reaction.Speaker;
        if (reaction.Cry.Files is { Count: > 0 } sounds)
        {
            _ = Start(sounds[_chance.RandiRange(0, sounds.Count - 1)], soldier.Spot.Metres() + Vector3.Up);
            return;
        }
        var reason = $"race={soldier.Sheet.Race} sprite={soldier.Sheet.Sprite} group={reaction.Cry.Group ?? "unknown"} event={reaction.How}";
        if (_missing.Add(reason)) GD.PushWarning($"OPENNV_TACTICS_NO_REACTION {reason}");
    }

    private void Sound(string maker, string happening, Vector3 place)
    {
        if (maker.Length == 0 || setup.Content.Sounds.For(maker, happening) is not { Count: > 0 } sounds) return;
        _ = Start(sounds[_chance.RandiRange(0, sounds.Count - 1)], place);
    }

    /// <summary>Says a line of the mission, if anybody recorded it. One voice at a time.</summary>
    internal void Say(string key, int? speaker = null)
    {
        Hush();
        if (setup.VoiceOf(key) is { } file) _ = Speak(file, speaker);
    }

    internal void Hush()
    {
        _clock.Hush();
        if (IsInstanceValid(_voice)) _voice.Stop();
    }

    internal void Advance()
    {
        if (_clock.Speaker is not { } slot) return;
        if (!_voice.Playing || people.Speaker(slot) is null)
        {
            Hush();
            return;
        }
        _clock.Advance(_voice.GetPlaybackPosition(), AudioServer.GetTimeSinceLastMix(), _latency);
    }

    private async Task Speak(string file, int? speaker)
    {
        var number = _clock.Version;
        if (await Load(file) is not { } stream || !IsInstanceValid(this) || !IsInsideTree() || number != _clock.Version) return;
        if (speaker is { } slot && people.Speaker(slot) is { } body && body.SpeaksWith != "nothing")
        {
            var speech = body.SpeaksWith is "face" or "jaw" ? Analyse(stream, file) : null;
            _latency = AudioServer.GetOutputLatency();
            _clock.Begin(number, slot, stream.GetLength(), speech, (seconds, length, mouth) =>
            {
                if (!IsInstanceValid(body.Node)) return;
                body.Say(seconds, length);
                body.Shape(mouth);
            });
        }
        _voice.Stream = stream;
        _voice.Play();
    }

    private static SpeechEnvelope? Analyse(AudioStream stream, string file)
    {
        try
        {
            var pcm = new NativeOwnedPcmData(stream);
            return TacticsSpeechClock.Analyse(pcm.Rate, pcm.Channels, pcm.Samples);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            GD.PushWarning($"OPENNV_TACTICS_SPEECH {file}: {error.Message}");
            return null;
        }
    }

    private async Task Start(string file, Vector3? place)
    {
        if (await Load(file) is not { } stream || !IsInstanceValid(this) || !IsInsideTree()) return;
        Node player = place is { } spot
            ? new AudioStreamPlayer3D { Stream = stream, Position = spot, MaxDistance = HeardFrom, UnitSize = AtFullStrength, Autoplay = true }
            : new AudioStreamPlayer { Stream = stream, Autoplay = true };
        player.Connect("finished", Callable.From(player.QueueFree));
        AddChild(player);
    }

    /// <summary>Reads a sound without letting the picture wait for it.</summary>
    private async Task<AudioStream?> Load(string file)
    {
        try
        {
            var bytes = await Task.Run(() => setup.Content.Install.Read(file));
            return NativeHold.Keep<AudioStream>(file.EndsWith(".mp3", StringComparison.OrdinalIgnoreCase) ? AudioStreamMP3.LoadFromBuffer(bytes) : AudioStreamWav.LoadFromBuffer(bytes));
        }
        catch (FileNotFoundException error)
        {
            GD.PushWarning($"OPENNV_TACTICS_SOUND {error.Message}");
            return null;
        }
    }
}
