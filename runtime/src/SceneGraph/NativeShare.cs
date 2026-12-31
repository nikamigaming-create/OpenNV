using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// For what more than one thread hands to the engine. While only C# has an object the engine keeps a loose link to it, and a firm one as soon as
/// anything else has it too. It changes from one to the other without a lock, so when two threads bring that about at the same moment the link is
/// let go twice, and the engine crashes some time later. A place in the engine's own table, given while a single thread knows the object, keeps
/// the link firm. The table goes when the game ends, and with it whatever is still in there.
/// </summary>
internal static class NativeShare
{
    private static readonly Godot.Collections.Dictionary<ulong, RefCounted> Shared = [];
    private static readonly Lock Gate = new();

    /// <summary>For good, or until <see cref="TakeBack"/>.</summary>
    internal static T Share<T>(T made) where T : RefCounted
    {
        lock (Gate) Shared[made.GetInstanceId()] = made;
        return made;
    }

    /// <summary>Whether nobody has a shared object any more but C#.</summary>
    internal static bool IsUnused(RefCounted shared) => shared.GetReferenceCount() <= 2;

    /// <summary>Gives up its place in the table, on the main thread, where whoever has kept the object for itself is too.</summary>
    /// <param name="over">Whether nobody in C# needs it any more either.</param>
    internal static void TakeBack(RefCounted shared, bool over = false) => RenderingServer.CallOnRenderThread(Callable.From(() =>
    {
        lock (Gate) Shared.Remove(shared.GetInstanceId());
        if (over) shared.Dispose();
    }));
}
