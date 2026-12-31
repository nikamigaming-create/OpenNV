using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class TransientExplosionContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-transient-explosion-");
        try
        {
            var header = new byte[20];
            UInt(header, 12, 2);
            var local = new byte[24];
            UInt(local, 0, 1);
            local[16] = 1;
            var count = new byte[24];
            UInt(count, 0, 2);
            var reference = Record("REFR", 0x900, Field("EDID", Text("Marker")), Field("NAME", BitConverter.GetBytes(0x801u)), Field("DATA", new byte[24]));
            File.WriteAllBytes(Path.Combine(directory.FullName, "Explosion.esm"), Join(Record("TES4", 0),
                Explosion(0x800, 0), Explosion(0x803, 10), Record("PROJ", 0x804), Record("ACTI", 0x801, Field("SCRI", BitConverter.GetBytes(0x802u))),
                Record("SCPT", 0x802, Field("SCHR", header), Field("SLSD", local), Field("SCVR", Text("created")),
                    Field("SLSD", count), Field("SCVR", Text("count")),
                    Field("SCRO", BitConverter.GetBytes(0x800u)), Field("SCRO", BitConverter.GetBytes(0x900u)),
                    Field("SCTX", Text("ref created\nshort count\nbegin GameMode\nif count == 0\nset created to PlaceAtMe Impulse\nMarker.PlaceAtMe Impulse\ncreated.SetScale .5\ncreated.SetPos Z 40\ncreated.Disable\nset count to 1\nendif\nend"))),
                Record("CELL", 0x810, Field("DATA", [1])), Group(0x810, reference)));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Explosion.esm"]);
            CheckSchemaAdmission(Path.Combine(directory.FullName, "invalid-save.json"));
            CheckSharedRuntimeIdentities(records);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x810)));
            var completions = new Dictionary<uint, Action>();
            var starts = 0;
            var told = new List<(uint, int, float)>();
            world.TransientExplosions.Adjust = (id, axis, value) => told.Add((id, axis, value));
            world.TransientExplosions.Prepare = request => new(world.Placement(request.Caller), (id, completed, _) =>
            {
                starts++;
                completions.Add(id, completed);
            }, () => { });
            var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false, _ => { }));
            var result = scripts.Dispatch(Key(0x900), "GameMode");
            Check(result.Error is null && starts == 2 && world.Get(Key(0x900)).Read(1) == 0xff000001 &&
                world.Get(Key(0x900)).Read(2) == 1, "Script statement or typed PlaceAtMe result failed: " + result.Error);
            Check(told.SequenceEqual([(0xff000001u, -1, .5f), (0xff000001u, 2, 40f)]), "A blast did not hear its size and place.");
            Reject(() => world.Capture());
            completions[0xff000001]();
            world.TransientExplosions.Change(0xff000001, -1, 2);
            Check(told.Count == 2, "A blast that is out was still told something.");
            Reject(() => world.TransientExplosions.Capture());
            completions[0xff000002]();
            var snapshot = Cold(world.TransientExplosions.Capture());
            using var restored = new FalloutReferenceWorld(records);
            restored.TransientExplosions.Restore(snapshot);
            restored.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!);
            restored.ValidateValueHandles();
            Check(starts == 2 && restored.Get(Key(0x900)).Read(1) == 0xff000001 && restored.TransientExplosions.SaveBlocker is null,
                "Cold restore lost the retired reference or replayed its blast.");
            Reject(() => FalloutScriptValue.Form(0xff000001).FormKey(records));
            Reject(() => restored.TransientExplosions.ValidateFormHandle(0xff000003));
            restored.TransientExplosions.Prepare = request => new(world.Placement(request.Caller), (id, done, _) =>
            {
                starts++;
                done();
            }, () => { });
            var function = restored.TransientExplosions.Function(() => Key(0x900));
            var value = function.InvokeValue([new(FalloutScriptValue.Form(0x800))]);
            Check(value.Kind == FalloutScriptValueKind.Form && value.Number == 0xff000003 && starts == 3,
                "Cold transient allocator reused a retired identity.");
            var before = JsonSerializer.Serialize(restored.TransientExplosions.Capture());
            foreach (var arguments in new FalloutScriptArgument[][]
            {
                [], [new(FalloutScriptValue.Form(0x801))]
            }) Reject(() => function.InvokeValue(arguments));
            Check(starts == 3 && before == JsonSerializer.Serialize(restored.TransientExplosions.Capture()),
                "Refused placement changed the allocator or emitted a blast.");
            var asked = new List<FalloutTransientExplosionRequest>();
            var several = new FalloutTransientExplosions(records)
            {
                Prepare = request =>
                {
                    asked.Add(request);
                    return new(world.Placement(request.Caller), (_, done, _) => done(), () => { });
                }
            };
            _ = several.Function(() => Key(0x900)).InvokeValue([new(FalloutScriptValue.Form(0x803)), new(3), new(64), new(2)]);
            Check(asked.Count == 3 && asked.All(request => request is { Distance: 64, Side: 2 } && request.Explosion.Damage == 10) &&
                several.Capture().Retired.Count == 3, "A placed blast lost its count, distance, side or damage.");
            var unseen = new FalloutTransientExplosions(records) { Prepare = _ => null, Standing = reference => world.Placement(reference) };
            _ = unseen.Function(() => Key(0x900)).InvokeValue([new(FalloutScriptValue.Form(0x800))]);
            Check(unseen.SaveBlocker is null && unseen.Capture().Retired.Count == 1, "A blast out of sight did not end at once.");
            Reject(() => new FalloutTransientExplosions(records).Restore(snapshot with { LastId = 3 }));
            Reject(() => new FalloutTransientExplosions(records).Restore(snapshot with { Retired = [snapshot.Retired[0], snapshot.Retired[0]] }));
            var failed = new FalloutTransientExplosions(records)
            {
                Prepare = request => new(world.Placement(request.Caller), (_, _, fail) => fail("lost visual owner"), () => { })
            };
            _ = failed.Function(() => Key(0x900)).InvokeValue([new(FalloutScriptValue.Form(0x800))]);
            Reject(() => failed.Capture());
            Check(failed.SaveBlocker == "transient-explosion-failure", "A failed blast did not stay visible.");
            Console.WriteLine("OPENNV_TRANSIENT_EXPLOSION_PASS typedResult=true scriptStatement=true activeSaveRefused=true retiredCold=true monotonic=true invalidAtomic=true failedStaysVisible=true");
        }
        finally { directory.Delete(true); }
    }

    private static void CheckSharedRuntimeIdentities(FalloutPluginStack records)
    {
        var runtime = new FalloutRuntimeReferences(records);
        var abandoned = runtime.Prepare(FalloutRuntimeReferenceKind.Projectile, Key(0x804));
        abandoned.Publication.Dispose();
        Check(runtime.Capture().LastId == 0, "Uncommitted mine reserved an authoritative identity.");
        var projectile = runtime.Prepare(FalloutRuntimeReferenceKind.Projectile, Key(0x804));
        using (projectile.Publication)
        {
            projectile.Publication.Commit();
            Check(projectile.Identity.RuntimeId == 0xff000001 && projectile.Identity.Source is null,
                "Runtime projectile masqueraded as an owned-file reference.");
            projectile.Publication.Dispose();
        }
        Check(runtime.Capture().LastId == 0, "Failed deployment leaked an allocated identity.");
        projectile = runtime.Prepare(FalloutRuntimeReferenceKind.Projectile, Key(0x804));
        using (projectile.Publication)
        {
            projectile.Publication.Commit();
            projectile.Publication.Complete();
        }
        var explosions = new FalloutTransientExplosions(records, runtime)
        {
            Prepare = _ => new(new(Key(0x810), [0, 0, 0], [0, 0, 0]), (_, done, _) => done(), () => { })
        };
        var value = explosions.Function(() => Key(0x900)).InvokeValue([new(FalloutScriptValue.Form(0x800))]);
        Check(value.Number == 0xff000002, "Explosion reused a persistent projectile identity.");
        var coldRuntime = new FalloutRuntimeReferences(records);
        coldRuntime.Restore(JsonSerializer.Deserialize<FalloutRuntimeReferencesSnapshot>(JsonSerializer.Serialize(runtime.Capture())));
        var coldExplosions = new FalloutTransientExplosions(records, coldRuntime);
        coldExplosions.Restore(Cold(explosions.Capture()));
        Check(coldRuntime.Require(0xff000001).Kind == FalloutRuntimeReferenceKind.Projectile &&
            coldRuntime.Require(0xff000002).Retired, "Cold shared allocator lost projectile or explosion ownership.");
        var identity = JsonSerializer.Deserialize<FalloutSpatialReferenceId>(JsonSerializer.Serialize(projectile.Identity));
        Check(identity == projectile.Identity, "Typed projectile identity changed during JSON continuation.");
        Reject(() => identity.RequireSource());
        Reject(() => FalloutSpatialReferenceId.Runtime(0x01000001).Validate());
        var next = coldRuntime.Prepare(FalloutRuntimeReferenceKind.Projectile, Key(0x804));
        using (next.Publication) Check(next.Identity.RuntimeId == 0xff000003, "Cold allocator reused a retained ID.");
    }

    internal static void RunOwned(string dataRoot)
    {
        RuntimeLiveContentSource.Configure(dataRoot, RuntimeLiveContentSource.FalloutNewVegasGame,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(dataRoot), includeImplicitPlugins: false);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var script = records.GetEffective(new("FalloutNV.esm", 0x11e65e));
        var fields = script.ReadSubrecords().ToArray();
        var hash = SHA256.HashData(script.ReadData());
        var source = FalloutDialogueTopic.ScriptText(fields.Single(field => field.Signature == "SCTX").Data.Span);
        var command = FalloutDialogueTopic.CodeLines(source).Single(line => line.Contains(".PlaceAtMe ", StringComparison.OrdinalIgnoreCase));
        var tokens = command.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        Check(tokens.Length == 2, "Owned source no longer declares ordinary single-reference PlaceAtMe.");
        var bindings = new FalloutScriptBindings(records, script, script, fields);
        var caller = bindings.Reference(tokens[0].Split('.')[0]);
        var explosion = bindings.Form(tokens[1]).FormKey;
        using var world = new FalloutReferenceWorld(records);
        var placement = world.Placement(caller);
        var starts = 0;
        world.TransientExplosions.Prepare = request =>
        {
            Check(request.Caller == caller && request.Explosion.Form == explosion && request.Explosion.Force == 25 &&
                request.Explosion.Damage == 0 && request.Explosion.Radius == 256 && request.Explosion.UsesWorldOrientation,
                "Owned command did not resolve the source-authored impulse.");
            return new(placement, (_, done, _) =>
            {
                starts++;
                done();
            }, () => { });
        };
        var handle = world.TransientExplosions.Function(() => caller)
            .InvokeValue([new(FalloutScriptValue.Form(records.RuntimeFormId(explosion)))]);
        var cold = new FalloutTransientExplosions(records);
        cold.Restore(Cold(world.TransientExplosions.Capture()));
        cold.ValidateFormHandle(handle.Number);
        Check(starts == 1 && hash.SequenceEqual(SHA256.HashData(script.ReadData())), "Owned source changed or a blast replayed on restore.");
        Console.WriteLine($"OPENNV_OWNED_TRANSIENT_EXPLOSION_PASS script={script.FormKey} caller={caller} explosion={explosion} typedResult=true retiredCold=true sourceReadonly=true physics=unverified rendering=unverified campaign=unverified");
    }

    private static FalloutTransientExplosionsSnapshot Cold(FalloutTransientExplosionsSnapshot value) =>
        JsonSerializer.Deserialize<FalloutTransientExplosionsSnapshot>(JsonSerializer.Serialize(value))!;
    private static void CheckSchemaAdmission(string path)
    {
        var prior = new FalloutNativeCampaignState(FalloutNativeCampaignSave.BeforeTransientExplosionsSchema,
            "source", Key(0x810), "quest", 0, "Player", null!, null!, [], [], [], [], [], [], []);
        var admitted = FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(prior);
        Check(admitted.Schema == FalloutNativeCampaignSave.ExpectedSchema && admitted.TransientExplosions is { LastId: 0, Retired.Count: 0 },
            "Schema50 did not explicitly initialize absent transient history.");
        Reject(() => FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(prior with { TransientExplosions = new(0, []) }));
        var beforeWarnings = admitted with { Schema = FalloutNativeCampaignSave.BeforeAggroWarningsSchema };
        Check(FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(beforeWarnings).Schema == FalloutNativeCampaignSave.ExpectedSchema,
            "The previous campaign schema did not retain its state while admitting the warning owner.");
        Reject(() => FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(prior with
        { Music = new(Key(0x800), new string('A', 64), null, null, 0, 0, false) }));
        Reject(() => FalloutNativeCampaignSave.Write(path, prior with { Schema = FalloutNativeCampaignSave.ExpectedSchema }));
        Check(!File.Exists(path), "A current save without allocator authority reached the filesystem.");
        var v71 = admitted with { Schema = FalloutNativeCampaignSave.BeforeDynamicMineSchema };
        Check(FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(v71).Schema == FalloutNativeCampaignSave.ExpectedSchema,
            "v71 source-mine saves were not admitted without changing their contents.");
        Reject(() => FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(v71 with { RuntimeReferences = new(0, []) }));
        Reject(() => FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(v71 with { DynamicMines = [] }));
    }
    private static FalloutFormKey Key(uint id) => new("Explosion.esm", id);
    private static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException) { return; }
        throw new InvalidDataException("Invalid transient explosion state was admitted.");
    }
    private static byte[] Explosion(uint id, float damage)
    {
        var data = new byte[52];
        BinaryPrimitives.WriteSingleLittleEndian(data, 25);
        BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(4), damage);
        BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(8), 256);
        UInt(data, 20, 3);
        return Record("EXPL", id, Field("EDID", Text(id == 0x800 ? "Impulse" : "DamageExplosion")), Field("DATA", data));
    }
    private static byte[] Group(uint cell, byte[] data)
    {
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)bytes.Length);
        UInt(bytes, 8, cell);
        UInt(bytes, 12, 6);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] values) => values.SelectMany(value => value).ToArray();
    private static void UInt(byte[] data, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(offset), value);
    private static byte[] Field(string name, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Record(string name, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)data.Length);
        UInt(bytes, 12, id);
        data.CopyTo(bytes, 24);
        return bytes;
    }
}
