using System.IO.MemoryMappedFiles;
using System.Text;

namespace OpenNV.Runtime.Diagnostics;

/// <summary>
/// One page of text shared between a running game and a tool beside it: the newest state replaces the one before. The writer makes the number
/// odd while it writes, so a reader never takes half of one state and half of another. It is for watching, not a complete record of events.
/// </summary>
internal sealed class LiveStatePage : IDisposable
{
    private const int Capacity = 65536, Head = 12;
    private readonly MemoryMappedFile _mapping;
    private readonly MemoryMappedViewAccessor _view;
    private long _number;

    internal LiveStatePage(string channel)
    {
        if (!OperatingSystem.IsWindows()) throw new PlatformNotSupportedException("The live state page uses Windows shared memory.");
        if (channel.Length is < 1 or > 100 || channel.Any(letter => !char.IsAsciiLetterOrDigit(letter) && letter is not ('-' or '_' or '.'))) throw new ArgumentException("Invalid live state channel.");
        _mapping = MemoryMappedFile.CreateOrOpen("Local\\OpenNV.LiveState." + channel, Capacity, MemoryMappedFileAccess.ReadWrite);
        _view = _mapping.CreateViewAccessor(0, Capacity);
        _number = _view.ReadInt64(0) & ~1L;
    }

    internal void Write(string text)
    {
        var bytes = Encoding.UTF8.GetBytes(text);
        var length = Math.Min(bytes.Length, Capacity - Head);
        _view.Write(0, ++_number);
        Thread.MemoryBarrier();
        _view.Write(8, length);
        _view.WriteArray(Head, bytes, 0, length);
        Thread.MemoryBarrier();
        _view.Write(0, ++_number);
    }

    /// <summary>The newest state with its number, or nothing while there is none or it is being written.</summary>
    internal (long Number, string Text)? Read()
    {
        for (var attempt = 0; attempt < 8; attempt++)
        {
            var number = _view.ReadInt64(0);
            if (number == 0) return null;
            if ((number & 1) != 0)
            {
                Thread.Yield();
                continue;
            }
            Thread.MemoryBarrier();
            var length = _view.ReadInt32(8);
            if (length is < 0 or > Capacity - Head) continue;
            var bytes = new byte[length];
            _view.ReadArray(Head, bytes, 0, length);
            Thread.MemoryBarrier();
            if (_view.ReadInt64(0) == number) return (number, Encoding.UTF8.GetString(bytes));
        }
        return null;
    }

    public void Dispose()
    {
        _view.Dispose();
        _mapping.Dispose();
    }
}
