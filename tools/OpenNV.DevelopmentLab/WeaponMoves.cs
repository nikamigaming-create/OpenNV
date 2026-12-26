using System.Numerics;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Guns;

/// <summary>Which pieces of every held gun its own loading and firing movements move, how far and when.</summary>
internal static class WeaponMoves
{
    /// <summary>What the movements and models whose path holds a text are made of: each channel of a movement, each joint of a model.</summary>
    private static int Links(string part)
    {
        var content = RuntimeLiveContentSource.Current!;
        foreach (var path in content.ArchivePaths.SelectMany(archive =>
        {
            using var open = new FalloutBsaArchive(archive);
            return open.MemberPaths.ToArray();
        }).Distinct(StringComparer.OrdinalIgnoreCase).Where(path => path.Contains(part, StringComparison.OrdinalIgnoreCase)))
        {
            if (!content.TryRead(path, null, out var bytes, out _)) continue;
            Console.WriteLine("FILE " + path);
            try
            {
                if (path.EndsWith(".kf", StringComparison.OrdinalIgnoreCase))
                {
                    var file = FalloutNifFile.Read(bytes);
                    foreach (var link in FalloutKfSequenceSource.Primary(file).ControlledBlocks) Console.WriteLine($"  {link.NodeName} | {link.ControllerType} | {link.PropertyType} | {link.Variable1} | {link.Variable2} | {(link.Interpolator < 0 ? "-" : file.Blocks[link.Interpolator].TypeName)}");
                }
                else if (path.EndsWith(".nif", StringComparison.OrdinalIgnoreCase))
                {
                    var nif = FalloutNifFile.Read(bytes);
                    for (var block = 0; block < nif.Blocks.Count; block++)
                        if (nif.Blocks[block].TypeName is "NiNode" or "BSFadeNode" && nif.ReadObject(block) is FalloutNifNode node)
                            Console.WriteLine($"  {node.Name} at={node.Transform.Translation} turn={string.Join(",", node.Transform.RotationRowMajor.Select(v => v.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)))}");
                }
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
            {
                Console.WriteLine("  UNREAD " + error.Message);
            }
        }
        return 0;
    }

    /// <summary>Weapon models whose root itself is turned or moved. Whoever holds or places one puts the root where the hand or the reference is.</summary>
    private static int Roots(FalloutPluginStack records)
    {
        var content = RuntimeLiveContentSource.Current!;
        var models = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var turned = 0;
        foreach (var record in records.EffectiveRecords("WEAP"))
        {
            try
            {
                var weapon = FalloutWeaponPresentation.Read(records, record.FormKey);
                if (weapon.AnimationMultiplier is < .7f or > 1.5f) Console.WriteLine($"PACE {FalloutDialogueTopic.Text(record.ReadSubrecords().First(field => field.Signature == "EDID").Data.Span)} group={weapon.AnimationGroup} playable={weapon.Playable} animation={weapon.AnimationMultiplier} attack={weapon.AttackMultiplier}");
                if (weapon.Model?.ModelPath is not { } model || !models.Add(model) || !content.TryRead(model, null, out var bytes, out _)) continue;
                var nif = FalloutNifFile.Read(bytes);
                if (nif.Roots.Count != 1)
                {
                    Console.WriteLine($"{model} ROOTS {nif.Roots.Count}");
                    continue;
                }
                if (nif.ReadObject(nif.Roots[0]) is not FalloutNifNode root) continue;
                var lies = root.Transform;
                var turn = lies.RotationRowMajor;
                if (Enumerable.Range(0, 9).All(k => Math.Abs(turn[k] - (k % 4 == 0 ? 1 : 0)) < .01f) && Math.Abs(lies.Translation.X) + Math.Abs(lies.Translation.Y) + Math.Abs(lies.Translation.Z) < .01f && Math.Abs(lies.Scale - 1) < .01f) continue;
                turned++;
                Console.WriteLine($"{model} group={weapon.AnimationGroup} playable={weapon.Playable} turn={string.Join(",", turn.Select(v => v.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)))} at={lies.Translation} x{lies.Scale:0.00}");
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
            {
                Console.WriteLine($"{record.FormKey} UNREAD {error.Message}");
            }
        }
        Console.WriteLine($"MODELS {models.Count} TURNED {turned}");
        return 0;
    }

    /// <summary>Everything that is laid or thrown, and what its projectile asks for while it lies or flies.</summary>
    private static int Charges(FalloutPluginStack records)
    {
        var content = RuntimeLiveContentSource.Current!;
        var count = 0;
        foreach (var record in records.EffectiveRecords("WEAP"))
        {
            var name = FalloutDialogueTopic.Text(record.ReadSubrecords().First(field => field.Signature == "EDID").Data.Span);
            try
            {
                var weapon = FalloutWeaponPresentation.Read(records, record.FormKey);
                if (!weapon.IsMine && !weapon.IsThrownWeapon) continue;
                count++;
                var shot = FalloutWeaponShot.Read(records, record.FormKey, null, false).Projectile;
                var bodies = "none";
                if (shot.Model is { } model && content.TryRead(model, null, out var bytes, out _)) bodies = string.Join("+", FalloutNifFile.Read(bytes).Blocks.Where(block => block.TypeName.StartsWith("bhkRigidBody", StringComparison.Ordinal)).Select(block => block.TypeName));
                Console.WriteLine($"{name} type={weapon.WeaponAnimationType} equip={weapon.EquipmentType} mine={weapon.IsMine} thrown={weapon.IsThrownWeapon} playable={weapon.Playable} script={FalloutScriptLocals.AttachedScript(records, record) is not null} | proj type={shot.Type} flags={shot.Flags:x} proximity={shot.IsProximityMine} remote={shot.IsRemoteMine} turn={shot.HasExplicitRotation} light={shot.ProjectileLight} sound={shot.FlightSound} {shot.Model} bodies={bodies}");
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
            {
                Console.WriteLine($"{name} UNREAD {error.Message}");
            }
        }
        Console.WriteLine($"CHARGES {count}");
        return 0;
    }

    /// <summary>Every model's shapes that say nothing of how their surface looks.</summary>
    private static int Bare()
    {
        var content = RuntimeLiveContentSource.Current!;
        var rows = new System.Collections.Concurrent.ConcurrentBag<string>();
        var models = 0;
        var shapes = 0;
        Parallel.ForEach(content.ArchivePaths.SelectMany(archive =>
        {
            using var open = new FalloutBsaArchive(archive);
            return open.MemberPaths.ToArray();
        }).Distinct(StringComparer.OrdinalIgnoreCase).Where(path => path.EndsWith(".nif", StringComparison.OrdinalIgnoreCase)), new ParallelOptions { MaxDegreeOfParallelism = 8 }, path =>
        {
            try
            {
                if (!content.TryRead(path, null, out var bytes, out _)) return;
                var nif = FalloutNifFile.Read(bytes);
                Interlocked.Increment(ref models);
                for (var block = 0; block < nif.Blocks.Count; block++)
                {
                    if (nif.Blocks[block].TypeName is not ("NiTriStrips" or "NiTriShape" or "BSSegmentedTriShape")) continue;
                    Interlocked.Increment(ref shapes);
                    var shape = nif.ReadGeometry(block);
                    var looks = shape.Properties.Where(index => index >= 0).Select(index => nif.Blocks[index].TypeName).ToArray();
                    if (looks.Any(look => look.Contains("Shader", StringComparison.Ordinal))) continue;
                    rows.Add($"{path} {shape.Name} hidden={shape.Flags & 1} looks={string.Join('+', looks.Order())}");
                }
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException) { }
        });
        foreach (var row in rows.Order(StringComparer.Ordinal)) Console.WriteLine(row);
        Console.WriteLine($"MODELS {models} SHAPES {shapes} BARE {rows.Count}");
        return 0;
    }

    internal static int Run(FalloutPluginStack records, string only)
    {
        if (only == "bare") return Bare();
        if (only == "roots") return Roots(records);
        if (only == "charges") return Charges(records);
        if (only.StartsWith("links:", StringComparison.Ordinal)) return Links(only[6..]);
        var content = RuntimeLiveContentSource.Current!;
        var guns = 0;
        var without = 0;
        var lone = 0;
        foreach (var record in records.EffectiveRecords("WEAP"))
        {
            var name = FalloutDialogueTopic.Text(record.ReadSubrecords().First(field => field.Signature == "EDID").Data.Span);
            if (only.Length > 0 && !name.Contains(only, StringComparison.OrdinalIgnoreCase)) continue;
            try
            {
                var weapon = FalloutWeaponPresentation.Read(records, record.FormKey);
                if (!weapon.Playable || weapon.ClipSize <= 0 || !weapon.HasAmmunitionSource || weapon.IsMeleeWeapon || weapon.IsThrownWeapon || weapon.IsMine || weapon.Model?.ModelPath is not { } model) continue;
                guns++;
                if (!content.TryRead(model, null, out var bytes, out _))
                {
                    Console.WriteLine($"{name} NO MODEL {model}");
                    continue;
                }
                var nif = FalloutNifFile.Read(bytes);
                var nodes = new Dictionary<string, (int Parent, FalloutNifTransform At, bool Mesh)>(StringComparer.Ordinal);
                var pieces = new List<string>();
                Console.WriteLine($"{name} clip={weapon.ClipSize} reload={weapon.ReloadAnimation} group={weapon.AnimationGroup} auto={weapon.Automatic} model={model[(model.LastIndexOf('/') + 1)..]}");
                var names = new HashSet<string>(StringComparer.Ordinal);
                for (var block = 0; block < nif.Blocks.Count; block++)
                    if (nif.Blocks[block].TypeName is "NiNode" or "BSFadeNode" or "NiTriStrips" or "NiTriShape" or "BSSegmentedTriShape")
                        if (nif.ReadObject(block) switch { FalloutNifNode node => node.Name, FalloutNifGeometry shape => shape.Name, _ => null } is { Length: > 0 } named) names.Add(named);
                try
                {
                    if (GunMovement.For(weapon, content, .0142875f) is { } read)
                    {
                        var (reload, found, why) = read;
                        string At(float[] row) => string.Join(",", row.Select(v => (v * 100).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)));
                        if (reload.Muzzle is { } muzzle) Console.WriteLine($"  MUZZLE at={At([muzzle.At.X, muzzle.At.Y, muzzle.At.Z])} way={muzzle.Way:0.0} upright={reload.Upright.Basis.X:0.0}/{reload.Upright.Basis.Y:0.0}/{reload.Upright.Basis.Z:0.0}");
                        if (found is null)
                        {
                            without++;
                            Console.WriteLine("  HAND nothing goes in: " + why);
                        }
                        else
                        {
                            var how = found.How;
                            if (how.Work is null) lone++;
                            Console.WriteLine(FormattableString.Invariant($"  HAND {how.Feed.Kind} {string.Join("+", found.Feed.Select(i => reload.Names[i]))} way={At(how.Feed.Way)} home={At(how.Feed.Grab)} open={how.Feed.Open} out={found.Out:0.00} near={found.Near:0.00} in={found.In:0.00} lies={found.Lies} held={found.FeedHeld:0.00} of {reload.Stop:0.00}"));
                            if (how.Work is { } work) Console.WriteLine(FormattableString.Invariant($"  WORK {work.Name} {work.Piece} way={At(work.Way)} grab={At(work.Grab)} springs={work.Springs} stays={work.Stays} chambers={work.Chambers} {found.From:0.00}>{found.Peak:0.00}..{found.Back:0.00}>{found.End:0.00} held={found.WorkHeld:0.00}"));
                        }
                    }
                }
                catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException)
                {
                    Console.WriteLine("  HAND REFUSED " + error.Message);
                }
                if (weapon.FindReload(content.ActorAnimations, "meshes/characters/_1stperson", weapon.ReloadGroup) is { } heard && content.TryRead(heard, null, out var sounding, out _))
                {
                    var file = FalloutNifFile.Read(sounding);
                    var sequence = file.ReadControllerSequence(file.Roots[0]);
                    if (sequence.TextKeys >= 0 && file.ReadObject(sequence.TextKeys) is FalloutNifTextKeyExtraData keys) Console.WriteLine("  KEYS " + string.Join(" | ", keys.Keys.Select(key => FormattableString.Invariant($"{key.Time:0.00} {key.Value.Trim().Replace("\r\n", ";").Replace('\n', ';')}"))));
                }
                if (only.Length > 0 && weapon.FindReload(content.ActorAnimations, "meshes/characters/_1stperson", weapon.ReloadGroup) is { } path0)
                {
                    FalloutNifFile Clip(string path) => content.TryRead(path, null, out var clip, out _) ? FalloutNifFile.Read(clip) : throw new InvalidDataException("no " + path);
                    var m = GunMotion.Read(Clip("meshes/characters/_1stperson/skeleton.nif"), nif, Clip(content.ActorAnimations.Find("meshes/characters/_1stperson", weapon.AnimationGroup + "aim")!), Clip(path0), .0142875f);
                    Console.WriteLine("  PATH " + path0);
                    for (var i = 0; i < m.Names.Length; i++) Console.WriteLine($"  PATH {m.Names[i]} rest={m.Rest[i] * m.Middles[i] * 100:0} :" + string.Join(" ", m.Moments.Where((_, k) => k % 8 == 0).Select(k => $"{(k.Pieces[i] * m.Middles[i]).DistanceTo(m.Rest[i] * m.Middles[i]) * 100:0}{(k.Shown[i] ? "" : "h")}/{(k.Pieces[i] * m.Middles[i]).DistanceTo(k.Hand.Origin) * 100:0}/{(k.Pieces[i] * m.Middles[i]).DistanceTo(k.Right.Origin) * 100:0}")));
                }
                if (nif.ReadObject(nif.Roots[0]) is FalloutNifNode { Transform: var lies } && (MathF.Abs(lies.RotationRowMajor[0] - 1) + MathF.Abs(lies.RotationRowMajor[4] - 1) + MathF.Abs(lies.RotationRowMajor[8] - 1) > .01f || MathF.Abs(lies.Translation.X) + MathF.Abs(lies.Translation.Y) + MathF.Abs(lies.Translation.Z) > .1f || MathF.Abs(lies.Scale - 1) > .001f))
                    Console.WriteLine(FormattableString.Invariant($"  ROOT turned {string.Join(",", lies.RotationRowMajor.Select(v => v.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)))} at {lies.Translation.X:0.0},{lies.Translation.Y:0.0},{lies.Translation.Z:0.0} x{lies.Scale}"));
                if (only.Length == 0) continue;
                void Tree(int block, int depth)
                {
                    var node = nif.ReadObject(block) as FalloutNifNode;
                    var shape = node is null && nif.Blocks[block].TypeName is "NiTriStrips" or "NiTriShape" or "BSSegmentedTriShape" ? nif.ReadGeometry(block) : null;
                    if (node is null && shape is null) return;
                    var at = node?.Transform ?? shape!.Transform;
                    Console.WriteLine(FormattableString.Invariant($"   {new string(' ', depth * 2)}{nif.Blocks[block].TypeName} {node?.Name ?? shape!.Name} at={at.Translation.X:0.0},{at.Translation.Y:0.0},{at.Translation.Z:0.0} x{at.Scale:0.00} turn={string.Join(",", at.RotationRowMajor.Select(v => v.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)))}{(shape is null ? "" : " " + (shape.Data >= 0 ? nif.Blocks[shape.Data].TypeName + " " + (nif.ReadObject(shape.Data) as FalloutNifMeshData)?.Vertices.Length : "no data"))}"));
                    if (shape is not null) Console.WriteLine($"   {new string(' ', depth * 2)}  flags={shape.Flags:x} look={string.Join(" + ", shape.Properties.Where(index => index >= 0).Select(index => nif.Blocks[index].TypeName + " " + nif.ReadObject(index)))}");
                    foreach (var child in node?.Children ?? []) if (child >= 0) Tree(child, depth + 1);
                }
                Tree(nif.Roots[0], 0);
                foreach (var group in new[] { weapon.ReloadAnimation == 255 ? null : weapon.ReloadGroup, weapon.AttackGroup })
                {
                    if (group is null) continue;
                    var path = group.StartsWith("reload", StringComparison.Ordinal) ? weapon.FindReload(content.ActorAnimations, "meshes/characters/_1stperson", group)
                        : content.ActorAnimations.Find("meshes/characters/_1stperson", weapon.AnimationGroup + group);
                    if (path is null || !content.TryRead(path, null, out var clip, out _))
                    {
                        Console.WriteLine($"   {group}: no file");
                        continue;
                    }
                    var source = FalloutNifFile.Read(clip);
                    var sequence = FalloutKfSequenceSource.Primary(source);
                    var moved = 0;
                    foreach (var link in sequence.ControlledBlocks.Where(link => names.Contains(link.NodeName) && link.NodeName is not ("Weapon" or "Bip01")))
                    {
                        if (link.Interpolator < 0) continue;
                        if (link.ControllerType != "NiTransformController")
                        {
                            Console.WriteLine($"   {group} {link.NodeName} {link.ControllerType}");
                            continue;
                        }
                        var sampler = new FalloutNifAnimationSampler(source, link.Interpolator);
                        Vector3? home = null;
                        Quaternion? turn = null;
                        float far = 0, spun = 0;
                        Vector3 way = default;
                        float at = 0, first = -1, last = 0;
                        for (var step = 0; step <= 120; step++)
                        {
                            var time = sequence.StartTime + (sequence.StopTime - sequence.StartTime) * step / 120;
                            var sample = sampler.Sample(time);
                            if (sample.Translation is { } t)
                            {
                                var p = new Vector3(t.X, t.Y, t.Z);
                                home ??= p;
                                if (Vector3.Distance(p, home.Value) is var d && d > far) (far, way, at) = (d, p - home.Value, time);
                                if (d > .1f)
                                {
                                    if (first < 0) first = time;
                                    last = time;
                                }
                            }
                            if (sample.Rotation is { } r)
                            {
                                var q = new Quaternion(r.X, r.Y, r.Z, r.W);
                                turn ??= q;
                                var a = 2 * MathF.Acos(MathF.Min(1, MathF.Abs(Quaternion.Dot(q, turn.Value)))) * 180 / MathF.PI;
                                if (a > spun) spun = a;
                                if (a > 2)
                                {
                                    if (first < 0) first = time;
                                    last = time;
                                }
                            }
                        }
                        if (far < .1f && spun < 2) continue;
                        moved++;
                        Console.WriteLine(FormattableString.Invariant($"   {group} {link.NodeName}: {far * 1.428f:0.0} cm way=({way.X:0.0},{way.Y:0.0},{way.Z:0.0}) turn={spun:0} from {first:0.00} to {last:0.00} of {sequence.StopTime:0.00}"));
                    }
                    if (moved == 0) { Console.WriteLine($"   {group}: moves nothing on the gun ({path[(path.LastIndexOf('/') + 1)..]})"); }
                }
                var parts = names.Where(part => part.StartsWith("##", StringComparison.Ordinal)).ToArray();
                if (parts.Length > 0) Console.WriteLine("   parts: " + string.Join(" ", parts));
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException)
            {
                Console.WriteLine($"{name} REFUSED {error.Message}");
            }
        }
        Console.WriteLine($"GUNS {guns} nothing-goes-in {without} nothing-worked {lone}");
        return 0;
    }
}
