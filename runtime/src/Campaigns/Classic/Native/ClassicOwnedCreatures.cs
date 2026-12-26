using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicCreatureBinding(string ArtBase, string SourceGame, string Skeleton, string Model,
    Dictionary<string, string> Animations, Dictionary<int, string> SourceAnimations,
    Dictionary<string, string>? SequenceNames = null, string[]? Parts = null, Dictionary<int, string[]>? Held = null, float Scale = 0, float WeaponScale = 1,
    ClassicCreatureSpeech? Speech = null, ClassicOwnOutfit? Ours = null, string[]? Without = null, string? Hide = null)
{
    private const string OwnPrefix = "own:";
    /// <summary>Whether the body is a model of ours, and under which name.</summary>
    internal bool IsOwn => Model.StartsWith(OwnPrefix, StringComparison.Ordinal);
    internal string OwnName => Model[OwnPrefix.Length..];
}
internal sealed record ClassicCreatureRecipe(string Schema, ClassicCreatureBinding[] Bindings)
{
    internal const string Path = "config/classic-creatures-v1.json";

    internal static ClassicCreatureRecipe Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<ClassicCreatureRecipe>(bytes) ?? throw new InvalidDataException("Classic creature recipe is absent.");
        if (recipe.Schema != "opennv-classic-owned-creatures/v1" || recipe.Bindings.Any(HasUnusedSequence) ||
            recipe.Bindings.DistinctBy(row => row.ArtBase.ToLowerInvariant()).Count() != recipe.Bindings.Length)
            throw new InvalidDataException("Classic creature bindings are unsupported or ambiguous.");
        return recipe;
    }

    /// <summary>The body for a picture. Its name ends with two letters for the pose.</summary>
    internal ClassicCreatureBinding? Binding(string picture) => Bindings.SingleOrDefault(row =>
        picture.Length == row.ArtBase.Length + 2 && picture.StartsWith(row.ArtBase, StringComparison.OrdinalIgnoreCase));

    private static bool HasUnusedSequence(ClassicCreatureBinding binding) => binding.SequenceNames?.Any(link =>
        !binding.Animations.ContainsKey(link.Key) || string.IsNullOrWhiteSpace(link.Value)) == true;
}

