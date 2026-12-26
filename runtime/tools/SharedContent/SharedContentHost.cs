using System.Text.Json;
using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Makes the parts of the shared content that only exist while the game runs. tools/OpenNV.SharedContent starts it without a
/// window and gives it one argument: the file with the request. Each part is made in a folder of its own below the one that
/// the request names. If one cannot be made, the whole run fails and nothing is taken over.
/// </summary>
public sealed partial class SharedContentHost : Node3D
{
    public override async void _Ready()
    {
        try
        {
            var request = JsonSerializer.Deserialize<SharedRequest>(await File.ReadAllBytesAsync(OS.GetCmdlineUserArgs().Single()), SharedDocument.Spelling)!;
            foreach (var name in request.Parts)
            {
                var part = new SharedPart(request.Module, Path.Combine(request.Folder, name));
                await Make(request, name, part);
                part.Finish();
            }
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_SHARED_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private static Task Make(SharedRequest request, string name, SharedPart part) => request.Module switch
    {
        _ => throw new NotSupportedException($"{request.Module}/{name} is not made here."),
    };
}
