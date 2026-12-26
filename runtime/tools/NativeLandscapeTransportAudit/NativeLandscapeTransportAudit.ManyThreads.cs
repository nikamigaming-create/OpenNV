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

    // Copies of one wall, made and freed on all threads at once, with the shape they share or without it until the game's thread adds it.
    private async Task RunCopiesAsync(bool bodiless, int count)
    {
        using var shape = new BoxShape3D();
        var wall = new StaticBody3D();
        var solid = new CollisionShape3D { Shape = bodiless ? null : shape };
        wall.AddChild(solid);
        var made = new System.Collections.Concurrent.ConcurrentQueue<Node>();
        var threads = Task.WhenAll(Enumerable.Range(0, Threads).Select(_ => Task.Factory.StartNew(() =>
        {
            for (var turn = 0; turn < count; turn++)
            {
                var copy = wall.Duplicate();
                if (turn % 2 == 0) copy.Free(); else made.Enqueue(copy);
            }
        }, TaskCreationOptions.LongRunning)));
        while (!threads.IsCompleted || !made.IsEmpty)
        {
            for (var taken = 0; taken < 2000 && made.TryDequeue(out var copy); taken++)
            {
                if (bodiless) copy.GetChild<CollisionShape3D>(0).Shape = shape;
                copy.Free();
            }
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        await threads;
        wall.Free();
        GD.Print($"OPENNV_COPIES_PASS bodiless={bodiless} made={count * Threads}");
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
