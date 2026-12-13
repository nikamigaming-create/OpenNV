namespace OpenNV.Runtime.Compatibility.NativePlugins;

// Keyboard scan codes, eight mouse buttons and two wheel directions.
// Diagnostic state stays independent of the player's live input.
internal sealed class NvseInputState
{
    internal const int Count = 266;
    private const byte Raw = 1, Game = 2, Inserted = 4, Hold = 8, Tap = 16, BlockUser = 32, BlockScript = 64;
    private readonly byte[] _keys = new byte[Count];

    internal bool Sample(int code, bool down)
    {
        if ((uint)code >= Count) throw new ArgumentOutOfRangeException(nameof(code));
        var controls = _keys[code] & (Hold | Tap | BlockUser | BlockScript);
        var scripted = (controls & BlockScript) == 0 && (controls & (Hold | Tap)) != 0;
        var pressed = scripted || down && (controls & BlockUser) == 0;
        if (scripted) controls &= ~Tap;
        _keys[code] = (byte)(controls | (down ? Raw : 0) | (pressed ? Game : 0) | (scripted ? Inserted : 0));
        return pressed;
    }

    internal void Write(BinaryWriter writer) => writer.Write(_keys);

    internal void ReadControls(BinaryReader reader)
    {
        var keys = reader.ReadBytes(Count);
        if (keys.Length != Count || reader.BaseStream.Position != reader.BaseStream.Length)
            throw new InvalidDataException("Invalid NVSE input extent.");
        for (var i = 0; i < Count; ++i)
            if ((keys[i] & 128) != 0 || ((keys[i] ^ _keys[i]) & (Raw | Game | Inserted)) != 0)
                throw new InvalidDataException("Native plugin changed host-owned input observations.");
        keys.CopyTo(_keys, 0);
    }
}
