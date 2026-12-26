using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Reads the ground of every cell of every land and builds every model that ships with Fallout 3 or New Vegas, and says which could not be
/// and why. OPENNV_SWEEP holds: game folder; campaign; part; parts; only models under this folder or "land" (optional).
/// </summary>
public sealed partial class WorldSweep : Node
{
    public override async void _Ready()
    {
        try
        {
            var plan = OS.GetEnvironment("OPENNV_SWEEP").Split(';', StringSplitOptions.TrimEntries);
            var part = int.Parse(plan[2]);
            var parts = int.Parse(plan[3]);
            var only = plan.Length > 4 ? plan[4] : "";
            RuntimeLiveContentSource.Configure(plan[0], plan[1], activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(plan[0]), includeImplicitPlugins: false);
            var content = RuntimeLiveContentSource.Current!;
            var faults = new ConcurrentDictionary<string, ConcurrentQueue<string>>();
            var land = 0;
            var bare = 0;
            var built = 0;
            void Fault(string what, string where, Exception error)
            {
                var reason = System.Text.RegularExpressions.Regex.Replace(error.Message.Split('\n')[0], @"[0-9A-Za-z]+\.esm:[0-9a-f]+|(?<![A-Za-z])-?\d+(\.\d+)?", "#");
                if (error is not (InvalidDataException or NotSupportedException or FileNotFoundException)) reason = error.GetType().Name + " " + reason + error.StackTrace?.Split('\n').FirstOrDefault(line => line.Contains("OpenNV"))?.Trim();
                GD.Print($"OPENNV_SWEEP_RAW {where}\t{error.Message.Split('\n')[0]}");
                faults.GetOrAdd(what + " " + reason, _ => new()).Enqueue(where);
            }
            if (part == 0 && only is "" or "land")
            {
                using var records = FalloutPluginStack.Load(content.PluginSources);
                var worlds = new ConcurrentDictionary<string, int>();
                Parallel.ForEach(records.EffectiveRecords("CELL").ToArray(), new ParallelOptions { MaxDegreeOfParallelism = 8 }, record =>
                {
                    try
                    {
                        var cell = FalloutCellSceneReader.ReadDefinition(records, record.FormKey);
                        try
                        {
                            if (FalloutWaterLook.InCell(records, cell) is { } water)
                            {
                                FalloutWaterLook.Read(records, water.Water);
                                worlds.AddOrUpdate("water " + (cell.Worldspace?.ToString() ?? "rooms"), 1, (_, count) => count + 1);
                            }
                        }
                        catch (Exception error)
                        {
                            Fault("water", record.FormKey.ToString(), error);
                        }
                        if (cell.Worldspace is null || cell.Coordinates is null || (record.Flags & 0x400) != 0) return;
                        if (FalloutLandscapeTransportResolver.ResolveCell(records, cell, record.FormKey) is null) Interlocked.Increment(ref bare); else Interlocked.Increment(ref land);
                    }
                    catch (Exception error) { Fault("cell", record.FormKey.ToString(), error); }
                });
                GD.Print($"OPENNV_SWEEP_LAND ground={land} bare={bare} " + string.Join(' ', worlds.OrderBy(row => row.Key).Select(row => $"{row.Key}={row.Value}")));
            }
            if (only != "land")
            {
                var paths = content.ResourcePathsUnder("meshes" + (only == "" ? "" : "/" + only)).Where(path => path.EndsWith(".nif", StringComparison.OrdinalIgnoreCase)).Where((_, index) => index % parts == part).ToArray();
                var from = Time.GetTicksMsec();
                AddChild(new RuntimeNifApplicationClock());
                var current = "";
                RuntimeNativeNifMeshBuilder.PartObserver = (part, _, reason) => Fault("part " + part.Split(':')[0], current, new NotSupportedException(reason));
                for (var index = 0; index < paths.Length; index++)
                {
                    var path = current = paths[index];
                    if (index % 100 == 0) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    try
                    {
                        if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("not readable");
                        var file = FalloutNifFile.Read(bytes);
                        // Far land has shapes without a look of their own; the far-land owner gives them one.
                        var scene = RuntimeNativeNifMeshBuilder.Build(file, .0142875f, contentSource: content, unboundPropertyFreeLod: path.Contains("landscape\\lod", StringComparison.OrdinalIgnoreCase) ? _ => { } : null, autoStartManagedLoops: false);
                        scene.Root.Free();
                        built++;
                    }
                    catch (Exception error) { Fault("model", path, error); }
                }
                GD.Print($"OPENNV_SWEEP_MODELS part={part} tried={paths.Length} built={built} seconds={(Time.GetTicksMsec() - from) / 1000}");
            }
            foreach (var (reason, where) in faults.OrderByDescending(row => row.Value.Count)) GD.Print($"OPENNV_SWEEP_FAULT {where.Count}\t{reason}\t{string.Join(' ', where.Take(4))}");
            GD.Print("OPENNV_SWEEP_END");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }
}
