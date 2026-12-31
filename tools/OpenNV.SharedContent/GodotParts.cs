using System.Diagnostics;
using System.Text.Json;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>
/// Has Godot make parts whose rooms and scenes only exist while the game runs. Godot is started once for all the
/// parts asked for, silent and in a small window: without one it forgets where the many copies of a shape stand. Its scene reads the request and makes each part with a <see cref="SharedPart"/>, as the modules here do.
/// </summary>
internal static class GodotParts
{
    private const string Scene = "res://tools/SharedContent/SharedContent.tscn";

    internal static void Write(ExportJob job, IContentModule module, IReadOnlyList<string> parts)
    {
        var godot = job.Request.Godot ?? throw new ArgumentException($"{module.Name} is made in the running game: name its program with --godot.");
        var folder = Path.Combine(job.Staging, module.Name);
        Directory.CreateDirectory(folder);
        var request = Path.Combine(folder, "request.json");
        File.WriteAllBytes(request, JsonSerializer.SerializeToUtf8Bytes(new SharedRequest(job.Game, Path.GetFullPath(job.Request.Install),
            Path.GetFullPath(job.Request.Stage), module.Name, [.. parts], folder), SharedDocument.Spelling));

        var start = new ProcessStartInfo(godot) { UseShellExecute = false };
        foreach (var argument in new[] { "--xr-mode", "off", "--audio-driver", "Dummy", "--resolution", "64x64", "--path", Path.Combine(job.Repository, "runtime"), Scene, "--", request })
            start.ArgumentList.Add(argument);
        using var running = Process.Start(start) ?? throw new InvalidOperationException("Godot did not start.");
        running.WaitForExit();
        if (running.ExitCode != 0) throw new InvalidOperationException($"Godot could not make {module.Name} and ended with {running.ExitCode}.");
    }
}
