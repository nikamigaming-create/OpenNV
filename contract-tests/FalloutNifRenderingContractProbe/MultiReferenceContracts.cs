using OpenNV.Runtime.Formats.Gamebryo;

internal static class MultiReferenceContracts
{
    internal static void Run()
    {
        static void Reject(Action action)
        {
            try { action(); }
            catch (InvalidDataException) { return; }
            throw new InvalidOperationException("Invalid aggregate link accepted");
        }
        var links = new List<(uint Source, uint Keyword, uint Target)>();
        FalloutMultiReferenceLod.Decode(1, [2, 0, 0, 0], links);
        FalloutMultiReferenceLod.Decode(1, [17, 0, 0, 0, 2, 0, 0, 0, 18, 0, 0, 0, 5, 0, 0, 0], links);
        FalloutMultiReferenceLod.Decode(2, [17, 0, 0, 0, 3, 0, 0, 0], links);
        FalloutMultiReferenceLod.Decode(4, [17, 0, 0, 0, 3, 0, 0, 0], links);
        Reject(() => FalloutMultiReferenceLod.Decode(1, [], links));
        Reject(() => FalloutMultiReferenceLod.Decode(1, new byte[12], links));
        var bases = new Dictionary<uint, uint> { [1] = 10, [2] = 10, [3] = 11, [4] = 10, [5] = 11 };
        var flags = new Dictionary<uint, uint> { [10] = 0x8000, [11] = 0x808000 };
        var lod = FalloutMultiReferenceLod.Resolve(17, links, bases, flags);
        if (lod.Shells != 1 || lod.Parts != 3 || lod.Indirect != 1 || lod.Unresolved != 0 ||
            !lod.IsShell(3) || lod.IsShell(2) || lod.IsShell(5) || lod.Owner(5) != 5 ||
            lod.Owner(1) != 3 || lod.Owner(2) != 3 || lod.Owner(4) != 3)
            throw new InvalidOperationException("Aggregate membership changed");
        var bad = FalloutMultiReferenceLod.Resolve(17, [(1, 17, 99), (4, 17, 2)], bases, flags);
        if (bad.Shells != 0 || bad.Unresolved != 2 || bad.Owner(1) != 1 || bad.Owner(4) != 4)
            throw new InvalidOperationException("Dangling links suppressed geometry");
        var gap = FalloutMultiReferenceLod.Resolve(17, [(1, 17, 99), (99, 17, 3)], bases, flags);
        if (gap.Unresolved != 2 || gap.Parts != 0 || gap.Shells != 0 || gap.Owner(1) != 1)
            throw new InvalidOperationException("A missing intermediate reference claimed its parent");
        Reject(() => FalloutMultiReferenceLod.Resolve(17, [(1, 17, 2), (2, 17, 1)], bases, flags));
        Reject(() => FalloutMultiReferenceLod.Resolve(17, [(1, 17, 2), (1, 17, 3)], bases, flags));
        Reject(() => FalloutMultiReferenceLod.Resolve(17, [(1, 17, 0)], bases, flags));
    }
}
