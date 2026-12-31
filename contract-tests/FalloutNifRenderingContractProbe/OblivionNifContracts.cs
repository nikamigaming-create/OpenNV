using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

internal static class OblivionNifContracts
{
    internal static int Audit(string meshes, string[] members)
    {
        using var archive = FalloutBsaArchive.OpenOblivion(meshes);
        string[] choices = members.Length == 0 ?
        [
            @"meshes\characters\_male\idle.kf", @"meshes\characters\_male\walkforward.kf",
            @"meshes\characters\_male\skeleton.nif", @"meshes\characters\_male\skeletonbeast.nif",
            @"meshes\characters\imperial\headhuman.nif", @"meshes\armor\legion\m\cuirass.nif",
            @"meshes\armor\legion\helmet.nif"
        ] : members;
        bool verbose = choices.Length <= 20 && !choices.Any(p => p.EndsWith('*'));
        int checkedFiles = 0, failures = 0;
        foreach (string member in choices.SelectMany<string, string>(name =>
            name.EndsWith('*') ? archive.MemberPaths.Where(p => p.StartsWith(name[..^1], StringComparison.OrdinalIgnoreCase)
                && Path.GetExtension(p).ToLowerInvariant() is ".kf" or ".nif") : [name]).Distinct())
        {
            checkedFiles++;
            try
            {
                var data = archive.Read(member);
                var file = FalloutNifFile.Read(data);
                foreach (var block in file.Blocks)
                {
                    var value = file.ReadObject(block.Index);
                    if (value is FalloutNifGeometry geometry)
                    {
                        var geometryData = file.ReadShapeData(geometry);
                        if (geometry.SkinInstance < 0) continue;
                        var skin = (FalloutNifSkinInstance)file.ReadObject(geometry.SkinInstance);
                        _ = FalloutNifHardwareSkin.Read(skin, (FalloutNifSkinData)file.ReadObject(skin.Data),
                            (FalloutNifSkinPartition)file.ReadObject(skin.SkinPartition), geometryData.Vertices.Length, geometryData.Triangles);
                    }
                    if (value is FalloutNifControllerSequence sequence) Sample(file, sequence, verbose);
                    if (value is FalloutNifNode node)
                        foreach (var blend in FalloutNifNodeControllerChain.Read(file, node).OfType<FalloutNifBlendController>())
                            FalloutNifNodeControllerChain.RequireDormantBlend(file, node, blend);
                }
                if (verbose)
                {
                    foreach (var root in file.Roots.Select(file.ReadObject).OfType<FalloutNifNode>())
                    {
                        var links = root.ExtraData.Where(i => i >= 0).Select(file.ReadObject).OfType<FalloutNifStringExtraData>();
                        Console.WriteLine($"  {root.Name} {string.Join(",", links.Select(x => $"{x.Name}={x.Value}"))} effects={root.Effects.Length}");
                    }
                    foreach (var g in file.Blocks.Select(b => file.ReadObject(b.Index)).OfType<FalloutNifGeometry>())
                    {
                        var mesh = file.ReadShapeData(g);
                        var extra = g.ExtraData.Where(i => i >= 0).Select(file.ReadObject).OfType<FalloutNifBinaryExtraData>();
                        Console.WriteLine($"  {g.Name} {mesh.Vertices.Length} verts skin={g.SkinInstance} extra={string.Join(",", extra.Select(e => e.Name + "=" + e.Bytes.Length))}");
                    }
                }
                if (file.Roots.Count == 0 || file.Blocks.Count == 0)
                    throw new InvalidDataException("Missing roots or blocks.");
                if (verbose)
                    Console.WriteLine($"{member} {file.Blocks.Count} blocks, {file.Roots.Count} roots");
            }
            catch (Exception ex) when (ex is IOException or InvalidDataException or NotSupportedException or KeyNotFoundException)
            {
                failures++;
                Console.WriteLine($"{member}: {ex.Message}");
            }
        }
        Console.WriteLine($"Inspected {checkedFiles} owned models/clips, {failures} failures.");
        return checkedFiles > 0 && failures == 0 ? 0 : 1;
    }

    private static void Sample(FalloutNifFile file, FalloutNifControllerSequence sequence, bool verbose)
    {
        var count = 0;
        foreach (var link in sequence.ControlledBlocks)
        {
            if (link.ControllerType != "NiTransformController" || link.Interpolator < 0)
                continue;
            var sampler = new FalloutNifAnimationSampler(file, link.Interpolator);
            var first = sampler.Sample(sequence.StartTime);
            var last = sampler.Sample(sequence.StopTime);
            _ = sampler.Sample((sequence.StartTime + sequence.StopTime) * .5f);
            if (verbose && link.NodeName == sequence.TargetName)
                Console.WriteLine($"{sequence.Name} {link.NodeName} {sequence.StartTime} to {sequence.StopTime} {first.Translation} to {last.Translation}");
            count++;
        }
        if (verbose)
        {
            var keys = sequence.TextKeys < 0 ? [] : ((FalloutNifTextKeyExtraData)file.ReadObject(sequence.TextKeys)).Keys;
            Console.WriteLine($"{count}/{sequence.ControlledBlocks.Length} transforms. Events {string.Join(", ", keys.Select(k => $"{k.Time:G4} {k.Value}"))}");
        }
    }
}
