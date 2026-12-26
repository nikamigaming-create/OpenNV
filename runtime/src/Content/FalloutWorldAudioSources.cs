using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>One sound a stretch of country lists: in which weather it is heard and how readily.</summary>
internal sealed record FalloutRegionSound(FalloutFormKey Sound, uint Weather, float ChancePercent)
{
    internal const float Always = 1000;
}

/// <summary>What a region adds to the ear: its sounds, its now-and-then music and its battle music.</summary>
internal sealed record FalloutRegionAudio(FalloutFormKey Region, byte Priority, bool Overrides, IReadOnlyList<FalloutRegionSound> Sounds,
    FalloutFormKey? Incidental, IReadOnlyList<FalloutFormKey> Battle)
{
    private const uint SoundKind = 7;

    internal static FalloutRegionAudio Read(FalloutPluginRecord record)
    {
        if (record.Signature != "REGN") throw new InvalidDataException("Region audio requires REGN.");
        // One shipped list of New Vegas names two sounds of a file that is not there. They are not heard; the others are.
        FalloutFormKey? Form(ReadOnlySpan<byte> data)
        {
            try { return record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data)); }
            catch (FalloutPluginFormatException) { return null; }
        }
        var mine = false;
        byte priority = 0;
        var overrides = false;
        FalloutFormKey? incidental = null;
        var sounds = new List<FalloutRegionSound>();
        var battle = new List<FalloutFormKey>();
        foreach (var field in record.ReadSubrecords())
        {
            var data = field.Data.Span;
            if (field.Signature == "RDAT")
            {
                if (data.Length != 8) throw new InvalidDataException("Region data header requires eight bytes.");
                if (mine = BinaryPrimitives.ReadUInt32LittleEndian(data) == SoundKind)
                {
                    overrides = (data[4] & 1) != 0;
                    priority = data[5];
                }
                continue;
            }
            if (!mine) continue;
            if (field.Signature == "RDSI" && data.Length == 4) incidental = Form(data);
            else if (field.Signature == "RDSB" && data.Length == 4)
            {
                if (Form(data) is { } set) battle.Add(set);
            }
            else if (field.Signature == "RDSD")
            {
                if (data.Length % 12 != 0) throw new InvalidDataException("Region sound list has an invalid extent.");
                // The chance is a percentage in ten-thousandths; a sound that never stops is written as a thousand percent.
                for (var at = 0; at < data.Length; at += 12)
                    if (Form(data[at..]) is { } sound)
                        sounds.Add(new(sound, BinaryPrimitives.ReadUInt32LittleEndian(data[(at + 4)..]), BinaryPrimitives.ReadUInt32LittleEndian(data[(at + 8)..]) / 10000f));
            }
        }
        return new(record.FormKey, priority, overrides, sounds.AsReadOnly(), incidental, battle.AsReadOnly());
    }

    /// <summary>What is heard where several regions lie over each other: all of them, unless one that weighs more is marked to stand alone.</summary>
    internal static IReadOnlyList<FalloutRegionAudio> Heard(IEnumerable<FalloutRegionAudio> regions)
    {
        var result = new List<FalloutRegionAudio>();
        foreach (var region in regions.OrderByDescending(region => region.Priority))
        {
            result.Add(region);
            if (region.Overrides) break;
        }
        return result.AsReadOnly();
    }
}

