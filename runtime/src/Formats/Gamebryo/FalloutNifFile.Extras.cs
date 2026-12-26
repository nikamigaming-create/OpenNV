namespace OpenNV.Runtime.Formats.Gamebryo;

internal sealed record FalloutNifCamera(FalloutNifBlock Block, string Name, FalloutNifTransform Transform, uint Flags,
    float Left, float Right, float Top, float Bottom, float Near, float Far, bool Orthographic, float[] ViewPort, float LodAdjust, int Scene) : FalloutNifObject(Block);

internal sealed record FalloutNifBinaryExtraData(FalloutNifBlock Block, string Name, int Bytes) : FalloutNifObject(Block);

internal sealed record FalloutNifWaterShaderProperty(FalloutNifBlock Block, string Name, int[] ExtraData, int Controller,
    ushort Smooth, uint ShaderType, uint ShaderFlags, uint ShaderFlags2, float EnvironmentMapScale) : FalloutNifObject(Block);

/// <summary>An upright box that only notices what enters it.</summary>
internal sealed record FalloutNifAabbPhantom(FalloutNifBlock Block, FalloutNifCollisionFilter Filter, FalloutNifVector4 Least, FalloutNifVector4 Most) : FalloutNifObject(Block);

/// <summary>Triangle strips used as a solid. Unlike every other Havok shape its points are in model units.</summary>
internal sealed record FalloutNifStripsShape(FalloutNifBlock Block, uint Material, float Radius, FalloutNifVector4 Scale, int[] Strips) : FalloutNifObject(Block);

/// <summary>Particles joined into one ribbon.</summary>
internal sealed record FalloutNifParticleStrip(ushort MaximumPoints, float StartCap, float EndCap, bool DepthFirst);

internal sealed partial class FalloutNifFile
{
    private FalloutNifCamera ReadCamera(FalloutNifBlock block, ref NifCursor cursor)
    {
        var av = ReadAvObject(ref cursor, block.TypeName);
        _ = cursor.ReadUInt16("camera flags");
        var lens = new float[6];
        for (var index = 0; index < lens.Length; index++) lens[index] = cursor.ReadFiniteSingle("camera frustum");
        var orthographic = cursor.ReadBoolean("camera orthographic");
        var port = new float[4];
        for (var index = 0; index < port.Length; index++) port[index] = cursor.ReadFiniteSingle("camera view port");
        var lod = cursor.ReadFiniteSingle("camera LOD adjust");
        var scene = ReadReference(ref cursor, "camera scene");
        _ = cursor.ReadUInt32("camera screen polygons");
        _ = cursor.ReadUInt32("camera screen textures");
        return new(block, av.Name, av.Transform, av.Flags, lens[0], lens[1], lens[2], lens[3], lens[4], lens[5], orthographic, port, lod, scene);
    }

    private FalloutNifBinaryExtraData ReadBinaryExtraData(FalloutNifBlock block, ref NifCursor cursor)
    {
        var name = ReadStringReference(ref cursor, "binary extra-data name");
        var bytes = cursor.ReadCount32("binary extra-data size", MaximumTableEntries);
        cursor.Skip(bytes, "binary extra data");
        return new(block, name, bytes);
    }

    private FalloutNifWaterShaderProperty ReadWaterShaderProperty(FalloutNifBlock block, ref NifCursor cursor)
    {
        var net = ReadObjectNet(ref cursor, block.TypeName);
        return new(block, net.Name, net.ExtraData, net.Controller, cursor.ReadUInt16("water smooth flags"), cursor.ReadUInt32("water shader type"),
            cursor.ReadUInt32("water shader flags"), cursor.ReadUInt32("water shader flags 2"), cursor.ReadFiniteSingle("water environment scale"));
    }

    private FalloutNifAabbPhantom ReadAabbPhantom(FalloutNifBlock block, ref NifCursor cursor)
    {
        _ = ReadReference(ref cursor, "box phantom shape");
        var filter = ReadCollisionFilter(ref cursor, "box phantom filter");
        cursor.Skip(4 + 4 + 12 + 8, "box phantom world fields");
        return new(block, filter, ReadVector4(ref cursor, "box phantom least"), ReadVector4(ref cursor, "box phantom most"));
    }

    private FalloutNifStripsShape ReadStripsShape(FalloutNifBlock block, ref NifCursor cursor)
    {
        var material = cursor.ReadUInt32("strips material");
        var radius = cursor.ReadFiniteSingle("strips radius");
        cursor.Skip(20, "strips unused bytes");
        _ = cursor.ReadUInt32("strips grow by");
        var scale = ReadVector4(ref cursor, "strips scale");
        var strips = ReadReferences(ref cursor, "strips data");
        var filters = cursor.ReadCount32("strips filter count", MaximumTableEntries);
        cursor.Skip(checked(filters * 4), "strips filters");
        return new(block, material, radius, scale, strips);
    }
}
