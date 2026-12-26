using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>
/// Plays a recorded film from its files alone, the way another engine would. It knows nodes, tracks and bones, and nothing of
/// how OpenNV stages films.
/// </summary>
internal sealed class FilmPlayer
{
    private readonly string _folder;
    private readonly Dictionary<string, byte[]> _files = [];
    private readonly float[] _samples;

    /// <param name="folder">The export of the game.</param>
    internal FilmPlayer(string folder, string name)
    {
        _folder = folder;
        Film = SharedDocument.Read<Film>(File.ReadAllBytes(Path.Combine(folder, "films", $"{name}.json")));
        _samples = [.. List<float>(Film.Samples)];
    }

    internal Film Film { get; }

    /// <summary>A moment as a number of samples and a share of the way to the next one.</summary>
    internal float Sample(float seconds)
    {
        var next = Array.BinarySearch(_samples, seconds);
        if (next >= 0) return next;
        next = ~next;
        if (next == 0 || next == _samples.Length) return Math.Clamp(next, 0, _samples.Length - 1);
        return next - 1 + (seconds - _samples[next - 1]) / (_samples[next] - _samples[next - 1]);
    }

    internal float[] Value(FilmTrack track, float sample)
    {
        var keys = List<ushort>(track.Keys);
        var width = track.Values.Count == 0 ? 0 : List<float>(track.Values).Length / track.Values.Count;
        var values = List<float>(track.Values);
        var after = 0;
        while (after < keys.Length && keys[after] <= sample) after++;
        var before = Math.Max(0, after - 1);
        var from = values.Slice(before * width, width);
        if (track.Steps || after == 0 || after == keys.Length) return from.ToArray();
        var to = values.Slice(after * width, width);
        var share = (sample - keys[before]) / (keys[after] - keys[before]);
        var value = new float[width];
        for (var axis = 0; axis < width; axis++) value[axis] = Mathf.Lerp(from[axis], to[axis], share);
        return value;
    }

    private Transform3D Place(FilmTrack? at, FilmTrack? turn, FilmTrack? size, float sample)
    {
        var origin = at is null ? Vector3.Zero : Vector(Value(at, sample));
        var basis = turn is null ? Basis.Identity : new Basis(Turn(Value(turn, sample)));
        return new(size is null ? basis : basis * Basis.FromScale(Vector(Value(size, sample))), origin);
    }

    private static Vector3 Vector(float[] row) => new(row[0], row[1], row[2]);
    private static Quaternion Turn(float[] row) => new Quaternion(row[0], row[1], row[2], row[3]).Normalized();

    /// <summary>Where a node is in the scene.</summary>
    internal Transform3D Place(int number, float sample)
    {
        var node = Film.Nodes[number];
        var own = Place(node.At, node.Turn, node.Size, sample);
        if (node.Parent is not { } parent) return own;
        var above = Place(parent, sample);
        return (node.Bone is { } bone ? above * Bone(Film.Nodes[parent].Body!, bone, sample) : above) * own;
    }

    /// <summary>Where a bone is within its body.</summary>
    internal Transform3D Bone(FilmBody body, int number, float sample)
    {
        var bone = body.Bones[number];
        var own = Place(bone.At, bone.Turn, bone.Size, sample);
        return bone.Parent is { } parent ? Bone(body, parent, sample) * own : own;
    }

    internal bool Seen(int number, float sample) => Film.Nodes[number] is var node &&
        (node.Seen is null || Value(node.Seen, sample)[0] != 0) && (node.Parent is not { } parent || Seen(parent, sample));

    private ReadOnlySpan<T> List<T>(SharedArray list) where T : unmanaged
    {
        if (!_files.TryGetValue(list.File, out var bytes)) _files[list.File] = bytes = File.ReadAllBytes(Path.Combine(_folder, list.File));
        return MemoryMarshal.Cast<byte, T>(bytes.AsSpan((int)list.Offset, list.Count * SharedArrays.ElementSize(list.Type)));
    }
}
