using System.IO.Compression;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A mission: the scenery and everything that lives, lies or happens in it.</summary>
internal sealed record TacticsMission(TacticsMap Map, IReadOnlyList<TacticsEntity> Entities)
{
    internal static TacticsMission Read(byte[] bytes, string name)
    {
        var reader = new TacticsReader(Unpack(bytes, name), name);
        // The names of the teams and a small picture of the map come before it.
        reader.Find("<mapManager>");
        var map = TacticsMap.Read(reader);
        // Which tiles belong together is written in between.
        reader.Find("<entity_file>");
        return new(map, TacticsEntity.ReadAll(reader));
    }

    private static byte[] Unpack(byte[] bytes, string name)
    {
        var reader = new TacticsReader(bytes, name);
        reader.Part("<world>");
        var length = reader.Int();
        if (reader.Int() != length || length < 0) throw reader.Wrong("it does not know how long it is");
        using var packed = new ZLibStream(new MemoryStream(bytes, reader.Position, reader.Left), CompressionMode.Decompress);
        var whole = new byte[length];
        packed.ReadExactly(whole);
        return whole;
    }
}
