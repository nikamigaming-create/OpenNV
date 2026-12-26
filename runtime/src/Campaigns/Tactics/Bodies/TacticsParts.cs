using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>The parts of a model of ours that move or shine by themselves, by the names they have in its file.</summary>
internal static class TacticsParts
{
    private const string Idle = "idle", Open = "open", On = "on", Off = "off";

    /// <summary>Begins what the model does all the time, such as lightning that plays or a wheel that turns, and lights it or puts it out.</summary>
    internal static void Begin(Node3D model, bool isOff)
    {
        if (Named(model, On) is { } lit) lit.Visible = !isOff;
        if (Named(model, Off) is { } dark) dark.Visible = isOff;
        if (isOff || Player(model, Idle) is not { } player) return;
        player.GetAnimation(Idle).LoopMode = Animation.LoopModeEnum.Linear;
        player.Play(Idle);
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
