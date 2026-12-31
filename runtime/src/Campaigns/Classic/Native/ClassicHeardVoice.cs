using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicHeardVoice
{
    /// <summary>What a mouth does by the loudness of a voice alone.</summary>
    internal static ClassicMouth Mouth(this SpeechShape voice) =>
        new() { Open = .45f * voice.Open, Round = .36f * voice.Round, Smile = .27f * voice.Wide, Lip = .48f * voice.Friction };
}
