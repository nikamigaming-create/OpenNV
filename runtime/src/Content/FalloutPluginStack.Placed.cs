using System.Buffers.Binary;
using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

/// <summary>What a script put into the world while it was running: which form, and the cell and pose it was put at.</summary>
internal sealed record FalloutPlacedAtRuntime(uint Id, FalloutFormKey Base, FalloutFormKey Cell, float[] Position, float[] RotationRadians, int? Difficulty = null)
{
    internal const uint First = 0xff800000;

    internal void Validate()
    {
        if (Id < First || Position is not { Length: 3 } || RotationRadians is not { Length: 3 } || Position.Concat(RotationRadians).Any(value => !float.IsFinite(value)))
            throw new InvalidDataException("A reference placed at runtime has no valid identity or pose.");
    }
}

// The records of references that were placed at runtime. They read exactly like the placed references of a plugin, so that
// whoever works with a reference (scripts, combat, inventory, saves, models) works with these as well. Nothing is ever written
// to a file: the plugin they belong to exists in memory alone.
internal sealed partial class FalloutPluginStack
{
    internal const string PlacedOwner = "(placed)";
    private readonly ConcurrentDictionary<uint, (FalloutPlacedAtRuntime Source, FalloutPluginRecord Record)> _placed = [];
    private FalloutPlugin? _placedPlugin;
    private FalloutPlugin PlacedPlugin => _placedPlugin ??= FalloutPlugin.InMemory(PlacedOwner, [.. _plugins.Select(context => context.Plugin.Name)]);

    // Pieces of walkable ground a script has shut. Every map of the ground reads this, so a door blown shut stops everybody.
    private readonly ConcurrentDictionary<string, bool> _closedNavigation = new(StringComparer.OrdinalIgnoreCase);
    // Asked for every step of every way. Whether a table like this one is empty takes all its locks; a mark does not.
    private volatile bool _anyNavigationClosed;
    internal bool NavigationClosed(string mesh) => _anyNavigationClosed && _closedNavigation.ContainsKey(mesh);
    internal void CloseNavigation(FalloutFormKey mesh, bool closed)
    {
        if (closed)
        {
            _closedNavigation[mesh.ToString()] = true;
            _anyNavigationClosed = true;
        }
        else _closedNavigation.TryRemove(mesh.ToString(), out _);
    }

    internal bool HasPlaced(uint runtimeFormId) => _placed.ContainsKey(runtimeFormId);
    internal static bool IsPlaced(FalloutFormKey key) => key.OwnerPlugin == PlacedOwner;

    /// <summary>Makes the record of a reference. The same one may be handed in again, as when a save is read.</summary>
    internal FalloutFormKey AddPlaced(FalloutPlacedAtRuntime placed)
    {
        placed.Validate();
        if (_plugins.Count > 255) throw new NotSupportedException("Runtime reference namespace FF is occupied by a loaded plugin.");
        var basis = GetEffective(placed.Base);
        if (GetEffective(placed.Cell).Signature != "CELL") throw new InvalidDataException("A reference was placed outside every cell.");
        var signature = basis.Signature switch { "NPC_" => "ACHR", "CREA" => "ACRE", "PROJ" => "PGRE", _ => "REFR" };
        var data = new byte[6 + 4 + 6 + 24 + (placed.Difficulty is null ? 0 : 10)];
        "NAME"u8.CopyTo(data);
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(4), 4);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(6), RuntimeFormId(placed.Base));
        "DATA"u8.CopyTo(data.AsSpan(10));
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(14), 24);
        for (var axis = 0; axis < 3; axis++)
        {
            BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(16 + axis * 4), placed.Position[axis]);
            BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(28 + axis * 4), placed.RotationRadians[axis]);
        }
        // How hard a levelled actor is, which its placed record would say.
        if (placed.Difficulty is { } difficulty)
        {
            "XLCM"u8.CopyTo(data.AsSpan(40));
            BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(44), 4);
            BinaryPrimitives.WriteInt32LittleEndian(data.AsSpan(46), difficulty);
        }
        var groups = new List<FalloutPluginGroup>();
        if (FalloutCellSceneReader.ParentWorldspace(GetEffective(placed.Cell)) is { } world) groups.Add(new(Label(world), 1));
        groups.Add(new(Label(placed.Cell), 6));
        var record = new FalloutPluginRecord(PlacedPlugin, signature, placed.Id, 0, 15, 0, 0, data.Length, groups) { Made = data };
        var held = _placed.GetOrAdd(placed.Id, (placed, record));
        var source = held.Source;
        if (source.Base != placed.Base || source.Cell != placed.Cell || !source.Position.SequenceEqual(placed.Position)) throw new InvalidDataException($"Runtime reference {placed.Id:x8} already stands for something else.");
        return new(PlacedOwner, placed.Id & FalloutFormKey.ObjectIdMask);
        byte[] Label(FalloutFormKey key)
        {
            var label = new byte[4];
            BinaryPrimitives.WriteUInt32LittleEndian(label, RuntimeFormId(key));
            return label;
        }
    }

    internal FalloutPlacedAtRuntime Placed(FalloutFormKey key) => IsPlaced(key) && _placed.TryGetValue(0xff000000 | key.ObjectId, out var held) ? held.Source : throw new KeyNotFoundException($"Nothing was placed as {key}.");
    private bool TryPlaced(FalloutFormKey key, out FalloutPluginRecord record)
    {
        var known = _placed.TryGetValue(0xff000000 | key.ObjectId, out var held);
        record = held.Record;
        return known;
    }
}
