using System.Collections;
using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>Some of the hexes of one floor, one bit each. Copying and combining a whole floor costs a few hundred words.</summary>
internal sealed class ClassicHexSet : IReadOnlySet<int>
{
    private readonly ulong[] _bits;

    internal ClassicHexSet(IEnumerable<int> tiles)
    {
        _bits = new ulong[(ClassicHexGrid.Count + 63) / 64];
        foreach (var tile in tiles)
            if ((uint)tile < ClassicHexGrid.Count) _bits[tile >> 6] |= 1UL << (tile & 63);
        Count = Size();
    }

    private ClassicHexSet(ulong[] bits)
    {
        _bits = bits;
        Count = Size();
    }

    public int Count { get; }
    public bool Contains(int tile) => (uint)tile < ClassicHexGrid.Count && (_bits[tile >> 6] & 1UL << (tile & 63)) != 0;

    internal ClassicHexSet With(ClassicHexSet other) => new([.. _bits.Zip(other._bits, (left, right) => left | right)]);
    internal ClassicHexSet Without(ClassicHexSet other) => new([.. _bits.Zip(other._bits, (left, right) => left & ~right)]);

    private int Size()
    {
        var count = 0;
        foreach (var word in _bits) count += BitOperations.PopCount(word);
        return count;
    }

    public IEnumerator<int> GetEnumerator()
    {
        for (var index = 0; index < _bits.Length; index++)
            for (var word = _bits[index]; word != 0; word &= word - 1) yield return index * 64 + BitOperations.TrailingZeroCount(word);
    }

    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
    public bool IsProperSubsetOf(IEnumerable<int> other) => this.ToHashSet().IsProperSubsetOf(other);
    public bool IsProperSupersetOf(IEnumerable<int> other) => this.ToHashSet().IsProperSupersetOf(other);
    public bool IsSubsetOf(IEnumerable<int> other) => this.ToHashSet().IsSubsetOf(other);
    public bool IsSupersetOf(IEnumerable<int> other) => other.All(Contains);
    public bool Overlaps(IEnumerable<int> other) => other.Any(Contains);
    public bool SetEquals(IEnumerable<int> other) => this.ToHashSet().SetEquals(other);
}
