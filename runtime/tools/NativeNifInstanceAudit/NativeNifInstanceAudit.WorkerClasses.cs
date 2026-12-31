using System.Collections;
using System.Reflection;
using Godot;
using OpenNV.Runtime.World.Cells;

public partial class NativeNifInstanceAudit
{
    // Godot's own table is read here so that a missing class is found every time, not only when two workers happen to collide.
    private static void ExerciseWorkerClasses()
    {
        NativeWorkerClasses.Prepare();
        var known = (IDictionary)(typeof(GodotObject).GetField("_nativeNames", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null) ??
            throw new InvalidDataException("Godot no longer keeps its class names where they were."));
        var scripts = typeof(NativeWorkerClasses).Assembly.GetTypes().Where(type => type.IsSubclassOf(typeof(GodotObject))).ToArray();
        var missing = scripts.Select(NativeWorkerClasses.GodotClass).Distinct().Where(type => !known.Contains(type)).Select(type => type.Name).Order().ToArray();
        if (missing.Length != 0) throw new InvalidDataException("Workers would be the first to bring these Godot classes: " + string.Join(", ", missing));
        GD.Print($"OPENNV_WORKER_CLASSES_PASS scripts={scripts.Length} godotClasses={known.Count}");
    }
}
