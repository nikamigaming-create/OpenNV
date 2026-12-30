using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Uploads exactly the authored levels, without filling or discarding a partial mip pyramid.</summary>
internal sealed partial class NativePartialMipTexture : Texture2Drd
{
    private RenderingDevice? _device;
    private Rid _ownedImage;
    private Rid _alphaImage;
    internal long UploadSize { get; private set; }

    private static byte[]? AlphaPlanes(byte[] source, FalloutDdsMipChain chain)
    {
        var first = chain.Levels[0];
        if (chain.Format != "BC1" || !FalloutBc1Alpha.ContainsTransparency(source.AsSpan(128), first.Width, first.Height, chain.Levels.Count))
            return null;
        // Texture2DRD has a BC1 RGB presentation format only. Keep the encoded GPU
        // image for exact readback. Decode each authored alpha level separately.
        using var pixels = new MemoryStream();
        foreach (var level in chain.Levels)
        {
            using var plane = Image.CreateFromData(level.Width, level.Height, false, Image.Format.Dxt1,
                source.AsSpan(level.Offset, level.Bytes).ToArray());
            if (plane.Decompress() != Error.Ok || plane.GetFormat() != Image.Format.Rgba8)
                throw new InvalidDataException("Partial BC1 transparency decoding failed.");
            pixels.Write(plane.GetData());
        }
        return pixels.ToArray();
    }

    internal static NativePartialMipTexture Create(byte[] bytes, FalloutDdsMipChain chain)
    {
        var alpha = AlphaPlanes(bytes, chain);
        var result = new NativePartialMipTexture { UploadSize = bytes.LongLength - 128 + (alpha?.LongLength ?? 0) };
        Exception? failure = null;
        using var completed = new ManualResetEventSlim();
        RenderingServer.CallOnRenderThread(Callable.From(() =>
        {
            try
            {
                result._device = RenderingServer.GetRenderingDevice() ??
                    throw new NotSupportedException("Authored partial mip textures require the Forward+ or Mobile renderer.");
                using var format = new RDTextureFormat
                {
                    Width = (uint)chain.Levels[0].Width,
                    Height = (uint)chain.Levels[0].Height,
                    Mipmaps = (uint)chain.Levels.Count,
                    TextureType = RenderingDevice.TextureType.Type2D,
                    Format = chain.Format switch
                    {
                        "BC1" => RenderingDevice.DataFormat.Bc1RgbUnormBlock,
                        "BC2" => RenderingDevice.DataFormat.Bc2UnormBlock,
                        "BC3" => RenderingDevice.DataFormat.Bc3UnormBlock,
                        _ => throw new NotSupportedException("Unknown authored block compression format."),
                    },
                    UsageBits = RenderingDevice.TextureUsageBits.SamplingBit | RenderingDevice.TextureUsageBits.CanCopyFromBit,
                };
                using var view = new RDTextureView();
                result._ownedImage = result._device.TextureCreate(format, view, [bytes[128..]]);
                if (!result._ownedImage.IsValid) throw new InvalidDataException("The renderer rejected the authored partial mip texture.");
                if (alpha != null)
                {
                    format.Format = RenderingDevice.DataFormat.R8G8B8A8Unorm;
                    result._alphaImage = result._device.TextureCreate(format, view, [alpha]);
                    if (!result._alphaImage.IsValid) throw new InvalidDataException("The renderer rejected the partial BC1 alpha image.");
                }
                result.TextureRdRid = alpha == null ? result._ownedImage : result._alphaImage;
            }
            catch (Exception error) { failure = error; }
            finally { completed.Set(); }
        }));
        completed.Wait();
        if (failure is not null)
        {
            result.Dispose();
            throw new InvalidDataException("Partial DDS upload failed.", failure);
        }
        result.SetMeta("opennv_dds_source_format", chain.Format);
        result.SetMeta("opennv_dds_authored_levels", chain.Levels.Count);
        return result;
    }

    public override void _Notification(int what)
    {
        if (what == NotificationPredelete) ReleaseImage();
    }

    protected override void Dispose(bool disposing)
    {
        ReleaseImage();
        base.Dispose(disposing);
    }

    private void ReleaseImage()
    {
        if (_device is null || !_ownedImage.IsValid) return;
        var device = _device;
        var image = _ownedImage;
        var alpha = _alphaImage;
        _alphaImage = default;
        _ownedImage = default;
        // Detach the presentation view before releasing its independently owned
        // RenderingDevice image. Resource.Dispose need not send PREDELETE yet.
        TextureRdRid = default;
        RenderingServer.CallOnRenderThread(Callable.From(() =>
        {
            if (alpha.IsValid) device.FreeRid(alpha);
            device.FreeRid(image);
        }));
    }

    internal byte[] ReadAuthoredBytes()
    {
        byte[]? bytes = null;
        Exception? failure = null;
        using var completed = new ManualResetEventSlim();
        RenderingServer.CallOnRenderThread(Callable.From(() =>
        {
            try { bytes = _device!.TextureGetData(_ownedImage, 0); }
            catch (Exception error) { failure = error; }
            finally { completed.Set(); }
        }));
        completed.Wait();
        return bytes ?? throw new InvalidDataException("Authored mip GPU readback is unavailable.", failure);
    }
}
