using System.Collections.Concurrent;
using System.Runtime.CompilerServices;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicGestureClip(FalloutNifFile File, FalloutNifControllerSequence Sequence)
{
    internal double Seconds => Sequence.StopTime - Sequence.StartTime;
}

/// <summary>The gestures of one owned library. They are read away from the frame, and nobody waits for one that is not there yet.</summary>
internal sealed class ClassicGestureLibrary(RuntimeLiveContentSource source)
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, ClassicGestureLibrary> Libraries = [];
    private static readonly Lazy<ClassicMannerRecipe> OwnRecipe = new(ReadRecipe);

    private readonly ConcurrentDictionary<string, ClassicGestureClip?> _clips = new(StringComparer.Ordinal);

    internal static ClassicGestureLibrary Of(RuntimeLiveContentSource source) => Libraries.GetValue(source, key => new(key));
    internal static ClassicMannerRecipe Recipe => OwnRecipe.Value;

    private static ClassicMannerRecipe ReadRecipe()
    {
        var recipe = JsonSerializer.Deserialize<ClassicMannerRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-manners-v1.json"))
            ?? throw new InvalidDataException("The recipe of conversation manners is absent.");
        recipe.Validate();
        return recipe;
    }

    /// <summary>Starts to read the clips a conversation may need, in this order.</summary>
    internal void Prepare(string[] names)
    {
        if (names.All(_clips.ContainsKey)) return;
        var folder = Recipe.Folder;
        _ = Task.Run(() =>
        {
            foreach (var name in names) _ = _clips.GetOrAdd(name, key => Read(folder + key + ".kf"));
        });
    }

    internal ClassicGestureClip? Ready(string name) => _clips.GetValueOrDefault(name);

    private ClassicGestureClip? Read(string path)
    {
        try
        {
            if (!source.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("The clip is absent.");
            var file = FalloutNifFile.Read(bytes);
            var sequence = file.ReadControllerSequence(file.Roots.Single());
            file.RequireNoActiveAnimationNotes(sequence);
            return sequence.StopTime > sequence.StartTime ? new(file, sequence) : throw new InvalidDataException("The clip has no length.");
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            // One gesture fewer is no reason to stop a conversation, but it is said.
            GD.PushWarning($"OPENNV_CLASSIC_GESTURE_UNBOUND clip={path} reason={error.Message}");
            return null;
        }
    }
}
