using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal enum ClassicPortraitStyle { Sculpt, Skin, Original, FaceGen }

/// <summary>Presentation only. No character identity, input, time or quest state lives in this preference.</summary>
internal static class ClassicPortraitPreference
{
    private const string File = "user://classic-portraits.cfg";
    private static ClassicPortraitStyle? _saved;

    internal static ClassicPortraitStyle Read()
    {
        if (_saved is { } style) return style;
        using var file = new ConfigFile();
        var result = file.Load(File);
        if (result == Error.FileNotFound) return ClassicPortraitStyle.Sculpt;
        if (result != Error.Ok || !Enum.TryParse<ClassicPortraitStyle>(
            file.GetValue("conversation", "head", "").AsString(), out var selected) || !Enum.IsDefined(selected))
            throw new InvalidDataException("Unknown conversation view preference.");
        _saved = selected;
        return selected;
    }

    internal static void Remember(ClassicPortraitStyle style)
    {
        using var file = new ConfigFile();
        file.SetValue("conversation", "head", style.ToString());
        if (file.Save(File) != Error.Ok) GD.PushWarning("Could not save the portrait setting.");
        _saved = style;
    }
}
