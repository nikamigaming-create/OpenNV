using OpenNV.SharedContentProbe;

// Without arguments the schemas, the fixture, the check and the exporter are tried by themselves. With an export of one game,
// the folder of that game and the owned New Vegas data, the export is also held against what the running game would use.
if (args.Length is not (0 or 3)) throw new ArgumentException("Give nothing, or an export of one game, that game's folder and the New Vegas data.");

using (var scratch = new Scratch())
{
    var fixture = KeptFiles.Check(scratch);
    BrokenExports.Check(scratch, fixture);
    BrokenLands.Check(scratch);
    RepeatedExports.Check(scratch);
}
CompiledScripts.Check();
RecordedFilm.Check();
Console.WriteLine("OPENNV_SHARED_CONTENT_PASS schemas=true fixture=true broken=refused repeated=true steps=true film=true");

if (args.Length == 0) return;
OwnedExport.Check(args[0], args[1], args[2]);