/// <summary>Recovered classic creature donors, read directly from the selected owned library.</summary>
internal sealed class ClassicOwnedCreatures
{
    private sealed record ModelSource(RuntimeLiveContentSource Library, byte[] Skeleton, byte[]? Model, byte[][] Parts,
        Dictionary<string, (FalloutNifFile File, FalloutNifControllerSequence Sequence)> Clips);
    private readonly ClassicCreatureRecipe _recipe = ClassicCreatureRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicCreatureRecipe.Path));
    private readonly Dictionary<(ClassicCreatureBinding Binding, int Weapon), ModelSource> _sources = [];

    internal static int SelectSequence(IReadOnlyList<string> names, string? expected, string path)
    {
        var match = -1;
        for (var i = 0; i < names.Count; i++)
        {
            if (expected is not null && !string.Equals(names[i], expected, StringComparison.OrdinalIgnoreCase)) continue;
            if (match >= 0) throw new InvalidDataException($"Ambiguous source animation {expected ?? "(unnamed)"} in {path}.");
            match = i;
        }
        if (match < 0) throw new InvalidDataException($"Missing source animation {expected ?? "(unnamed)"} in {path}.");
        return match;
    }

    internal ClassicCreatureBody? Create(string artPath, ClassicArtCache art, Fallout1NativeMapObject placed,
        ClassicBlockoutPolicy policy, Func<string, string, RuntimeLiveContentSource> resolve, Func<string, Node3D> own, Func<Fallout1NativeMapObject, int, string?> weaponOf, Func<string, Node3D?> ownWeapon, ClassicPersonBody? person = null)
    {
        var binding = _recipe.Binding(Path.GetFileNameWithoutExtension(artPath));
        if (binding is null) return null;
        // Somebody known by name has a body of their own, which moves like everyone else of the kind.
        if (person is not null) binding = binding with { Model = person.Model, Parts = person.Parts, Ours = person.Ours, Without = person.Without, Hide = person.Hide, Speech = person.Speech ?? binding.Speech };
        // A model of ours without an owned skeleton brings its own bones and motions.
        if (binding.IsOwn && binding.Skeleton.Length == 0)
        {
            var made = new ClassicCreatureBody();
            try
            {
                made.ConfigureOwn(binding, own(binding.OwnName), placed, art.Frame(artPath, placed.Rotation, placed.Frame).Frame, art.Frame($"art/critters/{binding.ArtBase}aa.frm", 1, 0), policy);
                return made;
            }
            catch
            {
                made.Free();
                throw;
            }
        }
        // A robot's weapon is part of it. Others hold the owned model of what the original gave them.
        var weapon = (int)((placed.Fid >> 12) & 0xf);
        var held = binding.Held?.GetValueOrDefault(weapon);
        if (held is null) weapon = 0;
        var sourceState = (int)((placed.Fid >> 16) & 0xff);
        if (sourceState >= 20) sourceState = 0;
        if (!binding.SourceAnimations.TryGetValue(sourceState, out var role))
            throw new NotSupportedException($"Creature {binding.ArtBase} action {sourceState} has no faithful 3D clip; original art retained.");
        if (!_sources.TryGetValue((binding, weapon), out var model))
        {
            var library = resolve(binding.IsOwn ? binding.Skeleton : binding.Model, binding.SourceGame);
            byte[] Read(string path) => library.TryRead(path, null, out var bytes, out _)
                ? bytes : throw new FileNotFoundException("Owned creature resource is absent: " + path);
            var clips = new Dictionary<string, (FalloutNifFile, FalloutNifControllerSequence)>();
            foreach (var (key, usual) in binding.Animations)
            {
                var path = held is not null && key is "idle" or "attack" && held is not null ? held[key == "idle" ? 0 : 1] : usual;
                var file = FalloutNifFile.Read(Read(path));
                var clipsInFile = file.Roots.Select(file.ReadObject).OfType<FalloutNifControllerSequence>().ToArray();
                var sequence = clipsInFile[SelectSequence(clipsInFile.Select(clip => clip.Name).ToArray(),
                    path == usual ? binding.SequenceNames?.GetValueOrDefault(key) : null, path)];
                if (!float.IsFinite(sequence.StartTime) || !float.IsFinite(sequence.StopTime) || sequence.StopTime < sequence.StartTime)
                    throw new InvalidDataException("Creature clip has no complete source duration: " + path);
                clips.Add(key, (file, sequence));
            }
            model = new(library, Read(binding.Skeleton), binding.IsOwn ? null : Read(binding.Model), (binding.Parts ?? []).Select(Read).ToArray(), clips);
            _sources.Add((binding, weapon), model);
        }
        var body = new ClassicCreatureBody();
        try
        {
            // Seen from the side it shows how long and how high it is, whichever way this one faces.
            var reference = art.Frame($"art/critters/{binding.ArtBase}aa.frm", 1, 0);
            var frame = art.Frame(artPath, placed.Rotation, placed.Frame).Frame;
            body.Configure(binding, model.Library, model.Skeleton, Dress, model.Clips,
                placed, role, frame, reference, policy, model.Parts, weapon == 0 ? null : weaponOf(placed, weapon), ownWeapon);
            return body;
        }
        catch
        {
            body.Free();
            throw;
        }

        Node3D Dress(RuntimeNativeNifSkeleton skeleton) => model.Model is { } owned
            ? NativeNifMeshBuilder.AddActorPart(owned, skeleton, contentSource: model.Library).Root
            : ClassicOwnSkin.Dress(own(binding.OwnName), skeleton);
    }
}
