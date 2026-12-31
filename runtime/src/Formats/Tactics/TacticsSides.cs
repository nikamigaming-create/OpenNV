namespace OpenNV.Runtime.Formats.Tactics;

internal enum TacticsControl
{
    Scenery = 0,
    Computer = 1,
    Human = 2,
}

/// <summary>One side of a mission. Everybody belongs to a player, and every player to a team.</summary>
/// <param name="First">The first of those who belong to it, if there is one.</param>
internal sealed record TacticsPlayer(int Number, string Name, TacticsControl Control, int Team, TacticsLink? First)
{
    private const int Squads = 5;

    internal static TacticsPlayer Read(TacticsReader reader, int number)
    {
        if (reader.Part("<Player>") != 8) throw reader.Wrong("the player has an unknown version");
        var name = reader.Text();
        var control = (TacticsControl)reader.Int();
        if (!Enum.IsDefined(control)) throw reader.Wrong("nobody knows who plays this player");
        reader.Nothing(16);
        var first = new TacticsLink(reader.Short(), reader.Short());
        for (var squad = 0; squad < Squads; squad++)
        {
            if (reader.Part("<Group Header>") != 3) throw reader.Wrong("the squad has an unknown version");
            reader.Nothing(4);
        }
        reader.Nothing(29);
        if (reader.Part("<PInfoH>") != 1) throw reader.Wrong("the player's record has an unknown version");
        reader.Nothing(13);
        var team = reader.Int();
        reader.Nothing(42);
        return new(number, name, control, team, first.Slot > 0 ? first : null);
    }
}

internal sealed record TacticsTeam(int Number, string Name, bool Enabled)
{
    internal const int Most = 9;

    internal static TacticsTeam[] ReadAll(TacticsReader reader)
    {
        var teams = new TacticsTeam[Most];
        for (var number = 0; number < Most; number++)
        {
            if (reader.Part("<Team>") != 2) throw reader.Wrong("the team has an unknown version");
            teams[number] = new(number, reader.Text(), reader.Switch());
            reader.Nothing(4);
        }
        return teams;
    }
}

/// <summary>What every team thinks of every other, from -10 for an enemy to 10 for a friend. It need not be mutual.</summary>
internal sealed class TacticsAlliances
{
    private readonly sbyte[] _feelings;

    private TacticsAlliances(sbyte[] feelings) => _feelings = feelings;

    /// <summary>Nobody thinks anything of anybody.</summary>
    internal static TacticsAlliances Peace { get; } = new(new sbyte[TacticsTeam.Most * TacticsTeam.Most]);

    internal int this[int team, int towards] => _feelings[team * TacticsTeam.Most + towards];

    internal static TacticsAlliances Read(TacticsReader reader)
    {
        var feelings = new sbyte[TacticsTeam.Most * TacticsTeam.Most];
        for (var number = 0; number < feelings.Length; number++)
        {
            feelings[number] = (sbyte)reader.Byte();
            if (feelings[number] is < -10 or > 10) throw reader.Wrong("a team likes another more than is possible");
        }
        return new(feelings);
    }

    internal bool IsSameAs(TacticsAlliances other) => _feelings.AsSpan().SequenceEqual(other._feelings);
}
