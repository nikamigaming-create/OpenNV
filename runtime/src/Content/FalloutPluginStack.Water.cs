using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

// Which water has become another: cleaning a river changes it wherever it flows, falls out of a tap or stands in a pool.
internal sealed partial class FalloutPluginStack
{
    private readonly ConcurrentDictionary<FalloutFormKey, FalloutFormKey> _changedWaters = [];

    /// <summary>The water that is there now where the records say this one is.</summary>
    internal FalloutFormKey WaterNow(FalloutFormKey water) => _changedWaters.GetValueOrDefault(water, water);

    /// <summary>Makes one water another everywhere, or itself again.</summary>
    internal void ChangeWater(FalloutFormKey water, FalloutFormKey? into)
    {
        if (into is { } other && other != water) _changedWaters[water] = other;
        else _changedWaters.TryRemove(water, out _);
    }
}
