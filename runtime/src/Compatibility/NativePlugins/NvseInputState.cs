namespace OpenNV.Runtime.Compatibility.NativePlugins;

// Keyboard scan codes, eight mouse buttons and two wheel directions.
// Gameplay and isolated diagnostics own separate instances of this state.
internal sealed class NvseInputState
{
    internal const int Count = 266;
    private const byte Raw = 1, Game = 2, Inserted = 4, Hold = 8, Tap = 16, BlockUser = 32, BlockScript = 64;
    private readonly byte[] _keys = new byte[Count];

    internal void ClearObservations()
    {
        for (var i = 0; i < Count; ++i) _keys[i] &= Hold | Tap | BlockUser | BlockScript;
    }

    internal bool IsPressed(uint code, uint flags = 0)
    {
        if (code >= Count) return false;
        var state = _keys[code];
        if (flags == 0) flags = 1;
        return ((flags & 8) == 0 || (state & BlockUser) == 0) &&
            ((flags & 16) == 0 || (state & BlockScript) == 0) &&
            ((flags & 1) != 0 && (state & Game) != 0 ||
             (flags & 2) != 0 && (state & Raw) != 0 ||
             (flags & 4) != 0 && (state & Inserted) != 0);
    }

    internal bool IsDisabled(uint code) => code < Count && (_keys[code] & (BlockUser | BlockScript)) != 0;

    // Key 255 means unbound. Wheel directions are not mouse buttons.
    internal int Pressed(bool mouse, uint? ordinal, uint flags = 0)
    {
        var count = 0;
        var end = mouse ? 264 : 255;
        for (var code = mouse ? 256 : 0; code < end; ++code)
        {
            if (!IsPressed((uint)code, flags)) continue;
            if (ordinal == count) return code;
            ++count;
        }
        return ordinal is null ? count : -1;
    }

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