/// <summary>A room's own sound: what always hums in it at which time of day, and the region whose sounds are heard in it.</summary>
internal sealed record FalloutAcousticSpace(FalloutFormKey Form, IReadOnlyList<FalloutFormKey?> Loops, FalloutFormKey? Region)
{
    internal static FalloutAcousticSpace Read(FalloutPluginRecord record)
    {
        if (record.Signature != "ASPC") throw new InvalidDataException("Acoustic space requires ASPC.");
        FalloutFormKey? Form(FalloutPluginSubrecord field) => field.Data.Length == 4
            ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) : throw new InvalidDataException("Acoustic space link requires four bytes.");
        var fields = record.ReadSubrecords().ToArray();
        return new(record.FormKey, fields.Where(field => field.Signature == "SNAM").Select(Form).ToArray(),
            fields.Where(field => field.Signature == "RDAT").Select(Form).FirstOrDefault());
    }

    /// <summary>What hums at an hour. Fallout 3 names one loop; New Vegas names dawn, day, dusk and night, and a room without a dusk of its own keeps its first.</summary>
    internal FalloutFormKey? Loop(FalloutClimateLighting climate, float hour)
    {
        if (Loops.Count == 0) return null;
        var slot = hour < climate.SunriseStart || hour >= climate.SunsetEnd ? 3 : hour < climate.SunriseEnd ? 0 : hour < climate.SunsetStart ? 1 : 2;
        return (slot < Loops.Count ? Loops[slot] : null) ?? Loops[0];
    }

    /// <summary>Whether the clock lets a sound be heard. Its hours are written in 256ths of a day and may run over midnight.</summary>
    internal static bool AtThisHour(FalloutSoundRecord sound, float hour)
    {
        if (sound.StartTime == sound.StopTime) return true;
        float start = sound.StartTime * 24 / 256f, stop = sound.StopTime * 24 / 256f;
        return start < stop ? hour >= start && hour < stop : hour >= start || hour < stop;
    }
}

internal enum FalloutMediaSetKind { Battle, Location, Dungeon, Incidental }

/// <summary>New Vegas' way to name music: loops for a fight, layers of a place by day and by night, or a stinger now and then.</summary>
internal sealed record FalloutMediaSet(FalloutFormKey Form, FalloutMediaSetKind Kind, IReadOnlyList<string?> Files, IReadOnlyList<float> GainsDb,
    IReadOnlyList<float> ReachPercent, IReadOnlyList<float> Times, FalloutFormKey? First, FalloutFormKey? Last)
{
    private static readonly string[] FileFields = ["NAM2", "NAM3", "NAM4", "NAM5", "NAM6", "NAM7"], GainFields = ["NAM8", "NAM9", "NAM0", "ANAM", "BNAM", "CNAM"],
        ReachFields = ["JNAM", "KNAM", "LNAM", "MNAM", "NNAM", "ONAM"], TimeFields = ["DNAM", "ENAM", "FNAM", "GNAM"];

    internal static FalloutMediaSet Read(FalloutPluginRecord record)
    {
        if (record.Signature != "MSET") throw new InvalidDataException("Music set requires MSET.");
        var fields = record.ReadSubrecords().GroupBy(field => field.Signature).ToDictionary(group => group.Key, group => group.First().Data);
        float Number(string name, float missing)
        {
            if (!fields.TryGetValue(name, out var data) || data.Length != 4) return missing;
            var value = BinaryPrimitives.ReadSingleLittleEndian(data.Span);
            return float.IsFinite(value) ? value : throw new InvalidDataException("Music set number is not finite.");
        }
        FalloutFormKey? Form(string name) => fields.TryGetValue(name, out var data) && data.Length == 4
            ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span)) : null;
        var kind = fields.TryGetValue("NAM1", out var type) && type.Length == 4 ? BinaryPrimitives.ReadInt32LittleEndian(type.Span) : -1;
        if (kind is < 0 or > 3) throw new NotSupportedException($"Music set {record.FormKey} has no known kind.");
        return new(record.FormKey, (FalloutMediaSetKind)kind,
            [.. FileFields.Select(name => fields.TryGetValue(name, out var data) && data.Length > 1 ? FalloutWorldMusic.Path(FalloutDialogueTopic.Text(data.Span)) : null)],
            [.. GainFields.Select(name => Number(name, 0))], [.. ReachFields.Select(name => Number(name, 100))], [.. TimeFields.Select(name => Number(name, 0))],
            Form("HNAM"), Form("INAM"));
    }

    /// <summary>Which layer of a place plays at a share of the way from its middle to its rim.</summary>
    internal int Layer(bool day, float share, float? second, float? third)
    {
        var from = day ? 0 : 3;
        if (Files[from + 2] is not null && share * 100 <= (third is { } inner ? 100 - inner * 100 : ReachPercent[from + 2])) return from + 2;
        if (Files[from + 1] is not null && share * 100 <= (second is { } middle ? 100 - middle * 100 : ReachPercent[from + 1])) return from + 1;
        return from;
    }
}

