using System.Buffers.Binary;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// What a game's own record says about one kind of person or animal. Stats hold what they were born with together with what the
/// record adds to it, and Skills only what it adds.
/// </summary>
internal sealed record ClassicCritterDefinition(int Pid, int Message, uint Fid, int Script, int AiPacket, int Team, uint Flags,
    int[] Stats, int[] Skills, int Body, int Experience, int KilledAs, int? DamageType)
{
    private const int StatCount = 35, SkillCount = 18;
    private const int Born = 48, Added = Born + StatCount * 4, Trained = Added + StatCount * 4;
    private const int LengthInFirstGame = 412, Length = 416;
    private const uint Merchant = 2;

    /// <summary>Whether they deal in what they carry.</summary>
    internal bool Trades => IsMerchant(Flags);

    internal static bool IsMerchant(uint flags) => (flags & Merchant) != 0;

    internal static ClassicCritterDefinition Read(byte[] bytes)
    {
        if (bytes.Length is not (LengthInFirstGame or Length)) throw new InvalidDataException("A creature prototype has an unknown size.");
        int Word(int offset) => BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(offset));
        return new(Word(0), Word(4), unchecked((uint)Word(8)), Word(28), Word(36), Word(40), unchecked((uint)Word(44)),
            [.. Enumerable.Range(0, StatCount).Select(stat => Word(Born + stat * 4) + Word(Added + stat * 4))],
            [.. Enumerable.Range(0, SkillCount).Select(skill => Word(Trained + skill * 4))],
            Word(400), Word(404), Word(408), bytes.Length == Length ? Word(412) : null);
    }
}
