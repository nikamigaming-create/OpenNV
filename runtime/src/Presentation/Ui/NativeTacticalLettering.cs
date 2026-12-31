using Godot;
using System.Runtime.CompilerServices;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

// Optional cross-campaign typography only. Without a classic install the
// currently selected campaign's own bitmap font supplies every readout.
internal sealed class NativeTacticalLettering
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, NativeTacticalLettering> Cache = new();
    internal static NativeTacticalLettering For(RuntimeLiveContentSource source) => Cache.GetValue(source, s => new(s));
    internal ClassicOwnedFont? Font { get; }
    internal Texture2D? Numbers { get; }
    internal Texture2D? Light { get; }
    internal ClassicSwitchSounds? Switches { get; }
    internal Texture2D? Dialogue { get; }

    private NativeTacticalLettering(RuntimeLiveContentSource source)
    {
        bool second = source.Game == RuntimeLiveContentSource.FalloutNewVegasGame;
        var root = OS.GetEnvironment(second ? "OPENNV_FO2_ROOT" : "OPENNV_FO1_ROOT");
        if (string.IsNullOrWhiteSpace(root))
        {
            if (Directory.GetParent(source.ContentRoot)?.Parent is not { } library) return;
            root = Path.Combine(library.FullName, second ? "Fallout 2" : "Fallout");
            if (!File.Exists(Path.Combine(root, "master.dat"))) return;
        }
        try
        {
            using IFalloutClassicOwnedSource data = second
                ? Fo2NativeOwnedSource.LoadInstall(root) : Fallout1OwnedContentSource.LoadInstall(root);
            var art = new ClassicArtCache(name => data.Read(name, out _));
            var font = new ClassicOwnedFont(art.Read("font1.aaf"), art.Read("color.pal"), 32767);
            var wheels = art.Frame("art/intrface/numbers.frm").Texture;
            var panel = art.Frame("art/intrface/di_talk.frm").Texture;
            if (panel.GetWidth() != 640 || panel.GetHeight() != 190 || wheels.GetWidth() < 90 || wheels.GetHeight() < 17)
                throw new InvalidDataException("Unrecognized classic dial or dialogue sheet.");
            Light = art.Frame("art/intrface/hlgrn.frm").Texture;
            Font = font;
            Numbers = wheels;
            Dialogue = panel;
            Switches = new(art);
            GD.Print($"OPENNV_TACTICAL_TYPE campaign={(second ? 2 : 1)} source=owned");
        }
        catch (Exception error) when (error is InvalidDataException or IOException or UnauthorizedAccessException or NotSupportedException)
        {
            GD.PushWarning($"OPENNV_TACTICAL_TYPE_UNAVAILABLE {error.Message}");
        }
    }
}
