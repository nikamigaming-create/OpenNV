using System.Text.Json;
using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Makes the parts of the shared content that only exist while the game runs. tools/OpenNV.SharedContent starts it and
/// gives it one argument: the file with the request. Each part is made in a folder of its own below the one that
/// the request names. If one cannot be made, the whole run fails and nothing is taken over.
/// </summary>
public sealed partial class SharedContentHost : Node3D
{
    public override async void _Ready()
    {
        try
        {
            if (DisplayServer.GetName() == "headless") throw new NotSupportedException("Without a window Godot forgets where the many copies of a shape stand.");
            var request = JsonSerializer.Deserialize<SharedRequest>(await File.ReadAllBytesAsync(OS.GetCmdlineUserArgs().Single()), SharedDocument.Spelling)!;
            // Models of the later games ask the scene they are in for the time.
            AddChild(new RuntimeNifApplicationClock());
            using var maker = Maker(request);
            foreach (var name in request.Parts)
            {
                var part = new SharedPart(request.Module, Path.Combine(request.Folder, name));
                NoteConfiguration(part);
                maker.Make(name, part);
                part.Finish();
                GD.Print($"OPENNV_SHARED_PART {request.Module}/{name}");
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_SHARED_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    /// <summary>The root of this repository.</summary>
    internal static string Repository => Path.GetFullPath(Path.Combine(ProjectSettings.GlobalizePath("res://"), ".."));

    private IPartMaker Maker(SharedRequest request) => request.Module switch
    {
        WorldParts.Module when request.Game == CountryParts.Game => new CountryParts(request, this),
        WorldParts.Module => new WorldParts(request, this),
        DistrictParts.Module => new DistrictParts(request),
        FilmParts.Module => new FilmParts(request, this),
        _ => throw new NotSupportedException($"{request.Module} is not made here."),
    };

    // Our own rules for the old games. Which of them a room or a scene goes by cannot be told from outside, so each part depends on all.
    private static void NoteConfiguration(SharedPart part)
    {
        foreach (var file in DirAccess.GetFilesAt("res://config").Where(file => file.StartsWith("classic-", StringComparison.Ordinal) || file.StartsWith("shared-", StringComparison.Ordinal)))
            part.ReadRepository(Repository, $"runtime/config/{file}");
    }
}

/// <summary>Makes the parts of one module, one after the other.</summary>
internal interface IPartMaker : IDisposable
{
    void Make(string name, SharedPart part);
}
