using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>An authored action animation: its length and the frame on which it takes effect.</summary>
internal sealed record ClassicActionClip(string Path, int Frames, int Fps, int ContactFrame)
{
    internal double ContactSeconds => (double)ContactFrame / Fps;
    internal double Duration => (double)Frames / Fps;
    internal int Frame(double elapsed) => Math.Clamp((int)Math.Floor(elapsed * Fps), 0, Frames - 1);

    internal static ClassicActionClip Read(Func<string, byte[]> read, string path)
    {
        var bytes = read(path);
        if (bytes.Length < 62) throw new InvalidDataException("Action FRM header is truncated.");
        var first = Fallout1NativeFrmReader.ReadFirstFrame(bytes);
        if (first.FramesPerDirection <= 0) throw new InvalidDataException("Action FRM has no frames.");
        return new(path, first.FramesPerDirection, first.StoredFps == 0 ? 10 : first.StoredFps,
            Math.Min(BinaryPrimitives.ReadUInt16BigEndian(bytes.AsSpan(6)), first.FramesPerDirection - 1));
    }
}

internal sealed record ClassicActionPose(string Path, int Frame, int Rotation, int Animation, double Phase);
