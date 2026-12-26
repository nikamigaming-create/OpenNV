using OpenNV.TacticsPlayProbe;

// Without arguments: plays in a small room made here. With the folder of an installed game: plays in its missions.
SmallRoom.Run();
if (args.Length > 0) OwnedMissions.Run(args[0]);
Console.WriteLine("ok TacticsPlayProbe");
