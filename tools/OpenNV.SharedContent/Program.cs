using System.Diagnostics;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.SharedContent;
using OpenNV.SharedContent.Creatures;
using OpenNV.SharedContent.Items;
using OpenNV.SharedContent.Missions;
using OpenNV.SharedContent.People;
using OpenNV.SharedContent.Talk;

IContentModule[] classicModules = [new PeopleModule(), new ItemsModule(), new CreaturesModule(), new TalkModule(), new WorldModule(), new FilmModule()], tacticsModules = [new MissionsModule(), new WorldModule(), new DistrictModule()];

try
{
    switch (args)
    {
        case ["export", var game, .. var options]:
            Export(game, new Options(options));
            return 0;
        case ["check", var folder, .. var options]:
            return Check(folder, new Options(options));
        case ["compare", var older, var newer]:
            new ExportComparison(older, newer).Print(Console.Out);
            return 0;
        case ["local-faces", var olderCast, var to]:
            WriteLocalFaces(olderCast, to);
            return 0;
        case ["schemas"]:
            SchemaFiles.Write(Path.Combine(OurRepository.Root, "shared", "schemas"));
            return 0;
        case ["fixture"]:
            Fixture.Write(OurRepository.Root, Path.Combine(OurRepository.Root, "shared", "fixtures"));
            return 0;
        default:
            Console.Error.WriteLine("""
                Shares OpenNV's content with other engines; docs/shared-content.md is the contract. Owned games are only read.
                export <fallout-1|fallout-2> --install <folder> --stage <New Vegas data> --to <folder>
                       [--only <module>[/<part>],...] [--force] [--godot <program>] [--local-faces <file>]
                export fallout-tactics --install <folder> --to <folder> [--only <module>[/<part>],...] [--force]
                       [--stage <New Vegas data> --godot <program> for world and districts]
                check <folder> [--partial] [--package]
                compare <older folder> <newer folder>
                local-faces <older cast of T4WVR> <new local file outside this repository's Git>
                schemas
                fixture
                """);
            return 2;
    }
}
catch (Exception error) when (error is ArgumentException or IOException or InvalidDataException or InvalidOperationException or NotSupportedException)
{
    Console.Error.WriteLine($"OPENNV_SHARED_FAIL {error}");
    return 1;
}

void Export(string game, Options options)
{
    var isTactics = game == TacticsSource.Game;
    var modules = isTactics ? tacticsModules : classicModules;
    var stage = isTactics ? options.Value("--stage") ?? "" : options.Required("--stage");
    var request = new ExportRequest(game, options.Required("--install"), stage, options.Required("--to"),
        options.Value("--godot"), options.Value("--local-faces"));
    var choices = options.Value("--only") is { } only
        ? only.Split(',').Select(ExportChoice.Parse).ToArray() : [.. modules.Where(module => module is MissionsModule || stage.Length != 0).Select(module => new ExportChoice(module.Name))];
    if (isTactics && stage.Length == 0 && choices.Any(choice => choice.Module != "missions"))
        throw new ArgumentException("The land and the districts of Tactics need the New Vegas data folder with --stage.");
    var unknown = choices.Select(choice => choice.Module).Except(modules.Select(module => module.Name)).ToArray();
    if (unknown.Length > 0) throw new ArgumentException($"There is no module {string.Join(", ", unknown)}.");
    using var job = new ExportJob(request, OurRepository.Root);
    new Exporter(job, modules, options.Has("--force")).Run(choices, SourceRevision());
}

// The folder may be one game's export or hold one for each game.
int Check(string folder, Options options)
{
    var games = File.Exists(Path.Combine(folder, ExportManifest.FileName)) ? [folder]
        : Directory.GetDirectories(folder).Where(game => File.Exists(Path.Combine(game, ExportManifest.FileName))).ToArray();
    if (games.Length == 0) throw new ArgumentException($"{folder} holds no export.");
    var complaints = games.SelectMany(game => new ExportCheck(game, Path.Combine(OurRepository.Root, "shared"))
        .Run(options.Has("--partial"), options.Has("--package")).Select(complaint => $"{Path.GetFileName(game)}: {complaint}")).ToArray();
    foreach (var complaint in complaints) Console.WriteLine(complaint);
    Console.WriteLine($"OPENNV_SHARED_CHECK exports={games.Length} complaints={complaints.Length}");
    return complaints.Length == 0 ? 0 : 1;
}

static void WriteLocalFaces(string olderCast, string to)
{
    var spelled = JsonSerializer.SerializeToUtf8Bytes(FittedCast.ToLocalFaces(File.ReadAllBytes(olderCast)));
    _ = ClassicLocalFaces.Read(spelled);
    using var file = new FileStream(to, FileMode.CreateNew);
    file.Write(spelled);
}

// Uncommitted work has no revision that anybody else could look up.
static string SourceRevision() => Git("rev-parse", "HEAD") + (Git("status", "--porcelain", "--untracked-files=no").Length > 0 ? "-changed" : "");

static string Git(params string[] arguments)
{
    using var git = Process.Start(new ProcessStartInfo("git", arguments) { WorkingDirectory = OurRepository.Root, RedirectStandardOutput = true })
        ?? throw new InvalidOperationException("Git did not start.");
    var said = git.StandardOutput.ReadToEnd();
    git.WaitForExit();
    return git.ExitCode == 0 ? said.Trim() : throw new InvalidOperationException("The repository's revision is unknown.");
}

/// <summary>Named values and switches behind a command.</summary>
internal sealed class Options(string[] words)
{
    internal bool Has(string name) => words.Contains(name);

    internal string? Value(string name)
    {
        var at = Array.IndexOf(words, name);
        if (at < 0) return null;
        return at + 1 < words.Length ? words[at + 1] : throw new ArgumentException($"{name} needs a value.");
    }

    internal string Required(string name) => Value(name) ?? throw new ArgumentException($"{name} is missing.");
}
