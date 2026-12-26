using System.Runtime.InteropServices;

namespace OpenNV.Runtime.SharedContent;

/// <summary>A list kept outside its document. Type is the kind of number, with "x3" behind it where three of them make one element.</summary>
internal sealed record SharedArray(string File, long Offset, int Count, string Type);

/// <summary>Little-endian numbers written one list behind the other into a single file.</summary>
internal sealed class SharedArrays(string path, Stream file) : IDisposable
{
    private const int Alignment = 4;

    internal SharedArray Add<T>(ReadOnlySpan<T> numbers, int width = 1) where T : unmanaged
    {
        if (numbers.Length % width != 0) throw new ArgumentException($"{numbers.Length} numbers do not make elements of {width}.");
        while (file.Position % Alignment != 0) file.WriteByte(0);
        var offset = file.Position;
        file.Write(MemoryMarshal.AsBytes(numbers));
        return new(path, offset, numbers.Length / width, width == 1 ? NumberName<T>() : $"{NumberName<T>()}x{width}");
    }

    private static string NumberName<T>() => Type.GetTypeCode(typeof(T)) switch
    {
        TypeCode.Single => "float32",
        TypeCode.Int32 => "int32",
        TypeCode.UInt32 => "uint32",
        TypeCode.Int16 => "int16",
        TypeCode.UInt16 => "uint16",
        TypeCode.Byte => "uint8",
        _ => throw new NotSupportedException($"The export has no lists of {typeof(T).Name}."),
    };

    /// <summary>How many bytes one element of a list takes.</summary>
    internal static int ElementSize(string type)
    {
        var parts = type.Split('x');
        var number = parts[0] switch
        {
            "float32" or "int32" or "uint32" => 4,
            "int16" or "uint16" => 2,
            "uint8" => 1,
            _ => throw new InvalidDataException($"Unknown element type {type}."),
        };
        return parts.Length == 1 ? number : number * int.Parse(parts[1], System.Globalization.CultureInfo.InvariantCulture);
    }

    public void Dispose() => file.Dispose();
}
