using System.Buffers.Binary;
using System.Runtime.CompilerServices;

namespace OpenNV.Runtime.Content;

/// <summary>Every placed radio of the loaded games by the station it plays. Finding them reads every placed object once,
/// so it is done ahead on other threads and shared.</summary>
internal static class FalloutRadioReceivers
{
    private static readonly ConditionalWeakTable<FalloutPluginStack, Lazy<IReadOnlyDictionary<FalloutFormKey, List<FalloutFormKey>>>> Indexes = [];

    internal static IReadOnlyDictionary<FalloutFormKey, List<FalloutFormKey>> Read(FalloutPluginStack records) => Indexes.GetValue(records,
        stack => new(() => Build(stack), LazyThreadSafetyMode.ExecutionAndPublication)).Value;

    /// <summary>The radios, or nothing while they are still being read. Never waits.</summary>
    internal static IReadOnlyDictionary<FalloutFormKey, List<FalloutFormKey>>? TryRead(FalloutPluginStack records)
    {
        if (Indexes.TryGetValue(records, out var index)) return index.IsValueCreated ? index.Value : null;
        ReadAhead(records);
        return null;
    }

    /// <summary>Starts reading on another thread. A fault shows itself to whoever asks for the radios.</summary>
    internal static void ReadAhead(FalloutPluginStack records) => Task.Run(() => Read(records)).ContinueWith(task => _ = task.Exception, TaskContinuationOptions.OnlyOnFaulted);

    private static IReadOnlyDictionary<FalloutFormKey, List<FalloutFormKey>> Build(FalloutPluginStack records)
    {
        var receivers = new Dictionary<FalloutFormKey, FalloutFormKey>();
        foreach (var record in records.EffectiveRecords("ACTI"))
        {
            var fields = record.ReadSubrecords().Where(field => field.Signature == "RNAM").ToArray();
            if (fields.Length == 0) continue;
            if (fields.Length != 1 || fields[0].Data.Length != 4)
                throw new InvalidDataException($"Radio receiver {record.FormKey} has invalid station identity.");
            if (record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span)) is { } form) receivers.Add(record.FormKey, form);
        }
        var result = new Dictionary<FalloutFormKey, List<FalloutFormKey>>();
        foreach (var (station, reference) in records.EffectiveRecords("REFR").AsParallel().AsOrdered().WithDegreeOfParallelism(Math.Max(1, Environment.ProcessorCount / 3))
            .Select(reference => (Found: receivers.TryGetValue(FalloutDialogueTopic.RequiredForm(reference, "NAME"), out var source), Station: source, reference.FormKey))
            .Where(row => row.Found).Select(row => (row.Station, row.FormKey)))
        {
            if (!result.TryGetValue(station, out var list)) result.Add(station, list = []);
            list.Add(reference);
        }
        return result;
    }
}