/// <summary>Which music sets a place draws from, by how its people see the player.</summary>
internal sealed record FalloutMediaLocation(FalloutFormKey Form, IReadOnlyList<FalloutFormKey> Neutral, IReadOnlyList<FalloutFormKey> Ally,
    IReadOnlyList<FalloutFormKey> Friend, IReadOnlyList<FalloutFormKey> Enemy, IReadOnlyList<FalloutFormKey> Place, IReadOnlyList<FalloutFormKey> Battle,
    FalloutFormKey? Faction, float DayStart, float NightStart)
{
    internal static FalloutMediaLocation Read(FalloutPluginRecord record)
    {
        if (record.Signature != "ALOC") throw new InvalidDataException("Music location requires ALOC.");
        var fields = record.ReadSubrecords().ToArray();
        IReadOnlyList<FalloutFormKey> Forms(string name) => [.. fields.Where(field => field.Signature == name && field.Data.Length == 4)
            .Select(field => record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span))).OfType<FalloutFormKey>()];
        float Hour(string name, float missing) => fields.Where(field => field.Signature == name && field.Data.Length == 4)
            .Select(field => (float?)(field.Data.Span[0] * 24 / 256f)).FirstOrDefault() ?? missing;
        return new(record.FormKey, Forms("HNAM"), Forms("ZNAM"), Forms("XNAM"), Forms("YNAM"), Forms("LNAM"), Forms("GNAM"),
            Forms("RNAM") is [var faction, ..] ? faction : null, Hour("NAM5", 6), Hour("NAM6", 24));
    }

    internal bool Day(float hour) => DayStart < NightStart ? hour >= DayStart && hour < NightStart : hour >= DayStart || hour < NightStart;

    /// <summary>What plays here for somebody its faction sees as neutral 0, enemy 1, ally 2 or friend 3. A place without lists by standing has one for all.</summary>
    internal IReadOnlyList<FalloutFormKey> For(uint? standing) =>
        standing switch { 1 => Enemy, 2 => Ally, 3 => Friend, 0 => Neutral, _ => [] } is { Count: > 0 } mine ? mine : Place.Count != 0 ? Place : Neutral;
}

/// <summary>A spot from which a place's music reaches out.</summary>
internal sealed record FalloutMusicMarker(FalloutFormKey Reference, FalloutFormKey? World, FalloutFormKey Location, float X, float Y, float Z,
    float Radius, float? SecondLayer, float? ThirdLayer)
{
    internal static FalloutMusicMarker? Read(FalloutPluginRecord record)
    {
        var fields = record.ReadSubrecords().ToArray();
        if (!fields.Any(field => field.Signature == "MMRK")) return null;
        ReadOnlyMemory<byte> Field(string name) => fields.FirstOrDefault(field => field.Signature == name).Data;
        float Number(string name) => Field(name) is { Length: 4 } data ? BinaryPrimitives.ReadSingleLittleEndian(data.Span) : 0;
        if (Field("CNAM") is not { Length: 4 } link || record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(link.Span)) is not { } location) return null;
        var at = Field("DATA");
        var radius = Number("XRDS");
        if (at.Length != 24 || !float.IsFinite(radius) || radius <= 0) return null;
        var own = Field("BNAM") is not { Length: 4 } flags || (flags.Span[0] & 1) == 0;
        return new(record.FormKey, FalloutCellSceneReader.ParentWorldspace(record), location, BinaryPrimitives.ReadSingleLittleEndian(at.Span),
            BinaryPrimitives.ReadSingleLittleEndian(at.Span[4..]), BinaryPrimitives.ReadSingleLittleEndian(at.Span[8..]), radius,
            own ? Number("MNAM") : null, own ? Number("NNAM") : null);
    }

    /// <summary>How far from its middle (0) to its rim (1) somebody stands.</summary>
    internal float Share(float x, float y, float z) => MathF.Sqrt((x - X) * (x - X) + (y - Y) * (y - Y) + (z - Z) * (z - Z)) / Radius;
}

