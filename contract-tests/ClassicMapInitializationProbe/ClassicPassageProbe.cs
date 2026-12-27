using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

// Start an isolated session one hex from an occupied passage. No edits to the
// MAP, script state or actor flags. Only normal responses can open the route.
internal static class ClassicPassageProbe
{
    internal static void Run(string[] args)
    {
        if (args.Length < 8 || args[1] is not ("1" or "2"))
            throw new ArgumentException("Expected campaign, install, MAP, elevation, serial, from, to and dialogue indexes.");
        using var catalog = new ClassicMapCatalog(args[1] == "1" ? Fallout1OwnedContentSource.LoadInstall(args[2]) : Fo2NativeOwnedSource.LoadInstall(args[2]), "fallout-" + args[1]);
        var map = catalog.Destinations.First(s => Path.GetFileNameWithoutExtension(s.MapPath).Equals(args[3], StringComparison.OrdinalIgnoreCase)).MapPath;
        var p = ClassicPremadeReader.Load(catalog.Campaign, path => catalog.Read(path, out _)).First();
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, catalog.Campaign, catalog.ProfileId,
            p.Id, p.GcdSha256, p.BiographySha256, p.PortraitSha256, p.Character, null);
        var serial = int.Parse(args[5]);
        var start = int.Parse(args[6]);
        var end = int.Parse(args[7]);
        var session = new ClassicPlayerSession(catalog, map, choice, int.Parse(args[4]), start, freshCampaign: true);
        var actor = session.Level.Objects.TopLevelObjects.Single(o => o.Serial == serial);
        var gate = actor.Tile;
        Console.WriteLine($"BEFORE map={map} tile={gate} serial={serial} blocked={!session.Walkable.Contains(gate)} from={session.Walkable.Contains(start)} to={session.Walkable.Contains(end)}");
        if (!session.Walkable.Contains(start) || !session.Walkable.Contains(end) || session.Walkable.Contains(gate) || session.RequestMove(end))
            throw new InvalidDataException("Expected a closed passage with accessible ground at both ends.");
        var responses = 0;
        foreach (var exchange in args.Skip(8))
        {
            var parts = exchange.Split(':');
            var who = int.Parse(parts[0]);
            var options = new Queue<string>(parts.Length > 1 ? parts[1].Split(',', StringSplitOptions.RemoveEmptyEntries) : []);
            var source = session.Level.Objects.TopLevelObjects.Single(o => o.Serial == who);
            var destination = who == serial ? start : ClassicHexGrid.Neighbors(session.ActorMotion.CurrentTile(source))
                .Where(n => session.Walkable.Contains(n) && ClassicHexGrid.Path(session.Tile, n, session.Walkable).Length != 0)
                .OrderBy(n => ClassicHexGrid.Distance(session.Tile, n)).First();
            if (destination != session.Tile)
            {
                if (!session.RequestMove(destination)) throw new InvalidDataException("Cannot reach the next speaker.");
                session.Advance(session.RemainingPath.Count + 1);
                if (session.Tile != destination) throw new InvalidDataException($"Walk interrupted at {session.Tile} on the way to {destination}.");
            }
            session.Actors.Talk(who);
            var program = session.Actors.Program(who) ?? throw new InvalidDataException("No speaker program.");
            for (int step = 0; session.Doors.Conversation is { } turn; step++)
            {
                if (step >= 64) throw new InvalidDataException("Too many turns.");
                var targets = turn.Options.Select(o => program.ProcedureOrder[o.Source.TargetProcedureIndex].Name).ToArray();
                Console.WriteLine($"TURN {who}/{step} replies={string.Join(',', turn.Replies.Select(o => o.Id))} choices={string.Join(',', targets)}");
                int? index = null;
                if (turn.Options.Length != 0)
                {
                    if (!options.TryDequeue(out var wanted)) throw new InvalidDataException("Incomplete dialogue path.");
                    index = int.TryParse(wanted, out var value) ? value : Array.IndexOf(targets, wanted);
                    if (index < 0) throw new InvalidDataException("Missing option " + wanted);
                    responses++;
                }
                session.Actors.Respond(turn, index);
            }
            if (options.Count != 0) throw new InvalidDataException("Unused responses.");
        }
        session.Doors.Advance(.2);
        var open = session.Walkable.Contains(gate);
        var moved = session.RequestMove(end);
        var route = session.RemainingPath.ToArray();
        Console.WriteLine($"AFTER open={open} destroyed={session.Actors.Destroyed(session.MapPath, serial)} route={string.Join(',', route)}");
        if (!open || !moved || !route.Contains(gate)) throw new InvalidDataException("No walk through the released hex.");
        session.Advance(route.Length + 1);
        if (session.Tile != end) throw new InvalidDataException("Failed to reach other side.");
        Console.WriteLine($"OPENNV_CLASSIC_PASSAGE map={map} gate={gate} crossed={session.Tile} responses={responses}");
    }
}
