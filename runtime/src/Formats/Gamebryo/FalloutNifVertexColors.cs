namespace OpenNV.Runtime.Formats.Gamebryo;

// Vertex-colour availability is derived when geometry is bound to a shader.
// The serialized property flag alone is not the rendered property state.
internal readonly record struct FalloutNifVertexColorState(uint SourceFlags2, uint EffectiveFlags2)
{
    private const uint VertexColors = 1U << 5;
    internal bool Enabled => (EffectiveFlags2 & VertexColors) != 0;

    internal static FalloutNifVertexColorState Resolve(uint sourceFlags2, int vertices, int colors)
    {
        if (vertices < 0 || colors < 0 || colors != 0 && colors != vertices)
            throw new InvalidDataException("NIF vertex colours must be absent or cover every vertex.");
        return new(sourceFlags2, colors == 0 ? sourceFlags2 & ~VertexColors : sourceFlags2 | VertexColors);
    }

    internal static FalloutNifColor Project(FalloutNifColor source, bool usesAlpha)
    {
        // Some shipped files (the Primm highway sign is one) hold bytes in this place that are no numbers. They stay as they are in the
        // decoded file; to the eye such a corner is simply unpainted.
        static float Paint(float value) => float.IsFinite(value) ? value : 1;
        return new(Paint(source.R), Paint(source.G), Paint(source.B), usesAlpha ? Paint(source.A) : 1);
    }
}
