namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Words somebody says, and the recording of them if there is one.</summary>
internal sealed record ClassicMessageLine(string Text, string? VoiceCue)
{
    /// <summary>Words joined from several recorded lines are heard as those recordings, one after the other.</summary>
    internal string[] LaterCues { get; init; } = [];
}
