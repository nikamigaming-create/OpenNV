using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Lets a mission be heard: shots, blows, doors, cries and voices, each from its own place.</summary>
internal sealed partial class TacticsSoundstage(TacticsSetup setup) : Node3D
{
    private const float HeardFrom = 60, AtFullStrength = 8;

    private readonly RandomNumberGenerator _chance = new();
    private readonly AudioStreamPlayer _voice = new();
    // A voice that was still being read when another one began is not said any more.
    private int _voices;

    public override void _Ready() => AddChild(_voice);

    internal void Hear(TacticsHappening happening, TacticsPlay play)
    {
        switch (happening)
        {
            case TacticsAttacked attack:
                Sound(attack.Weapon.Sound, attack.Mode.Movement, PlaceOf(play, attack.Attacker));
                if (attack.Harm > 0) Cry(play.Soldier(attack.Target)!, "hit");
                break;
            case TacticsDied died: Cry(play.Soldier(died.Soldier)!, "death"); break;
            case TacticsReloaded reloaded: SoundOfWeapon(play, reloaded.Soldier, "Reload"); break;
            case TacticsRefused { Why: TacticsRefusal.NoAmmunition } refused: SoundOfWeapon(play, refused.Soldier, "OutOfAmmo"); break;
            case TacticsGateMoved moved when play.Gate(moved.Gate) is { } gate: Sound(gate.Sound, moved.Open ? "Open" : "Close", gate.Box.From.Metres()); break;
            case TacticsSounded sounded: _ = Start(sounded.File, play.Tagged(sounded.AtTag).FirstOrDefault()?.Spot.Metres()); break;
            case TacticsSpoke spoke: Say(spoke.Text); break;
        }
    }

    private static Vector3 PlaceOf(TacticsPlay play, int soldier) => play.Soldier(soldier)!.Spot.Metres() + Vector3.Up;

    private void SoundOfWeapon(TacticsPlay play, int soldier, string happening) => Sound(play.Soldier(soldier)!.Weapon?.Kind.Weapon?.Sound ?? "", happening, PlaceOf(play, soldier));

    /// <summary>Animals and robots cry like the sprite they were painted as, and people with one of the many voices of people.</summary>
    private void Cry(TacticsSoldier soldier, string how)
    {
        var body = Path.GetFileNameWithoutExtension(soldier.Sheet.Sprite);
        var human = soldier.Sheet.Female ? $"normalf{1 + soldier.Slot % 4}" : $"normalm{2 + soldier.Slot % 7}";
        // The names of the sounds end where their numbers begin, so the number of a voice is a part of its name.
        Sound(setup.Content.Sounds.For(body, how).Count > 0 ? body : human, how, soldier.Spot.Metres() + Vector3.Up);
    }

    private void Sound(string maker, string happening, Vector3 place)
    {
        if (maker.Length == 0 || setup.Content.Sounds.For(maker, happening) is not { Count: > 0 } sounds) return;
        _ = Start(sounds[_chance.RandiRange(0, sounds.Count - 1)], place);
    }

    /// <summary>Says a line of the mission, if anybody recorded it. One voice at a time.</summary>
    internal void Say(string key)
    {
        Hush();
        if (setup.VoiceOf(key) is { } file) _ = Speak(file);
    }

    internal void Hush()
    {
        _voices++;
        _voice.Stop();
    }

    private async Task Speak(string file)
    {
        var number = _voices;
        if (await Load(file) is not { } stream || !IsInstanceValid(this) || number != _voices) return;
        _voice.Stream = stream;
        _voice.Play();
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
