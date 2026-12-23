namespace OpenNV.Runtime.Content;

internal sealed record FalloutAnimationSoundSelection(
    FalloutSoundRecord Source, bool Play, string? Path, float PitchScale,
    ulong RandomBefore, ulong RandomAfter, IReadOnlyList<string> Unbound)
{
    internal float GainDb => -Source.StaticAttenuationDb;
}

/// <summary>One explicit KF sound request, resolved against winning SOUN data.</summary>
internal static class FalloutAnimationSound
{
    private const FalloutSoundFlags SupportedFlags = FalloutSoundFlags.RandomFrequencyShift |
        FalloutSoundFlags.EnvironmentIgnored | FalloutSoundFlags.MenuSound | FalloutSoundFlags.TwoDimensional |
        FalloutSoundFlags.DialogueSound | FalloutSoundFlags.MuteWhenSubmerged;

    internal static string? EditorId(string textKey)
    {
        var key = textKey.Trim();
        if (!key.StartsWith("Sound:", StringComparison.OrdinalIgnoreCase)) return null;
        var name = key["Sound:".Length..].Trim();
        if (name.Length == 0 || name.Any(char.IsWhiteSpace))
            throw new NotSupportedException("KF sound event has an empty or compound sound identifier.");
        return name;
    }

    // A bare cue may repeat one of several interleaved Sound declarations
    // in a single run of KF events. Never cross a phase marker or guess a
    // sound identifier from an unrelated event or another sequence.
    internal static string RepeatedEvent(string value, IEnumerable<string> precedingNewestFirst)
    {
        if (value.Length == 0 || value.Contains(':') || value.Any(char.IsWhiteSpace)) return value;
        foreach (var key in precedingNewestFirst)
        {
            var prior = key.Trim();
            if (!prior.StartsWith("Sound:", StringComparison.OrdinalIgnoreCase)) break;
            if (prior["Sound:".Length..].Trim().Equals(value, StringComparison.OrdinalIgnoreCase)) return prior;
        }
        return value;
    }

    internal static IReadOnlyList<string> Variants(FalloutSoundRecord source, IEnumerable<string> resources)
    {
        if (source.HasExactFile) return [source.LogicalPath];
        var prefix = FalloutBsaArchive.CanonicalPath(source.LogicalPath).TrimEnd('\\') + "\\";
        var paths = resources.Select(FalloutBsaArchive.CanonicalPath)
            .Where(path => path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) &&
                !path[prefix.Length..].Contains('\\') &&
                (Path.GetExtension(path).Equals(".wav", StringComparison.OrdinalIgnoreCase) ||
                    Path.GetExtension(path).Equals(".ogg", StringComparison.OrdinalIgnoreCase)))
            .Distinct(StringComparer.OrdinalIgnoreCase).Order(StringComparer.OrdinalIgnoreCase).ToArray();
        if (paths.Length == 0) throw new FileNotFoundException($"SOUN {source.FormKey} has no owned WAV or Ogg variants in {source.LogicalPath}.");
        return paths;
    }

    internal static FalloutAnimationSoundSelection WithTextKeyContext(FalloutAnimationSoundSelection selected, string textKey)
    {
        if (!textKey.TrimStart().StartsWith("Enum:", StringComparison.OrdinalIgnoreCase) ||
            !FalloutCreatureAnimationSounds.TryType(textKey, out var type) || type > 3) return selected;
        return selected with
        {
            Unbound = Array.AsReadOnly(selected.Unbound.Concat(
            ["source-creature-footstep-additional-volume-and-distance-gates"]).ToArray())
        };
    }

    internal static IReadOnlyList<string> PartialLanes(FalloutSoundRecord source, bool stereoOutput)
    {
        var unbound = new List<string>();
        // Stereo retains the full-band voice while its missing surround send
        // remains an independent presentation divergence.
        if (stereoOutput && (source.Flags & FalloutSoundFlags.Lfe360) != 0)
            unbound.Add("source-lfe-send-not-rendered-on-stereo-output");
        if ((source.Flags & (FalloutSoundFlags.MenuSound | FalloutSoundFlags.EnvironmentIgnored)) == 0 && source.ReverbAttenuation != 100)
            unbound.Add("source-environment-reverb-send");
        if ((source.Flags & FalloutSoundFlags.MuteWhenSubmerged) != 0)
            unbound.Add("authoritative-listener-submersion");
        return unbound.AsReadOnly();
    }

    internal static FalloutAnimationSoundSelection Select(FalloutSoundRecord source,
        IReadOnlyList<string> variants, FalloutSoundRandomState random, bool ownsLoopStop = false, bool stereoOutput = false,
        bool supportsRadiusLoop = false)
    {
        var supported = SupportedFlags | (ownsLoopStop ? FalloutSoundFlags.Loop | FalloutSoundFlags.EnvelopeFast |
            FalloutSoundFlags.EnvelopeSlow : 0) | (stereoOutput ? FalloutSoundFlags.Lfe360 : 0);
        if (supportsRadiusLoop && ownsLoopStop && source.IsLooping && !source.IsTwoDimensional)
            supported |= FalloutSoundFlags.Radius2D;
        // Asked for by name, a sound that the world would play at any time or anywhere is played now and here. Where in it it starts is not chosen.
        // A sound that surrounds its place is only made to surround it while it goes round and round; a single one comes from its place.
        var single = (source.Flags & FalloutSoundFlags.Radius2D) != 0 && !source.IsLooping;
        if (single) source = source with { Flags = source.Flags & ~FalloutSoundFlags.Radius2D };
        var unsupported = source.Flags & ~(supported | FalloutSoundFlags.PlayAtRandom | FalloutSoundFlags.RandomLocation | FalloutSoundFlags.StartAtRandomPosition);
        if (unsupported != 0)
            throw FalloutSoundPlaybackContract.Unsupported(source, $"KF sound flags 0x{(ushort)unsupported:x4}, including any loop stop/envelope owner");
        if (source.StopTime != source.StartTime)
            throw FalloutSoundPlaybackContract.Unsupported(source, "sound scheduling against the authoritative world clock");
        if (!ownsLoopStop && (source.LoopStartSample != 0 || source.LoopEndSample != 0))
            throw FalloutSoundPlaybackContract.Unsupported(source, "KF loop points without a loop stop owner");
        _ = FalloutSoundLoop.Read(source);
        if (variants.Count == 0) throw new InvalidDataException("A KF sound selection has no source variants.");
        if (!source.IsTwoDimensional)
        {
            source.ValidateAttenuationCurve();
            _ = source.AttenuationDbAtDistanceGameUnits(source.MinimumDistanceGameUnits);
        }
        IReadOnlyList<string> unbound = [.. PartialLanes(source, stereoOutput), .. single ? new[] { "source-radius-of-a-single-sound" } : []];
        var before = random.State;
        if (!FalloutSoundPlaybackContract.PassesRandomChance(source, random))
            return new(source, false, null, 1, before, random.State, unbound);
        var path = variants.Count == 1 ? variants[0] : variants[(int)random.NextBounded((uint)variants.Count)];
        var pitch = FalloutSoundPlaybackContract.SelectPitch(source, random);
        return new(source, true, path, pitch, before, random.State, unbound);
    }
}
