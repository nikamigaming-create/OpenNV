namespace OpenNV.Runtime.Content;

internal sealed partial class FalloutNumericIniSettings
{
    // Native consumers must distinguish missing/type-invalid settings from
    // NVSE's numeric failure result, which is also a valid Float32 value.
    internal double Read(string name)
    {
        var value = Require(name);
        return value.Number ?? throw new InvalidDataException($"INI setting {value.Declaration.Name} is not numeric.");
    }

    internal float Float(string name)
    {
        var value = Require(name);
        if (value.Declaration.Kind != 'f')
            throw new InvalidDataException($"INI setting {value.Declaration.Name} is not a Float32.");
        return (float)(value.Number ?? throw new InvalidDataException($"INI setting {value.Declaration.Name} has no numeric payload."));
    }

    internal bool Boolean(string name)
    {
        var value = Require(name);
        if (value.Declaration.Kind != 'b' || value.Number is not (0 or 1))
            throw new InvalidDataException($"INI setting {value.Declaration.Name} is not a Boolean.");
        return value.Number == 1;
    }

    private FalloutIniValue Require(string name) => Resolve(name) ??
        throw new NotSupportedException($"Owned numeric INI setting is unbound: {name}.");

    private FalloutIniValue? Resolve(string name) =>
        Find(FalloutIniCollection.Prefs, name) ?? Find(FalloutIniCollection.Main, name) ??
        (IncludeRenderer ? Find(FalloutIniCollection.Renderer, name) : null);
}
