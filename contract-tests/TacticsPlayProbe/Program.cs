using OpenNV.TacticsPlayProbe;

// Without arguments: plays in a small room made here. With the folder of an installed game: plays in its missions, or only in those that are named.
SmallRoom.Run();
if (args.Length == 1) OwnedMissions.Run(args[0]);
if (args.Length > 1) OwnedMissions.One(args[0], args[1], args[2..]);
Console.WriteLine("ok TacticsPlayProbe");
