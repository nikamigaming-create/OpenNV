using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

internal static class RecordedPortraits
{
    internal static void Check(IFalloutClassicOwnedSource source, ClassicMapCatalog catalog, string campaign)
    {
        var paths = source.EffectiveLogicalPaths("art/heads/", ".frm").Select(ClassicMapCatalog.Canonical)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var count = Fallout1NativeLists.Read(catalog.Read("art/heads/heads.lst", out _)).Count;
        int cycles = 0, blinkPairs = 0, longIdles = 0, frames = 0, unsupported = 0;
        for (var index = 1; index < count; index++)
        {
            var files = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
            byte[] Read(string path) => files.TryGetValue(path, out var bytes) ? bytes : files[path] = catalog.Read(path, out _);
            var head = ClassicPortraitSet.Head(Read, index);
            var performance = new ClassicPortraitPerformance(Read, paths, head);
            var prefix = $"art/heads/{head}";
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var path in paths.Where(p => p.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)))
            {
                var cycle = path[prefix.Length..^4];
                var length = Fallout1NativeFrmReader.ReadFrame(Read(path), 0, 0).FramesPerDirection;
                seen.Add(cycle);
                cycles++;
                if (cycle.EndsWith("f1", StringComparison.Ordinal))
                {
                    if (length == 2) blinkPairs++;
                    else longIdles++;
                }
                for (var i = 0; i < length; i++)
                {
                    var step = performance.Measure(cycle, i);
                    var pose = step.Expression ?? throw new InvalidDataException($"Missing expression in {path} {i}.");
                    var closed = cycle.EndsWith("f1", StringComparison.Ordinal) && length == 2 && i == 1;
                    Written.Require(pose.Blink == (closed ? 1 : 0) && pose.Mood is >= -1 and <= 1,
                        $"Invalid performance in {path}, frame {i}.");
                    Written.Require(float.IsFinite(step.Head.Roll) && float.IsFinite(step.Chest.Approach),
                        $"Non-finite motion in {path}, frame {i}.");
                    if (step.Head.Samples == 0 && (cycle != "nf1" || i != 0)) unsupported++;
                    frames++;
                }
            }
            foreach (var required in new[] { "nf1", "gf1", "bf1", "np", "gp", "bp", "ng", "gn", "nb", "bn" })
                Written.Require(seen.Contains(required), $"Missing {head} performance {required}.");
            // Follow the same clock as the conversation, including an interruption for speech.
            foreach (var mood in new[] { ClassicMood.Neutral, ClassicMood.Good, ClassicMood.Bad, ClassicMood.Neutral })
            {
                performance.Feel(mood);
                for (var tick = 0; tick < 180; tick++)
                    Written.Require(performance.Advance(1d / 30, tick is >= 120 and < 129 ? tick - 120 : null).Expression.HasValue,
                        $"No cue for {head} at tick {tick}.");
            }
        }
        Written.Require(count > 1 && unsupported == 0, $"{campaign} has {unsupported} unmeasured portrait pictures.");
        Console.WriteLine($"OPENNV_CLASSIC_PORTRAITS_PASS campaign={campaign} heads={count - 1} cycles={cycles} frames={frames} paired={blinkPairs} other={longIdles}");
    }
}
