namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>The light a mission has everywhere, before any lamp: what fills the shade, and what the sun or moon adds from one side.</summary>
internal sealed record TacticsDaylight(TacticsShine Shade, TacticsShine Sun, float AcrossX, float Down, float AcrossZ)
{
    internal static TacticsDaylight Read(TacticsReader reader) =>
        new(TacticsShine.Read(reader), TacticsShine.Read(reader), reader.Float(), reader.Float(), reader.Float());
}

/// <summary>A colour of light. One is as bright as a picture was painted.</summary>
internal readonly record struct TacticsShine(float Red, float Green, float Blue)
{
    internal static TacticsShine Read(TacticsReader reader) => new(reader.Float(), reader.Float(), reader.Float());
}
