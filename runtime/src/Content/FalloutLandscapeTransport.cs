using System.Buffers.Binary;
using System.Text;

namespace OpenNV.Runtime.Content;

internal readonly record struct FalloutLandscapeOpacity(
    ushort VertexIndex,
    ushort Unknown,
    float Opacity);

internal sealed record FalloutLandscapeLayer(
    FalloutFormKey Texture,
    byte Quadrant,
    ushort LayerIndex,
    byte Unknown,
    bool UsesQuadrantDefault,
    IReadOnlyList<FalloutLandscapeOpacity> Opacities);

internal sealed record FalloutLandscapeTexture(
    FalloutFormKey? LandscapeTexture,
    string LandscapeTextureEditorId,
    FalloutFormKey? TextureSet,
    string TextureSetEditorId,
    string DiffusePath,
    string? NormalPath,
    FalloutLandscapePhysics? Physics = null);

internal readonly record struct FalloutLandscapePhysics(byte Material, byte Friction, byte Restitution)
{
    internal static FalloutLandscapePhysics Read(ReadOnlySpan<byte> data)
    {
        if (data.Length != 3) throw new InvalidDataException("LTEX HNAM must contain material, friction and restitution bytes.");
        if (data[0] > 31) throw new NotSupportedException($"LTEX Havok material {data[0]} is unbound.");
        return new(data[0], data[1], data[2]);
    }
}

internal sealed record FalloutLandscapeTransport(
    FalloutFormKey PersistentDestinationCell,
    FalloutFormKey ActiveCell,
    (int X, int Y) ActiveCoordinates,
    FalloutFormKey Worldspace,
    FalloutFormKey Landscape,
    uint Flags,
    float[] Heights,
    float[] Normals,
    byte[] Colors,
    IReadOnlyList<FalloutLandscapeLayer> BaseLayers,
    IReadOnlyList<FalloutLandscapeLayer> AlphaLayers,
    IReadOnlyDictionary<FalloutFormKey, FalloutLandscapeTexture> Textures);

internal static class FalloutLandscapeTransportResolver
{
    internal const int VertexSide = 33;
    internal const int QuadrantVertexSide = 17;
    internal const float VertexSpacingGameUnits = 128.0f;
    internal const float ExteriorCellSideGameUnits = 4096.0f;

    private const int VertexCount = VertexSide * VertexSide;
    private const int NormalComponentCount = 3;
    private const int HeightHeaderBytes = sizeof(float);
    private const int HeightTrailerBytes = 3;
    private const int HeightBytes = HeightHeaderBytes + VertexCount + HeightTrailerBytes;
    private const int NormalBytes = VertexCount * NormalComponentCount;
    private const int ColorBytes = VertexCount * NormalComponentCount;
    private const int LayerHeaderBytes = 8;
    private const int OpacityRowBytes = 8;
    private const int WorldChildrenGroupType = 1;
    private const uint VertexDataFlag = 0x0000_0001;
    private const float HeightScale = 8.0f;
    private const float NormalLengthEpsilon = 0.000001f;

    internal static FalloutLandscapeTransport? Resolve(
        FalloutPluginStack stack,
        FalloutDoorTransition transition,
        FalloutLandscapeTexture? defaultTexture = null)
    {
        var entry = transition.SourceDoor.Teleport ??
            throw new InvalidDataException("Native LAND entry door has no XTEL transform.");
        var coordinates = (
            X: (int)MathF.Floor(entry.Position[0] / ExteriorCellSideGameUnits),
            Y: (int)MathF.Floor(entry.Position[1] / ExteriorCellSideGameUnits));
        var cells = stack.EffectiveRecords("CELL").Where(record =>
            HasWorldspace(record, transition.DestinationWorldspace) &&
            ReadCoordinates(record) == coordinates).ToArray();
        if (cells.Length != 1)
            throw new InvalidDataException(
                $"Native LAND active grid {coordinates} in {transition.DestinationWorldspace} has " +
                $"{cells.Length} winning CELL records.");
        var cell = cells[0];
        var landscapes = stack.EffectiveRecords("LAND").Where(record =>
            FalloutCellSceneReader.ParentCell(record) == cell.FormKey &&
            HasWorldspace(record, transition.DestinationWorldspace)).ToArray();
        if (landscapes.Length != 1)
            throw new InvalidDataException(
                $"Native LAND active CELL {cell.FormKey} has {landscapes.Length} winning LAND records.");
        return ReadLandscape(
            stack,
            landscapes[0],
            transition.DestinationScene.Cell.FormKey,
            cell.FormKey,
            coordinates,
            transition.DestinationWorldspace, defaultTexture);
    }

