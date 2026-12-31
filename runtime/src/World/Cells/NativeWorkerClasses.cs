using Godot;

namespace OpenNV.Runtime.World.Cells;

// Godot looks up which of its own classes a script class stands on in a table that it fills as it goes and does not guard.
// Two workers that each bring a new one spoil the table, and from then on no script class can be made (godotengine/godot#126658).
// Godot knows a script class by the file that bears its name, so each needs a file of its own.
internal static class NativeWorkerClasses
{
    /// <summary>One script class for each Godot class that ours stand on.</summary>
    internal static IEnumerable<Type> OnePerGodotClass() => typeof(NativeWorkerClasses).Assembly.GetTypes()
        .Where(type => type.IsSubclassOf(typeof(GodotObject)) && type.IsDefined(typeof(ScriptPathAttribute), false))
        .DistinctBy(GodotClass);

    /// <summary>The Godot class that a script class stands on.</summary>
    internal static Type GodotClass(Type script)
    {
        var type = script;
        while (type.Assembly != typeof(GodotObject).Assembly) type = type.BaseType!;
        return type;
    }

    /// <summary>Has Godot look up all of them on the game's own thread. To be done before the first worker makes anything.</summary>
    internal static void Prepare()
    {
        foreach (var type in OnePerGodotClass())
            _ = ResourceLoader.Load<Script>(((ScriptPathAttribute)Attribute.GetCustomAttribute(type, typeof(ScriptPathAttribute), false)!).Path);
    }
}
