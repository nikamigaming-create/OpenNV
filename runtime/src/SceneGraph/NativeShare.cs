using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// For what more than one thread hands to the engine. While only C# has an object the engine keeps a loose link to it, and a firm one as soon as
/// anything else has it too. It changes from one to the other without a lock, so when two threads bring that about at the same moment the link is
/// let go twice, and the engine crashes some time later. One more reference, taken while a single thread knows the object, keeps the link firm.
/// </summary>
internal static class NativeShare
{
    /// <summary>For good, or until <see cref="TakeBack"/>.</summary>
    internal static T Share<T>(T made) where T : RefCounted
    {
        NativeHold.Keep(made).Reference();
        return made;
    }

    /// <summary>Whether nobody has a shared object any more but C#.</summary>
    internal static bool IsUnused(RefCounted shared) => shared.GetReferenceCount() <= 2;

    /// <summary>Gives up the extra reference, on the main thread, where whoever has kept the object for itself is too.</summary>
    internal static void TakeBack(RefCounted shared) =>
        RenderingServer.CallOnRenderThread(Callable.From(() => { shared.Unreference(); }));
}
