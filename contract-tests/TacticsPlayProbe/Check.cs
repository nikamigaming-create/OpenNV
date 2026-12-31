namespace OpenNV.TacticsPlayProbe;

internal static class Check
{
    internal static void That(bool holds, string what)
    {
        if (!holds) throw new InvalidOperationException($"Not so: {what}.");
    }
}
