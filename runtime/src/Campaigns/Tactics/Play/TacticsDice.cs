namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Chance that can be saved: the same state always goes on in the same way.</summary>
internal sealed class TacticsDice(ulong state)
{
    internal ulong State { get; private set; } = state;

    internal void Restore(ulong state) => State = state;

    /// <summary>A whole number from one up to and including the other.</summary>
    internal int Roll(int least, int most) => least + (int)(Next() % (ulong)(most - least + 1));

    /// <summary>Whether something with so many chances in a hundred comes about.</summary>
    internal bool Hits(int percent) => Roll(1, 100) <= percent;

    /// <summary>The published SplitMix64 step: every state comes up once before any comes back.</summary>
    private ulong Next()
    {
        State += 0x9e3779b97f4a7c15;
        var mixed = State;
        mixed = (mixed ^ mixed >> 30) * 0xbf58476d1ce4e5b9;
        mixed = (mixed ^ mixed >> 27) * 0x94d049bb133111eb;
        return mixed ^ mixed >> 31;
    }
}
