using System.Security.Cryptography;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

// References that scripts put into the running world. Each is an ordinary reference from then on: it has a script of its own,
// can be named by other scripts, killed, looted, disabled and deleted, and is kept by a save.
internal sealed partial class FalloutReferenceWorld
{
    private readonly SortedDictionary<uint, FalloutPlacedAtRuntime> _placedAtRuntime = [];
    private readonly Dictionary<FalloutFormKey, FalloutCellScene> _placedScenes = [];
    private const int MostPlacedAtOnce = 64;

    /// <summary>
    /// PlaceAtMe: the form, how many of it, how far away in game units and on which side (0 before, 1 behind, 2 left, 3 right).
    /// The last one placed is what the script gets.
    /// </summary>
    internal FalloutScriptFunction PlaceAtMe(Func<FalloutFormKey> caller, Func<FalloutReferencePlacement?> player, Func<float> unitsToMetres)
    {
        var blast = TransientExplosions.Function(caller);
        return FalloutScriptFunction.Typed([FalloutScriptArgumentKind.Value, FalloutScriptArgumentKind.OptionalNumber, FalloutScriptArgumentKind.OptionalNumber, FalloutScriptArgumentKind.OptionalNumber], arguments =>
        {
            if (arguments.Count is < 1 or > 4) throw new InvalidDataException("PlaceAtMe requires a base and up to three placement arguments.");
            var basis = arguments[0].Value.FormKey(records);
            if (records.GetEffective(basis).Signature == "EXPL") return blast.InvokeValue(arguments);
            double Number(int index, double other) => arguments.Count > index ? arguments[index].Number : other;
            var from = SpatialPlacement(caller(), player(), unitsToMetres());
            var last = 0u;
            for (var index = 0; index < Math.Clamp((int)Number(1, 1), 1, MostPlacedAtOnce); index++) last = Place(basis, Beside(from, index, (float)Number(2, 0), (int)Number(3, 0)));
            return FalloutScriptValue.Form(last);
        });
    }

    /// <summary>The spot the player's crosshair rests on, no further than so many game units; nothing when that is open sky.</summary>
    internal Func<float, FalloutReferencePlacement?>? Reticle { get; set; }

    /// <summary>PlaceAtReticle: the form, how many, their condition and how far one may point. Answers whether there was anything to point at.</summary>
    internal FalloutScriptFunction PlaceAtReticle() => FalloutScriptFunction.Typed(
        [FalloutScriptArgumentKind.Value, FalloutScriptArgumentKind.OptionalNumber, FalloutScriptArgumentKind.OptionalNumber, FalloutScriptArgumentKind.OptionalNumber], arguments =>
        {
            var basis = arguments[0].Value.FormKey(records);
            var count = arguments.Count > 1 ? arguments[1].Number : 1;
            var reach = arguments.Count > 3 ? arguments[3].Number : 20000;
            if (records.GetEffective(basis).Signature == "EXPL") throw new NotSupportedException("An explosion at the crosshair has no owner.");
            if (!double.IsFinite(count) || !(reach > 0 && reach <= 1_000_000)) throw new InvalidDataException("PlaceAtReticle has an invalid count or reach.");
            if ((Reticle ?? throw new NotSupportedException("PlaceAtReticle has nobody aiming."))((float)reach) is not { } spot) return 0d;
            for (var index = 0; index < Math.Clamp((int)count, 1, MostPlacedAtOnce); index++) _ = Place(basis, Beside(spot, index, 0, 0));
            return 1d;
        });

    // Several at once do not stand in one another.
    internal static FalloutReferencePlacement Beside(FalloutReferencePlacement from, int index, float distance, int side)
    {
        if (!float.IsFinite(distance) || side is < 0 or > 3) throw new InvalidDataException("PlaceAtMe has an invalid distance or direction.");
        var heading = from.RotationRadians[2] + side switch { 1 => MathF.PI, 2 => -MathF.PI / 2, 3 => MathF.PI / 2, _ => 0 };
        float x = from.Position[0] + MathF.Sin(heading) * distance, y = from.Position[1] + MathF.Cos(heading) * distance;
        if (index > 0)
        {
            var ring = (index - 1) / 6 + 1;
            var turn = index * MathF.Tau / 6 + ring * .5f;
            x += MathF.Sin(turn) * 72 * ring;
            y += MathF.Cos(turn) * 72 * ring;
        }
        return new(from.Cell, [x, y, from.Position[2]], [0, 0, from.RotationRadians[2]]);
    }

    /// <summary>Puts one of a form into the world and returns its runtime identity. It stands there from the next frame on.</summary>
    internal uint Place(FalloutFormKey basis, FalloutReferencePlacement at, int? difficulty = null)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        at.Validate();
        uint id;
        // Drawn at random, so that two playthroughs in one session never mean different things by the same number.
        do id = FalloutPlacedAtRuntime.First | (uint)RandomNumberGenerator.GetInt32(1, 0x7fffff); while (records.HasPlaced(id));
        var placed = new FalloutPlacedAtRuntime(id, basis, at.Cell, at.Position, at.RotationRadians, difficulty);
        var key = records.AddPlaced(placed);
        _placedAtRuntime.Add(id, placed);
        var instance = Get(key);
        FalloutReferencePlacement stands;
        // Where nobody can walk, as in the air, it stands exactly where it was put.
        try
        {
            stands = ProjectMovedActor(instance, at);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            stands = at;
        }
        SetPlacement(key, stands);
        return id;
    }

    internal IReadOnlyList<FalloutPlacedAtRuntime> CapturePlacedAtRuntime() => [.. _placedAtRuntime.Values];

    internal void RestorePlacedAtRuntime(IReadOnlyList<FalloutPlacedAtRuntime>? saved)
    {
        if (_placedAtRuntime.Count != 0 || _instances.Count != 0) throw new InvalidOperationException("Placed references must be restored before anything else.");
        foreach (var placed in saved ?? [])
        {
            records.AddPlaced(placed);
            _placedAtRuntime.Add(placed.Id, placed);
        }
    }

    // The scene of a placed reference holds that one alone; the cell it was put in never declared it.
    private FalloutCellScene PlacedScene(FalloutReferenceInstance instance)
    {
        if (_placedScenes.TryGetValue(instance.Reference, out var scene)) return scene;
        _placedScenes.Add(instance.Reference, scene = FalloutCellSceneReader.Read(records, instance.Cell, [records.GetEffective(instance.Reference)]));
        _placementSourceReferences.TryAdd(instance.Reference, scene.References[0]);
        return scene;
    }
}
