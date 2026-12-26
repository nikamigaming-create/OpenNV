using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.SceneGraph;

/// <summary>
/// What many threads at once do to the engine. They put one texture on their materials and take it off again, all at the same moment, or send
/// surfaces to the card while memory is tidied without pause. Without <see cref="NativeShare"/> and <see cref="NativeSurfaces"/> the engine
/// loses count of who has what and comes down; the runs called plain and left-out are there to show that it does.
/// </summary>
public partial class NativeLandscapeTransportAudit
{
    private const int Threads = 8;

    private async Task RunManyThreadsAsync(string[] args)
    {
        if (args is [_, "left-out" or "given", _]) { await RunSurfacesAsync(args[1] == "given", int.Parse(args[2])); return; }
        if (args is [_, "solid" or "bodiless", _]) { await RunCopiesAsync(args[1] == "bodiless", int.Parse(args[2])); return; }
        if (args is not [_, "plain" or "shared", var turns]) throw new ArgumentException("Expected plain or shared, and how many turns.");
        var shared = args[1] == "shared"; var count = int.Parse(turns);
        var texture = Upload(shared); if (shared) NativeShare.Share(texture);
        using var together = new Barrier(Threads);
        var threads = Task.WhenAll(Enumerable.Range(0, Threads).Select(_ => Task.Factory.StartNew(PutOnAndOff, TaskCreationOptions.LongRunning)));
        while (!threads.IsCompleted) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await threads;
        if (shared) NativeShare.TakeBack(texture); else texture.Dispose();
        GD.Print($"OPENNV_MANY_THREADS_PASS shared={shared} turns={count}");

        void PutOnAndOff()
        {
            using var material = new StandardMaterial3D();
            for (var turn = 0; turn < count; turn++)
            {
                together.SignalAndWait(); material.AlbedoTexture = texture;
                together.SignalAndWait(); material.AlbedoTexture = null;
                if (turn % 16 == 0) Upload(shared).Dispose();
                if (turn % 256 == 0) CheckLinks();
            }
        }
    }

    // What happens to walls while a country goes by: threads copy them, the game's thread stands the copies in the world and takes them out
    // again, and a model goes, shape and all, while copies of it are still about. The copies share its shape, or get it from the game's thread.
    private async Task RunCopiesAsync(bool bodiless, int count)
    {
        var made = 0;
        for (var model = 0; model < count; model++)
        {
            var shape = new ConcavePolygonShape3D();
            shape.SetFaces([Vector3.Zero, Vector3.Right, Vector3.Up, Vector3.Right, new(1, 1, 0), Vector3.Up]);
            var wall = new StaticBody3D();
            for (var piece = 0; piece < 6; piece++) wall.AddChild(new CollisionShape3D { Shape = bodiless ? null : shape });
            var waiting = new System.Collections.Concurrent.ConcurrentQueue<Node>(); var standing = new List<Node>();
            var threads = Task.WhenAll(Enumerable.Range(0, Threads).Select(_ => Task.Factory.StartNew(() =>
            {
                for (var turn = 0; turn < 100; turn++)
                {
                    var copy = wall.Duplicate();
                    if (turn % 4 == 0) copy.Free(); else waiting.Enqueue(copy);
                }
            }, TaskCreationOptions.LongRunning)));
            while (!threads.IsCompleted || !waiting.IsEmpty)
            {
                while (waiting.TryDequeue(out var copy))
                {
                    if (bodiless) foreach (var solid in copy.GetChildren().OfType<CollisionShape3D>()) solid.Shape = shape;
                    if (++made % 3 != 0) { AddChild(copy); standing.Add(copy); } else copy.Free();
                }
                if (standing.Count > 200) { foreach (var copy in standing) copy.Free(); standing.Clear(); }
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            }
            await threads;
            wall.Free(); shape.Dispose();
            foreach (var copy in standing) copy.Free();
        }
        GD.Print($"OPENNV_COPIES_PASS bodiless={bodiless} models={count} made={made}");
    }

    // Surfaces sent to the card with whatever is left out of the call left to the engine's C# layer, or given by us. Far more threads than
    // processors have some of them stopped midway.
    private async Task RunSurfacesAsync(bool given, int count)
    {
        var made = 0; var ending = false;
        var tidying = Task.Factory.StartNew(() => { while (!Volatile.Read(ref ending)) GC.Collect(0, GCCollectionMode.Forced, true); }, TaskCreationOptions.LongRunning);
        var threads = Task.WhenAll(Enumerable.Range(0, Threads * 12).Select(thread => Task.Factory.StartNew(() =>
        {
            using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max); arrays[(int)Mesh.ArrayType.Vertex] = new Vector3[300];
            for (var turn = 0; turn < count; turn++)
            {
                using var mesh = new ArrayMesh();
                if (given) mesh.AddTriangles(arrays); else mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
                if (mesh.GetSurfaceCount() != 1) throw new InvalidDataException("A surface was lost.");
                Interlocked.Increment(ref made);
            }
        }, TaskCreationOptions.LongRunning)));
        while (!threads.IsCompleted) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Volatile.Write(ref ending, true); await tidying; await threads;
        GD.Print($"OPENNV_SURFACES_PASS given={given} made={made}");
    }

    // A link that is let go twice is also given out twice, and then two that were just made are one and the same.
    private static void CheckLinks()
    {
        var things = Enumerable.Range(0, 64).Select(_ => new object()).ToArray();
        var links = Array.ConvertAll(things, thing => GCHandle.Alloc(thing, GCHandleType.Weak));
        for (var at = 0; at < links.Length; at++)
            if (!ReferenceEquals(links[at].Target, things[at])) throw new InvalidDataException("A link leads to something else: it was let go twice.");
        foreach (var link in links) link.Free();
    }

    private static ImageTexture Upload(bool shared)
    {
        var image = Image.CreateEmpty(8, 8, false, Image.Format.Rgba8);
        if (!shared) { using (image) return NativeHold.Keep(ImageTexture.CreateFromImage(image)); }
        using var passing = new PassingPicture(image);
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }
}
