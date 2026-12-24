namespace OpenNV.Runtime.Content;

internal sealed partial class FalloutScriptSounds
{
    /// <summary>Whether a sound that a script started can still be heard, or is about to be.</summary>
    internal bool IsPlaying(FalloutFormKey sound) => _voices.Values.Any(voice => voice.Request.Source.FormKey == sound);
}