    internal static FalloutLandscapeTransport? ResolveCell(FalloutPluginStack stack, FalloutCellDefinition cell, FalloutFormKey persistentCell,
        FalloutLandscapeTexture? defaultTexture = null)
    {
        if (LandOf(stack, cell.FormKey, cell.Worldspace, cell.Coordinates) is not { } land) return null;
        return ReadLandscape(stack, land, persistentCell, cell.FormKey,
            cell.Coordinates ?? throw new InvalidDataException("Landscape CELL has no grid coordinates."),
            cell.Worldspace ?? throw new InvalidDataException("Landscape CELL has no worldspace."), defaultTexture);
    }

    private static readonly HashSet<string> LandOnly = ["LAND"];

    /// <summary>
    /// The record that says what the ground of a cell is like. Streets, forts and other built-up places are laid on models and own none.
    /// A land that borrows its ground takes the parent's only where it has none itself.
    /// </summary>
    internal static FalloutPluginRecord? LandOf(FalloutPluginStack stack, FalloutFormKey cell, FalloutFormKey? world, (int X, int Y)? at)
    {
        var own = stack.EffectiveCellChildren(cell, LandOnly);
        if (own.Count > 1) throw new InvalidDataException($"Exterior CELL {cell} has {own.Count} LAND records.");
        if (own.Count == 1) return own[0];
        return LandParent(stack, world) is { } parent && at is { } place && FalloutExteriorGrid.CellAt(stack, parent, place) is { } lender
            ? stack.EffectiveCellChildren(lender, LandOnly).FirstOrDefault() : null;
    }

    /// <summary>Whether the land has a shape of its own. Colours and textures may be there without one, and then there is nothing to put them on.</summary>
    internal static bool HasShape(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> fields)
    {
        var data = RequiredSingle(fields, "DATA", record);
        if (data.Length != sizeof(uint)) throw Error(record, "DATA must contain one uint32 flag field");
        return (BinaryPrimitives.ReadUInt32LittleEndian(data.Span) & VertexDataFlag) != 0;
    }

    /// <summary>How high every point is, in game units.</summary>
    internal static float[] ReadHeights(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> fields) =>
        ReadHeights(RequiredSingle(fields, "VHGT", record), record);

    /// <summary>The upward direction of every point, three numbers each.</summary>
    internal static float[] ReadNormals(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> fields) =>
        ReadNormals(RequiredSingle(fields, "VNML", record), record);

    /// <summary>The colour of every point, three bytes each. White where the land does not say.</summary>
    internal static byte[] ReadColors(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> fields)
    {
        var rows = fields.Where(value => value.Signature == "VCLR").ToArray();
        if (rows.Length > 1) throw Error(record, $"contains {rows.Length} VCLR subrecords");
        return rows.Length == 0 ? Enumerable.Repeat(byte.MaxValue, ColorBytes).ToArray() : ReadColors(rows[0].Data, record);
    }

