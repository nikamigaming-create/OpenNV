using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Lets the interface be heard.</summary>
internal sealed partial class TacticsClicks(TacticsContent content) : Node
{
    private readonly AudioStreamPlayer _player = new();

    public override void _Ready() => AddChild(_player);

    /// <param name="button">The kind of button, by the name its sound has.</param>
    internal void Click(string button) => Play("Butn_" + button);

    internal void Play(string sound)
    {
        if (content.Sounds.For(sound, "") is not [var file, ..]) return;
        _player.Stream = NativeHold.Keep(AudioStreamWav.LoadFromBuffer(content.Install.Read(file)));
        _player.Play();
    }
}