internal sealed record FalloutMusicMarkerIndex(IReadOnlyDictionary<FalloutFormKey, FalloutMusicMarker[]> ByWorld) : IFalloutSourceIndex
{
    internal static FalloutMusicMarkerIndex Read(FalloutPluginStack records, CancellationToken cancellation)
    {
        // A game that names no music locations has no marker for them either.
        if (!records.EffectiveRecords("ALOC").Any()) return new(new Dictionary<FalloutFormKey, FalloutMusicMarker[]>());
        var found = new List<FalloutMusicMarker>();
        foreach (var record in records.EffectiveRecords("REFR"))
        {
            cancellation.ThrowIfCancellationRequested();
            if (FalloutMusicMarker.Read(record) is { World: not null } marker) found.Add(marker);
        }
        return new(found.GroupBy(marker => marker.World!.Value).ToDictionary(group => group.Key, group => group.ToArray()));
    }
}

/// <summary>Fallout 3's way to name music: a kind of music for a room or a land, each a folder of pieces or one piece.</summary>
internal static class FalloutWorldMusic
{
    private const int Explore = 9, Battle = 10, Death = 11;

    internal static string? Path(string text)
    {
        var path = text.Replace('\\', '/');
        if (string.IsNullOrWhiteSpace(path)) return null;
        if (path.StartsWith('/') || path.Contains(':') || path.Split('/').Any(part => part is "." or "..")) throw new InvalidDataException("Music filename leaves the owned namespace.");
        return path.StartsWith("music/", StringComparison.OrdinalIgnoreCase) ? path : "music/" + path;
    }

    private static FalloutFormKey? Link(FalloutPluginRecord record, string name) => record.ReadSubrecords().FirstOrDefault(field => field.Signature == name).Data is { Length: 4 } data
        ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span)) : null;

    private static FalloutFormKey? Usual(FalloutPluginStack records, int index)
    {
        if (records.EffectiveRecords("DOBJ").FirstOrDefault() is not { } defaults) return null;
        var data = defaults.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        return data.Length < (index + 1) * 4 ? null : defaults.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span[(index * 4)..]));
    }

    internal static FalloutFormKey? BattleOf(FalloutPluginStack records) => Usual(records, Battle);
    internal static FalloutFormKey? DeathOf(FalloutPluginStack records) => Usual(records, Death);

    /// <summary>The music of a cell: its own, else that of its land, else the one for walking about.</summary>
    internal static FalloutFormKey? Of(FalloutPluginStack records, FalloutCellDefinition cell)
    {
        if (Link(records.GetEffective(cell.FormKey), "XCMO") is { } own) return own;
        if (cell.Worldspace is { } world && Link(records.GetEffective(world), "ZNAM") is { } land) return land;
        return Usual(records, Explore);
    }

    internal static FalloutFormKey? RoomOf(FalloutPluginStack records, FalloutCellDefinition cell) => Link(records.GetEffective(cell.FormKey), "XCAS");

    /// <summary>Every piece a kind of music can play, and how loud.</summary>
    internal static (IReadOnlyList<string> Files, float GainDb) Pieces(FalloutPluginStack records, FalloutFormKey music, Func<string, IEnumerable<string>> under)
    {
        var record = records.GetEffective(music);
        if (record.Signature != "MUSC") throw new InvalidDataException("World music requires MUSC.");
        var fields = record.ReadSubrecords().ToArray();
        var gain = fields.FirstOrDefault(field => field.Signature == "ANAM").Data is { Length: 4 } level ? -MathF.Abs(BinaryPrimitives.ReadSingleLittleEndian(level.Span)) : 0;
        if (!float.IsFinite(gain)) throw new InvalidDataException("Music attenuation is not finite.");
        if (fields.FirstOrDefault(field => field.Signature == "FNAM").Data is not { Length: > 1 } name || Path(FalloutDialogueTopic.Text(name.Span)) is not { } path) return ([], gain);
        return (path.EndsWith('/') ? [.. under(path.TrimEnd('/')).Where(file => System.IO.Path.GetExtension(file).ToLowerInvariant() is ".mp3" or ".wav" or ".ogg")
            .Order(StringComparer.OrdinalIgnoreCase)] : [path], gain);
    }
}