    private static FalloutLandscapeTransport? ReadLandscape(
        FalloutPluginStack stack,
        FalloutPluginRecord record,
        FalloutFormKey persistentDestinationCell,
        FalloutFormKey activeCell,
        (int X, int Y) coordinates,
        FalloutFormKey worldspace,
        FalloutLandscapeTexture? defaultTexture)
    {
        var source = record.ReadSubrecords().ToArray();
        var data = RequiredSingle(source, "DATA", record);
        if (data.Length != sizeof(uint))
            throw Error(record, "DATA must contain one uint32 flag field");
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
        var geometry = HasShape(record, source);
        if (!geometry && source.Any(field => field.Signature is "VHGT" or "VNML"))
            throw Error(record, "geometry-free DATA conflicts with authored vertex geometry");
        var heights = geometry ? ReadHeights(RequiredSingle(source, "VHGT", record), record) : [];
        var normals = geometry ? ReadNormals(RequiredSingle(source, "VNML", record), record) : [];
        var colors = geometry || source.Any(value => value.Signature == "VCLR") ? ReadColors(record, source) : [];
        var (baseLayers, alphaLayers) = ReadLayers(stack, record, source);
        // Colors and texture metadata may exist without height/normal geometry.
        // They do not authorize a fabricated surface or inherited height field.
        if (!geometry) return null;
        var textures = baseLayers.Concat(alphaLayers).Select(value => value.Texture)
            .Distinct()
            .ToDictionary(key => key, key => key.ObjectId == 0
                ? defaultTexture ?? ReadDefaultTexture(FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current ??
                    throw new InvalidOperationException("Default LAND texture has no owned installation.")))
                : ReadTexture(stack, key));
        return new FalloutLandscapeTransport(
            persistentDestinationCell,
            activeCell,
            coordinates,
            worldspace,
            record.FormKey,
            flags,
            heights,
            normals,
            colors,
            baseLayers,
            alphaLayers,
            textures);
    }

    /// <summary>What lies under everything in each quadrant, in their order, and what is painted over it, lowest first.</summary>
    internal static (FalloutLandscapeLayer[] Bases, FalloutLandscapeLayer[] Painted) ReadLayers(FalloutPluginStack stack, FalloutPluginRecord record,
        IReadOnlyList<FalloutPluginSubrecord> source)
    {
        var authoredBases = source.Where(value => value.Signature == "BTXT")
            .Select(value => ReadLayerHeader(record, value.Data, "BTXT", baseLayer: true))
            .ToArray();
        if (authoredBases.Select(value => value.Quadrant).Distinct().Count() != authoredBases.Length)
            throw Error(record, "duplicates a BTXT quadrant");
        var baseByQuadrant = authoredBases.ToDictionary(value => value.Quadrant);
        // An omitted (or null) BTXT selects the installation's Landscape defaults.
        // It does not remove the quadrant's geometry or its authored alpha layers.
        for (byte quadrant = 0; quadrant < 4; quadrant++)
            baseByQuadrant.TryAdd(quadrant, new(new(record.Plugin.Name, 0), quadrant, 0, 0, true, []));
        var baseLayers = baseByQuadrant.Values.OrderBy(value => value.Quadrant).ToArray();
        // A few shipped layers name something that is no ground texture at all; those fall back like an empty name.
        bool Paints(FalloutFormKey key) => key.ObjectId == 0 || stack.TryGetEffective(key, out var named) && named.Signature == "LTEX";
        for (var index = 0; index < baseLayers.Length; index++)
            if (!Paints(baseLayers[index].Texture))
                baseLayers[index] = baseByQuadrant[baseLayers[index].Quadrant] = baseLayers[index] with { Texture = new(record.Plugin.Name, 0), UsesQuadrantDefault = true };
        var alphaLayers = new List<FalloutLandscapeLayer>();
        FalloutLandscapeLayer? pending = null;
        foreach (var subrecord in source)
        {
            if (subrecord.Signature == "ATXT")
            {
                if (pending is not null)
                    throw Error(record, "ATXT is missing its VTXT rows");
                pending = ReadLayerHeader(record, subrecord.Data, "ATXT", baseLayer: false);
            }
            else if (subrecord.Signature == "VTXT")
            {
                if (pending is null)
                    throw Error(record, "VTXT has no preceding ATXT");
                if (!Paints(pending.Texture)) pending = pending with { Texture = new(record.Plugin.Name, 0) };
                var effectiveTexture = pending.Texture.ObjectId == 0
                    ? baseByQuadrant[pending.Quadrant].Texture
                    : pending.Texture;
                alphaLayers.Add(pending with
                {
                    Texture = effectiveTexture,
                    UsesQuadrantDefault = pending.Texture.ObjectId == 0,
                    Opacities = ReadOpacities(record, subrecord.Data),
                });
                pending = null;
            }
        }
        if (pending is not null)
            throw Error(record, "ATXT is missing its VTXT rows");
        if (alphaLayers.Select(value => (value.Quadrant, value.LayerIndex)).Distinct().Count() !=
            alphaLayers.Count)
            throw Error(record, "duplicates an ATXT quadrant/layer index");
        return (baseLayers, [.. alphaLayers.OrderBy(value => value.Quadrant).ThenBy(value => value.LayerIndex)]);
    }

    /// <summary>The land whose ground this one borrows, if it says so.</summary>
    private static FalloutFormKey? LandParent(FalloutPluginStack stack, FalloutFormKey? worldspace)
    {
        if (worldspace is null) return null;
        var world = stack.GetEffective(worldspace.Value);
        if (world.Signature != "WRLD") throw new InvalidDataException("LAND world owner is not WRLD.");
        var fields = world.ReadSubrecords().ToArray();
        var parents = fields.Where(field => field.Signature == "WNAM").ToArray();
        var flags = fields.Where(field => field.Signature == "PNAM").ToArray();
        if (parents.Length > 1 || parents.Length == 1 && parents[0].Data.Length != 4 ||
            flags.Length > 1 || flags.Length == 1 && flags[0].Data.Length != 2)
            throw new InvalidDataException("WRLD LAND parent has malformed WNAM/PNAM.");
        if (parents.Length == 0 || flags.Length == 0 || (BinaryPrimitives.ReadUInt16LittleEndian(flags[0].Data.Span) & 1) == 0) return null;
        var parent = world.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(parents[0].Data.Span));
        if (parent is not null && stack.GetEffective(parent.Value).Signature != "WRLD")
            throw new InvalidDataException("WRLD LAND parent is not WRLD.");
        return parent;
    }

    private static FalloutLandscapeLayer ReadLayerHeader(
        FalloutPluginRecord record,
        ReadOnlyMemory<byte> data,
        string signature,
        bool baseLayer)
    {
        if (data.Length != LayerHeaderBytes)
            throw Error(record, $"{signature} must contain {LayerHeaderBytes} bytes");
        var rawTexture = BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
        var quadrant = data.Span[sizeof(uint)];
        if (quadrant > 3)
            throw Error(record, $"{signature} has invalid quadrant {quadrant}");
        return new FalloutLandscapeLayer(
            rawTexture == 0
                ? new FalloutFormKey(record.Plugin.Name, 0)
                : record.Plugin.AdjustFormId(rawTexture),
            quadrant,
            BinaryPrimitives.ReadUInt16LittleEndian(data.Span[(sizeof(uint) + 2)..]),
            data.Span[sizeof(uint) + 1],
            UsesQuadrantDefault: baseLayer && rawTexture == 0,
            []);
    }

    internal static FalloutLandscapeTexture ReadDefaultTexture(FalloutInstallationSettings settings)
    {
        static string Path(string value)
        {
            var path = value.Replace('/', '\\').TrimStart('\\');
            if (path.Length == 0) throw new InvalidDataException("Default LAND texture path is empty.");
            if (path.StartsWith("textures\\", StringComparison.OrdinalIgnoreCase)) return NormalizeTexturePath(path);
            return NormalizeTexturePath(path.StartsWith("landscape\\", StringComparison.OrdinalIgnoreCase) ? path : "landscape\\" + path);
        }
        return new(null, string.Empty, null, string.Empty,
            Path(settings.Require("Landscape", "SDefaultLandDiffuseTexture")),
            Path(settings.Require("Landscape", "SDefaultLandNormalTexture")),
            // The initialized default LAND texture owns these physical bytes
            // independently of its installation-selected visual paths.
            Physics: new(2, 30, 30));
    }

    private static IReadOnlyList<FalloutLandscapeOpacity> ReadOpacities(
        FalloutPluginRecord record,
        ReadOnlyMemory<byte> data)
    {
        if (data.Length % OpacityRowBytes != 0)
            throw Error(record, $"VTXT must contain {OpacityRowBytes}-byte rows");
        var result = new List<FalloutLandscapeOpacity>();
        var indices = new HashSet<ushort>();
        for (var offset = 0; offset < data.Length; offset += OpacityRowBytes)
        {
            var vertex = BinaryPrimitives.ReadUInt16LittleEndian(data.Span[offset..]);
            var unknown = BinaryPrimitives.ReadUInt16LittleEndian(data.Span[(offset + sizeof(ushort))..]);
            var opacity = BinaryPrimitives.ReadSingleLittleEndian(data.Span[(offset + sizeof(uint))..]);
            if (vertex >= QuadrantVertexSide * QuadrantVertexSide ||
                !indices.Add(vertex) || !float.IsFinite(opacity) || opacity < 0.0f || opacity > 1.0f)
                throw Error(record, "VTXT contains an invalid vertex opacity row");
            result.Add(new FalloutLandscapeOpacity(vertex, unknown, opacity));
        }
        return result;
    }

    private static float[] ReadHeights(ReadOnlyMemory<byte> data, FalloutPluginRecord record)
    {
        if (data.Length != HeightBytes)
            throw Error(record, $"VHGT must contain {HeightBytes} bytes");
        var result = new float[VertexCount];
        var initial = BinaryPrimitives.ReadSingleLittleEndian(data.Span) * HeightScale;
        if (!float.IsFinite(initial))
            throw Error(record, "VHGT has a non-finite initial height");
        for (var y = 0; y < VertexSide; ++y)
        {
            for (var x = 0; x < VertexSide; ++x)
            {
                var index = y * VertexSide + x;
                var delta = unchecked((sbyte)data.Span[HeightHeaderBytes + index]) * HeightScale;
                result[index] = x > 0
                    ? result[index - 1] + delta
                    : y > 0
                        ? result[index - VertexSide] + delta
                        : initial + delta;
            }
        }
        return result;
    }

    private static float[] ReadNormals(ReadOnlyMemory<byte> data, FalloutPluginRecord record)
    {
        if (data.Length != NormalBytes)
            throw Error(record, $"VNML must contain {NormalBytes} bytes");
        var result = new float[NormalBytes];
        for (var index = 0; index < VertexCount; ++index)
        {
            var offset = index * NormalComponentCount;
            var x = unchecked((sbyte)data.Span[offset]);
            var y = unchecked((sbyte)data.Span[offset + 1]);
            var z = unchecked((sbyte)data.Span[offset + 2]);
            var length = MathF.Sqrt(x * x + y * y + z * z);
            if (length <= NormalLengthEpsilon)
                throw Error(record, $"VNML vertex {index} has a zero normal");
            result[offset] = x / length;
            result[offset + 1] = y / length;
            result[offset + 2] = z / length;
        }
        return result;
    }

    private static byte[] ReadColors(ReadOnlyMemory<byte> data, FalloutPluginRecord record)
    {
        if (data.Length != ColorBytes)
            throw Error(record, $"VCLR must contain {ColorBytes} bytes");
        return data.ToArray();
    }

    internal static FalloutLandscapeTexture ReadTexture(FalloutPluginStack stack, FalloutFormKey key)
    {
        var ltex = stack.GetEffective(key);
        if (ltex.Signature != "LTEX")
            throw Error(ltex, $"resolved LAND texture {key} is not LTEX");
        var ltexRows = ltex.ReadSubrecords().ToArray();
        var textureSetBytes = RequiredSingle(ltexRows, "TNAM", ltex);
        if (textureSetBytes.Length != sizeof(uint))
            throw Error(ltex, "TNAM must contain one FormID");
        var textureSetKey = ltex.Plugin.AdjustOptionalFormId(
            BinaryPrimitives.ReadUInt32LittleEndian(textureSetBytes.Span)) ??
            throw Error(ltex, "TNAM has a null texture set");
        var txst = stack.GetEffective(textureSetKey);
        if (txst.Signature != "TXST")
            throw Error(txst, $"resolved LAND texture set {textureSetKey} is not TXST");
        var txstRows = txst.ReadSubrecords().ToArray();
        var physics = ltexRows.Where(row => row.Signature == "HNAM").ToArray();
        return new FalloutLandscapeTexture(
            key,
            ReadOptionalText(ltexRows, "EDID", ltex),
            textureSetKey,
            ReadOptionalText(txstRows, "EDID", txst),
            NormalizeTexturePath(ReadRequiredText(txstRows, "TX00", txst)),
            ReadOptionalPath(txstRows, "TX01", txst),
            physics.Length == 0 ? null : FalloutLandscapePhysics.Read(physics.Single().Data.Span));
    }

    private static bool HasWorldspace(FalloutPluginRecord record, FalloutFormKey worldspace)
    {
        var group = record.Groups.LastOrDefault(value => value.Type == WorldChildrenGroupType);
        return group.Type == WorldChildrenGroupType &&
            record.Plugin.AdjustFormId(group.LabelAsUInt32) == worldspace;
    }

    private static (int X, int Y)? ReadCoordinates(FalloutPluginRecord record)
    {
        var rows = record.ReadSubrecords().Where(value => value.Signature == "XCLC").ToArray();
        if (rows.Length == 0)
            return null;
        if (rows.Length != 1 || rows[0].Data.Length < sizeof(int) * 2)
            throw Error(record, "XCLC must contain at least two int32 coordinates");
        return (
            BinaryPrimitives.ReadInt32LittleEndian(rows[0].Data.Span),
            BinaryPrimitives.ReadInt32LittleEndian(rows[0].Data.Span[sizeof(int)..]));
    }

    private static ReadOnlyMemory<byte> RequiredSingle(
        IReadOnlyList<FalloutPluginSubrecord> source,
        string signature,
        FalloutPluginRecord record)
    {
        var rows = source.Where(value => value.Signature == signature).ToArray();
        if (rows.Length != 1)
            throw Error(record, $"must contain exactly one {signature}; found {rows.Length}");
        return rows[0].Data;
    }

    private static string ReadRequiredText(
        IReadOnlyList<FalloutPluginSubrecord> source,
        string signature,
        FalloutPluginRecord record)
    {
        var value = ReadText(RequiredSingle(source, signature, record), record, signature);
        return value.Length == 0 ? throw Error(record, $"{signature} is empty") : value;
    }

    private static string ReadOptionalText(
        IReadOnlyList<FalloutPluginSubrecord> source,
        string signature,
        FalloutPluginRecord record)
    {
        var rows = source.Where(value => value.Signature == signature).ToArray();
        if (rows.Length > 1)
            throw Error(record, $"contains {rows.Length} {signature} subrecords");
        return rows.Length == 0 ? string.Empty : ReadText(rows[0].Data, record, signature);
    }

    private static string? ReadOptionalPath(
        IReadOnlyList<FalloutPluginSubrecord> source,
        string signature,
        FalloutPluginRecord record)
    {
        var value = ReadOptionalText(source, signature, record);
        return value.Length == 0 ? null : NormalizeTexturePath(value);
    }

    private static string ReadText(
        ReadOnlyMemory<byte> data,
        FalloutPluginRecord record,
        string signature)
    {
        var terminator = data.Span.IndexOf((byte)0);
        if (terminator != data.Length - 1 ||
            data.Span[..terminator].IndexOfAnyInRange((byte)0x80, byte.MaxValue) >= 0)
            throw Error(record, $"{signature} must be null-terminated ASCII");
        return Encoding.ASCII.GetString(data.Span[..terminator]);
    }

    private static string NormalizeTexturePath(string source)
    {
        var path = source.Replace('/', '\\').TrimStart('\\');
        return path.StartsWith("textures\\", StringComparison.OrdinalIgnoreCase)
            ? path.ToLowerInvariant()
            : $"textures\\{path.ToLowerInvariant()}";
    }

    private static InvalidDataException Error(FalloutPluginRecord record, string detail) =>
        new($"Native {record.Signature} {record.FormKey} {detail}.");
}
