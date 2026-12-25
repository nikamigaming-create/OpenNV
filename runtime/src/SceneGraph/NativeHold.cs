using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// Keeps something just made for the engine alive until it has been handed over. Godot's C# layer passes only an address to the engine and lets
/// go of the object itself while the call still runs. Should memory be tidied at that moment the object is taken apart on another thread, and the
/// engine crashes some time later. Once the engine holds on to the object as well, the danger is over.
/// </summary>
internal static class NativeHold
{
    // By the time this many more have been made on the same thread, the first of them has long been handed over.
    private const int Most = 64;

    [ThreadStatic] private static object?[]? _recent;
    [ThreadStatic] private static int _next;

    /// <summary>For objects, and for the short lists that go into a question to the engine.</summary>
    internal static T Keep<T>(T made) where T : class
    {
        (_recent ??= new object?[Most])[_next++ % Most] = made;
        return made;
    }
}
