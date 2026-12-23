using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Lets only the lamps next to the eye throw shadows. Each one that does draws its room six times over.</summary>
internal static class ClassicLampShadows
{
    private const string Lamps = "classic_shadow_lamps";
    private const int Most = 3;
    private const float Reach = 15;
    private static ulong _looked;

    internal static void Join(OmniLight3D lamp) { lamp.AddToGroup(Lamps); lamp.ShadowEnabled = false; }

    internal static void Near(Node anyone)
    {
        var frame = Engine.GetProcessFrames(); if (frame - _looked < 10 && frame >= _looked) return; _looked = frame;
        if (anyone.GetViewport()?.GetCamera3D() is not { } camera) return; var eye = camera.GlobalPosition;
        var lamps = anyone.GetTree().GetNodesInGroup(Lamps).OfType<OmniLight3D>().Select(lamp => (Lamp: lamp, Far: lamp.IsVisibleInTree() && lamp.LightEnergy > .01f ? lamp.GlobalPosition.DistanceTo(eye) : float.PositiveInfinity)).ToArray();
        // One that already throws its shadow keeps it until another is clearly nearer.
        var chosen = lamps.Where(row => row.Far < Reach + (row.Lamp.ShadowEnabled ? 2 : 0)).OrderBy(row => row.Far - (row.Lamp.ShadowEnabled ? 1.5f : 0)).Take(Most).Select(row => row.Lamp).ToHashSet();
        foreach (var (lamp, _) in lamps) if (lamp.ShadowEnabled != chosen.Contains(lamp)) lamp.ShadowEnabled = !lamp.ShadowEnabled;
    }
}
