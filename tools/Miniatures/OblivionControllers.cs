internal sealed partial class Scenery
{
    internal static void TestControllerBlocks()
    {
        // XYZ rotation, with one linear key on X, then no position or scale keys.
        using var data = new MemoryStream();
        using var output = new BinaryWriter(data);
        foreach (uint v in new uint[] { 1, 4, 1, 1, 0, 0, 0, 0, 0, 0, 3 }) output.Write(v);
        output.Write("abc"u8);
        output.Write(3);
        output.Write(0x12345678);
        data.Position = 0;
        using var input = new BinaryReader(data);
        if (!ReadControllerBlock(input, "NiTransformData") || !ReadControllerBlock(input, "NiStringPalette") ||
            ReadControllerBlock(input, "Unknown") || input.ReadInt32() != 0x12345678)
            throw new InvalidDataException("Oblivion controller lost block alignment");
        data.Position = data.Length - 2;
        try { ReadControllerBlock(input, "NiTransformInterpolator"); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Accepted truncated controller");
    }

    // Oblivion 10.2 and 20.0.0.x files have no block length table. Walk the controller
    // records so that later, independent mesh blocks can be read in their bind pose.
    internal static bool ReadControllerBlock(BinaryReader input, string type)
    {
        void Skip(long bytes)
        {
            var stream = input.BaseStream;
            if (bytes < 0 || bytes > stream.Length - stream.Position) throw new InvalidDataException($"Truncated {type}");
            stream.Position += bytes;
        }
        void Group(int components, bool rotation = false)
        {
            uint count = input.ReadUInt32();
            if (count == 0) return;
            uint kind = input.ReadUInt32();
            if (rotation && kind == 4)
            {
                for (int axis = 0; axis < 3; ++axis) Group(1);
                return;
            }
            int extra = kind switch
            {
                1 or 5 => 0,
                2 => rotation ? 0 : 2 * components,
                3 => 3,
                _ => throw new InvalidDataException($"Unsupported interpolation {kind}")
            };
            Skip((long)count * (1 + components + extra) * sizeof(float));
        }
        switch (type)
        {
            case "NiControllerManager":
                Skip(27); // NiTimeController and cumulative flag
                Skip(input.ReadUInt32() * 4L + 4);
                break;
            case "NiMultiTargetTransformController":
                Skip(26);
                Skip(input.ReadUInt16() * 4L);
                break;
            case "NiTransformController": Skip(30); break;
            case "NiPathInterpolator": Skip(24); break;
            case "NiTransformInterpolator": Skip(36); break;
            case "NiControllerSequence":
                Text(input);
                int count = input.ReadInt32();
                if (count < 0) throw new InvalidDataException("Negative sequence block count");
                // Two links, priority, string palette link and five string offsets per block.
                Skip(4 + count * 33L + 28);
                Text(input);
                Skip(4);
                break;
            case "NiStringPalette":
                uint bytes = input.ReadUInt32();
                Skip(bytes);
                if (input.ReadUInt32() != bytes) throw new InvalidDataException("String palette length mismatch");
                break;
            case "NiDefaultAVObjectPalette":
                Skip(4);
                for (uint n = input.ReadUInt32(); n > 0; --n) { Text(input); Skip(4); }
                break;
            case "NiTransformData":
                Group(4, true);
                Group(3);
                Group(1);
                break;
            case "NiPosData": Group(3); break;
            case "NiFloatData": Group(1); break;
            default: return false;
        }
        return true;
    }
}
