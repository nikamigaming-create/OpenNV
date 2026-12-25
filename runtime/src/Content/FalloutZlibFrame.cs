using System.IO.Compression;

namespace OpenNV.Runtime.Content;

/// <summary>Unpacks what the games' files store in complete zlib frames, which is nearly everything in them.</summary>
internal static class FalloutZlibFrame
{
    // DEFLATE cannot pack tighter than this, so a larger declaration is not worth making room for.
    private const long MostPerByte = 1032;

    /// <summary>
    /// Unpacks a frame in one go. Success means that the frame is whole, that its checksum matches and that nothing follows it. Otherwise
    /// nothing is said about why: that is for the one who asked to find out.
    /// </summary>
    internal static bool TryInflate(ArraySegment<byte> frame, uint expectedBytes, out byte[] data)
    {
        data = [];
        if (frame.Count == 0 || expectedBytes > Math.Min(frame.Count * MostPerByte, Array.MaxLength)) return false;
        var inflated = GC.AllocateUninitializedArray<byte>((int)expectedBytes);
        try
        {
            using var packed = new ExactInput(frame);
            using var inflater = new ZLibStream(packed, CompressionMode.Decompress);
            if (inflater.ReadAtLeast(inflated, inflated.Length, throwOnEndOfStream: false) != inflated.Length ||
                inflater.ReadByte() != -1 || packed.Position != packed.Length) return false;
        }
        catch (InvalidDataException) { return false; }
        data = inflated;
        return true;
    }

    /// <summary>
    /// Ends exactly where the frame has to. The inflater stops asking as soon as it has the whole frame: it must not want more than there is,
    /// and as the last byte is only given out after all the others, one that nobody has fetched does not belong to the frame.
    /// </summary>
    private sealed class ExactInput(ArraySegment<byte> bytes) : MemoryStream(bytes.Array!, bytes.Offset, bytes.Count, writable: false)
    {
        public override int Read(byte[] buffer, int offset, int count)
        {
            var left = (int)(Length - Position);
            if (left == 0) throw new InvalidDataException("The frame is not complete.");
            return base.Read(buffer, offset, Math.Min(count, Math.Max(1, left - 1)));
        }
    }
}
