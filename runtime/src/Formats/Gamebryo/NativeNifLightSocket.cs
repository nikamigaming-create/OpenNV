using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

// A managed point on a LIGH model is the attachment of the placed emitter.
// Its controller owns the sampled colour even before placement or on restore.
internal sealed partial class NativeNifLightSocket : Node3D
{
    private Color _diffuse;
    private Action<Color>? _publish;
    internal bool HasChannel { get; set; }
    internal void Sample(Color value)
    {
        if (!float.IsFinite(value.R) || !float.IsFinite(value.G) || !float.IsFinite(value.B))
            throw new InvalidDataException("Managed point-light colour is not finite.");
        _diffuse = value;
        _publish?.Invoke(value);
    }

    internal void Bind(Action<Color> publish)
    {
        if (!HasChannel || _publish is not null)
            throw new InvalidOperationException("Managed point light needs one attached emitter and a bound channel.");
        _publish = publish;
        publish(_diffuse);
    }
}
