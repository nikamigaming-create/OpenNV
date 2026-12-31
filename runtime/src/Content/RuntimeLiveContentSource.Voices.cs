namespace OpenNV.Runtime.Content;

internal sealed partial class RuntimeLiveContentSource
{
    private FalloutDialogueVoiceIndex? _voices;
    /// <summary>Every recorded line there is, for everybody who speaks.</summary>
    internal FalloutDialogueVoiceIndex Voices => _voices ??= new(ResourcePathsUnder("sound/voice"));
}
