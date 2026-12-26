using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeAuthoredRagdollAudit
{
    private sealed class Fallen(FalloutFormKey who) : RuntimeNativeRagdollStateOwner
    {
        internal override FalloutFormKey Reference => who;
        internal override bool Dead => true;
        internal override bool KnockedDown => false;
        internal override IReadOnlyList<byte> SeveredParts => [];
        internal override FalloutActorRagdollState? Ragdoll { get; set; }
        internal override Func<FalloutActorRagdollState>? CaptureRagdoll { get; set; }
    }

    /// <summary>Lets every kind of body that the records name fall once. Whoever cannot fall cannot be killed.</summary>
    private int ExerciseEveryBody(string data)
    {
        RuntimeLiveContentSource.Configure(data, data.Contains("Fallout 3", StringComparison.OrdinalIgnoreCase) ? "fallout-3" : RuntimeLiveContentSource.FalloutNewVegasGame);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var bodies = new Dictionary<string, (FalloutPluginRecord Actor, int Count)>(StringComparer.OrdinalIgnoreCase);
        foreach (var record in records.EffectiveRecords("CREA").Concat(records.EffectiveRecords("NPC_")))
        {
            var model = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "MODL").Data;
            if (model.Length < 2) continue;
            var path = "meshes/" + System.Text.Encoding.Latin1.GetString(model.Span).TrimEnd('\0').Replace('\\', '/');
            bodies[path] = (bodies.TryGetValue(path, out var known) ? known.Actor : record, known.Count + 1);
        }
        int fell = 0, refused = 0, absent = 0;
        foreach (var (path, (actor, count)) in bodies.OrderBy(row => row.Key, StringComparer.OrdinalIgnoreCase))
        {
            if (!content.TryRead(path, null, out var bytes, out _))
            {
                absent++;
                GD.Print($"OPENNV_BODY_ABSENT {path} actors={count}");
                continue;
            }
            var body = new Node3D();
            AddChild(body);
            try
            {
                var skeleton = RuntimeNativeNifMeshBuilder.BuildActorSkeleton(bytes, .0142875f);
                body.AddChild(skeleton.Node);
                var parts = actor.Signature == "CREA" && actor.ReadSubrecords().Any(field => field.Signature == "PNAM")
                    ? FalloutBodyPartData.Read(records.GetEffective(FalloutDialogueTopic.RequiredForm(actor, "PNAM"))).Parts
                    : FalloutBodyPartData.Read(records.GetEffective(records.RuntimeFormKey(0x1d))).Parts;
                var rig = RuntimeNativeActorRagdoll.Prepare(body, skeleton, new Fallen(actor.FormKey), content, path, 2, 3, parts);
                rig.Activate();
                Require(rig.Active, "The body did not start to fall.");
                fell++;
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or FileNotFoundException)
            {
                refused++;
                GD.Print($"OPENNV_BODY_REFUSED {path} actors={count} first={actor.FormKey} {error.Message}");
            }
            finally { body.Free(); }
        }
        GD.Print($"OPENNV_EVERY_BODY kinds={bodies.Count} fell={fell} refused={refused} absent={absent}");
        return refused == 0 ? 0 : 1;
    }
}
