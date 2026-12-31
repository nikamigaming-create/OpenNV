using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>A casino as the game's own files describe it: its house rules, its tables, its cards and its chips.</summary>
internal sealed record FalloutCasino(FalloutFormKey Form, string Name, float ShuffleAt, float BlackjackPays, IReadOnlyList<int> ReelStops, int Decks, int MostWinnings,
    FalloutFormKey Chip, FalloutFormKey? WinningsQuest, bool DealerStaysOnSoft17, IReadOnlyList<string> Chips, string SlotMachine, string BlackjackTable, string RouletteTable,
    IReadOnlyList<string> Symbols, string CardBack)
{
    /// <summary>The slot reels have this many pictures each, and as many blanks between them. The games refuse any other number.</summary>
    internal const int Stops = 14;

    internal static FalloutCasino Read(FalloutPluginRecord record)
    {
        if (record.Signature != "CSNO") throw new InvalidDataException($"{record.FormKey} is {record.Signature}, not a casino.");
        var fields = record.ReadSubrecords().ToArray();
        string[] Paths(string signature) => [.. fields.Where(field => field.Signature == signature).Select(field => FalloutDialogueTopic.Text(field.Data.Span))];
        string One(string signature) => Paths(signature) is { Length: > 0 } values && values[^1].Length > 0 ? values[^1] : throw new InvalidDataException($"Casino {record.FormKey} has no {signature}.");
        var data = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (data.Length != 56) throw new InvalidDataException("CSNO DATA extent is not 56 bytes.");
        var stops = new int[7];
        for (var index = 0; index < 7; index++) stops[index] = checked((int)BinaryPrimitives.ReadUInt32LittleEndian(data[(8 + index * 4)..]));
        if (stops.Sum() != Stops) throw new InvalidDataException($"The slot reels of casino {record.FormKey} do not have {Stops} stops.");
        var shuffle = BinaryPrimitives.ReadSingleLittleEndian(data);
        var pays = BinaryPrimitives.ReadSingleLittleEndian(data[4..]);
        if (!float.IsFinite(shuffle) || !float.IsFinite(pays) || pays < 0) throw new InvalidDataException("Casino rules are not finite.");
        var decks = BinaryPrimitives.ReadUInt32LittleEndian(data[36..]);
        if (decks is < 1 or > 16) throw new InvalidDataException("Casino deck count is out of range.");
        var quest = BinaryPrimitives.ReadUInt32LittleEndian(data[48..]);
        var symbols = Paths("ICON");
        var chips = Paths("MODL");
        if (symbols.Length != 7 || chips.Length < 7) throw new InvalidDataException("Casino pictures are incomplete.");
        return new(record.FormKey, FalloutRecordDisplayName.Read(record), Math.Clamp(shuffle, 0, 1), pays, stops, (int)decks, checked((int)BinaryPrimitives.ReadUInt32LittleEndian(data[40..])),
            record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[44..])), quest == 0 ? null : record.Plugin.AdjustFormId(quest),
            (BinaryPrimitives.ReadUInt32LittleEndian(data[52..]) & 1) != 0, chips, One("MOD2"), One("MOD3"), One("MOD4"), symbols, One("ICO2"));
    }

    /// <summary>The picture of a card of this casino's own deck, found next to the picture of its back.</summary>
    internal string Card(FalloutPlayingCard card)
    {
        var at = CardBack.LastIndexOf("_Back", StringComparison.OrdinalIgnoreCase);
        return at < 0 ? throw new InvalidDataException("Casino card back does not name its deck.") : $"{CardBack[..at]}_{"cdhs"[card.Suit]}{card.Rank:00}.dds";
    }
}

/// <summary>Suits: 0 clubs, 1 diamonds, 2 hearts, 3 spades. Ranks: 1 ace to 13 king.</summary>
internal readonly record struct FalloutPlayingCard(int Suit, int Rank)
{
    internal int Worth => Math.Min(Rank, 10);
}
