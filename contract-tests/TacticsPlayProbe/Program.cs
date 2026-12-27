using OpenNV.TacticsPlayProbe;

// Without arguments: plays in a small room made here. With the folder of an installed game: plays in its missions, or only in those that are named.
SmallRoom.Run();
AfieldTests.Run();
CountryTests.Run();
LayoutTests.Run();
PerimeterTests.Run();
SculptureTests.Run();
if (args.Length is 2 or 3 && args[0] == "--ground")
{
    CountryTests.Inspect(args[1], args.Length == 3 ? args[2] : null);
    return;
}

if (args.Length == 2 && args[0] == "--survey")
{
    PlaceSurvey.Run(args[1]);
    return;
}

if (args.Length is 2 or 3 && args[0] == "--inspect-tile")
{
    TileInspection.Inspect(args[1], args.Length == 3 && args[2] == "--picture");
    return;
}

if (args.Length >= 2 && args[0] == "--inspect-sculpture")
{
    SculptureInspection.Run(args);
    return;
}

if (args.Length >= 4 && args[0] == "--grid")
{
    OwnedSectors.Run(args[1], args[2], args[3], args[4..]);
    return;
}
if (args.Length == 1) OwnedMissions.Run(args[0]);
if (args.Length > 1) OwnedMissions.One(args[0], args[1], args[2..]);
Console.WriteLine("ok TacticsPlayProbe");
