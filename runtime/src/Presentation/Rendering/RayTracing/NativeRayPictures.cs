using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// The pictures that rays leave their answers in. Two eyes have theirs side by side in one picture: the engine lets surfaces share plain
/// pictures only. They are made and freed on the render thread.
/// </summary>
internal sealed class NativeRayPictures
{
    /// <summary>How large the seen picture is, for how many eyes, and how many of its dots share one answer.</summary>
    internal readonly record struct Shape(Vector2I Size, int Eyes, int Share, int LampShare);

    private readonly RenderingDevice _device;

    internal NativeRayPictures(RenderingDevice device, Shape of)
    {
        (_device, Of) = (device, of);
        (Raw, Seen, Lamps) = (Make(of.Share), Make(of.Share), Make(of.LampShare));
    }

    internal Shape Of { get; }
    /// <summary>What was found of the sun and the sky before neighbours are put together, and after.</summary>
    internal Rid Raw { get; }
    internal Rid Seen { get; }
    internal Rid Lamps { get; }

    internal static Vector2I Answers(Vector2I size, int share) => new((size.X + share - 1) / share, (size.Y + share - 1) / share);

    internal void Free()
    {
        foreach (var picture in new[] { Raw, Seen, Lamps }) _device.FreeRid(picture);
    }

    private Rid Make(int share)
    {
        var answers = Answers(Of.Size, share);
        using var format = new RDTextureFormat
        {
            Format = RenderingDevice.DataFormat.R16G16B16A16Sfloat,
            Width = (uint)(answers.X * Of.Eyes),
            Height = (uint)answers.Y,
            UsageBits = RenderingDevice.TextureUsageBits.SamplingBit | RenderingDevice.TextureUsageBits.StorageBit
        };
        using var view = new RDTextureView();
        return _device.TextureCreate(format, view, NativeHold.Keep(new Godot.Collections.Array<byte[]>()));
    }
}
