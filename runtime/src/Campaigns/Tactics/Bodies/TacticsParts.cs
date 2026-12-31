using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>The parts of a model of ours that move or shine by themselves, by the names they have in its file.</summary>
internal static class TacticsParts
{
    private const string Idle = "idle", Open = "open", On = "on", Off = "off";

    /// <summary>Begins what the model does all the time, such as lightning that plays or a wheel that turns, and lights it or puts it out.</summary>
    internal static Motion? Begin(Node3D model, TacticsSprite sprite, int sequence, bool bySequence)
    {
        var isOff = sprite.Sequences[sequence].Name.Equals("off", StringComparison.OrdinalIgnoreCase);
        if (Named(model, On) is { } lit) lit.Visible = !isOff;
        if (Named(model, Off) is { } dark) dark.Visible = isOff;
        if (isOff) return null;
        if (bySequence)
        {
            var clock = TacticsFixtureClock.Bind(sprite, sequence, name => Player(model, name) is not null)
                ?? throw new InvalidDataException($"{model.Name} cannot play {sprite.Sequences[sequence].Name}.");
            var track = Player(model, clock.Clip)!;
            var length = track.GetAnimation(clock.Clip).Length;
            if (length <= 0) throw new InvalidDataException($"{model.Name} has an empty {clock.Clip}.");
            track.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
            track.Play(clock.Clip);
            return new(track, clock, length);
        }
        if (Player(model, Idle) is not { } player) return null;
        player.GetAnimation(Idle).LoopMode = Animation.LoopModeEnum.Linear;
        player.Play(Idle);
        return null;
    }

    internal sealed class Motion(AnimationPlayer player, TacticsFixtureClock clock, double length)
    {
        private double _last = -1;
        internal bool Pose(double seconds)
        {
            if (!GodotObject.IsInstanceValid(player)) return false;
            var at = clock.Share(seconds) * length;
            if (at != _last && player.IsInsideTree())
            {
                player.Seek(at, update: true);
                _last = at;
            }
            return true;
        }
    }

    /// <summary>What opens the model, if it opens by parts of its own. It stands shut in the first moment and open in the last.</summary>
    internal static AnimationPlayer? Opening(Node3D model) => Player(model, Open);

    /// <summary>Brings a model that opens by parts of its own to its first moment or its last at once.</summary>
    internal static void Set(AnimationPlayer opening, bool isOpen)
    {
        opening.Play(Open);
        opening.Seek(isOpen ? opening.GetAnimation(Open).Length : 0, update: true);
        opening.Pause();
    }

    /// <summary>Opens or shuts it from wherever it is now.</summary>
    internal static void Move(AnimationPlayer opening, bool isOpen)
    {
        if (isOpen) opening.Play(Open);
        else opening.PlayBackwards(Open);
    }

    private static Node3D? Named(Node3D model, string name) => model.FindChild(name, true, false) as Node3D;

    private static AnimationPlayer? Player(Node3D model, string clip) =>
        model.FindChildren("*", nameof(AnimationPlayer), true, false).OfType<AnimationPlayer>().FirstOrDefault(player => player.HasAnimation(clip));
}
