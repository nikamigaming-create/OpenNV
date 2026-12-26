namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>What kind of game a mission is made for. The campaign knows only the first.</summary>
internal enum TacticsGame
{
    Mission = 0,
    Skirmish = 1,
    Assault = 2,
    CaptureTheFlag = 3,
    Scavenger = 4,
}

/// <summary>One who can be chosen before the mission begins.</summary>
internal sealed record TacticsSeat(int Player, string Name, int Team, int Control);

/// <summary>What a mission says of itself before it begins.</summary>
/// <param name="Teams">The teams to choose from by their numbers.</param>
/// <param name="Texts">The file with everything that is said or written in it.</param>
/// <param name="Name">The key of its name, or the name itself.</param>
internal sealed record TacticsHead(IReadOnlyDictionary<int, string> Teams, IReadOnlyList<TacticsSeat> Seats, TacticsGame Game, int MostPlayers,
    string Texts, string Name, string Author, string Description, TacticsPicture? Picture)
{
    /// <summary>Where nobody ever chose a file, the editor writes only the ending of one.</summary>
    private const string NoTexts = ".txt";

    internal bool HasTexts => Texts is not ("" or NoTexts);

    internal static TacticsHead Read(TacticsReader reader)
    {
        if (reader.Part("<mph>") != 8) throw reader.Wrong("the head of the mission has an unknown version");
        var teamNames = reader.List(4, reader.Text);
        var teams = reader.List(4, reader.Int);
        var names = reader.List(4, reader.Text);
        var players = reader.List(4, reader.Int);
        var teamsOfPlayers = reader.List(4, reader.Int);
        var controls = reader.List(4, reader.Int);
        if (teams.Length != teamNames.Length) throw reader.Wrong("not every team has a name");
        if (players.Length != names.Length || teamsOfPlayers.Length != names.Length || controls.Length != names.Length)
            throw reader.Wrong("not every player has a name, a team and somebody to play them");
        var seats = players.Select((player, number) => new TacticsSeat(player, names[number], teamsOfPlayers[number], controls[number])).ToArray();
        var game = (TacticsGame)reader.Int();
        if (!Enum.IsDefined(game)) throw reader.Wrong("the kind of game is unknown");
        var most = reader.Int();
        var (texts, name, author, description) = (reader.Text(), reader.Text(), reader.Text(), reader.Text());
        var picture = reader.Switch() ? TacticsPicture.Read(reader) : null;
        if (!reader.Take(3).SequenceEqual((ReadOnlySpan<byte>)[0, 1, 1])) throw reader.Wrong("the head of the mission ends in an unknown way");
        return new(teams.Zip(teamNames).ToDictionary(team => team.First, team => team.Second), seats, game, most, texts, name, author, description, picture);
    }
}
