using OpenNV.Runtime.Diagnostics;

/// <summary>Watches running quest players through their shared pages: every new deed, and whoever has stood still for too long.</summary>
internal static class PlayWatch
{
    private const int StuckSeconds = 45;

    internal static int Run(string[] args)
    {
        if (args is ["tell", var to, .. { Length: > 0 } words])
        {
            using var word = new LiveStatePage(to + ".word");
            word.Write(string.Join(' ', words));
            Thread.Sleep(600);
            return 0;
        }
        if (args.Length < 2 || !int.TryParse(args[0], out var seconds))
        {
            Console.Error.WriteLine("play-watch <seconds, 0 for one look> <page> [...] | play-watch tell <page> skip | say <script line>");
            return 2;
        }
        var pages = args[1..].Select(name => (Name: name, Page: new LiveStatePage(name))).ToArray();
        if (seconds == 0)
        {
            foreach (var (name, page) in pages) Console.WriteLine($"== {name}\n{page.Read()?.Text ?? "nothing yet"}");
            return 0;
        }
        var seen = pages.ToDictionary(row => row.Name, _ => new HashSet<string>());
        var still = pages.ToDictionary(row => row.Name, _ => (State: "", Since: Environment.TickCount64, Told: false));
        for (var end = Environment.TickCount64 + 1000L * seconds; Environment.TickCount64 < end; Thread.Sleep(250))
            foreach (var (name, page) in pages)
            {
                if (page.Read() is not { } now) continue;
                foreach (var row in now.Text.Split('\n').Where(row => row.StartsWith("did\t", StringComparison.Ordinal) || row.StartsWith("fault\t", StringComparison.Ordinal))) if (seen[name].Add(row)) Console.WriteLine($"{name} {row.Replace('\t', ' ')}");
                // The clock rows change by themselves; what is left says whether anything happens.
                var state = string.Join('\n', now.Text.Split('\n').Where(row => !row.StartsWith("left\t", StringComparison.Ordinal) && !row.StartsWith("deed\t", StringComparison.Ordinal) && !row.StartsWith("speed\t", StringComparison.Ordinal)));
                var last = still[name];
                if (state != last.State)
                {
                    still[name] = (state, Environment.TickCount64, false);
                    continue;
                }
                if (last.Told || Environment.TickCount64 - last.Since < 1000 * StuckSeconds) continue;
                still[name] = last with { Told = true };
                Console.WriteLine($"{name} STUCK for {StuckSeconds} s\n  {now.Text.Replace("\n", "\n  ")}");
            }
        return 0;
    }
}
