using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Tools;

/// <summary>Owned humanoid/held-pose component proof; no campaign items are granted.</summary>
public sealed partial class ClassicHeldItemAudit : Node
{
    private int CheckFaces(ClassicHumanRecipe recipe, ClassicMapCatalog catalog, RuntimeLiveContentSource source)
    {
        // Recreate the presentation owner and change the live location and
        // order of a source resident. These are appearance tests only.
        var placed = catalog.Load("maps/arvillag.map").Objects.TopLevelObjects.First(row => row.Prototype.ObjectType == 1);
        var count = 0;
        var previous = new Dictionary<(string, int), string>();
        for (var pass = 0; pass < 2; ++pass)
        {
            using var owner = new ClassicOwnedHumanoids(source);
            foreach (var female in new[] { false, true })
            {
                var binding = recipe.Bindings.First(row => row.Female == female && row.VaryResidents);
                var art = "art/critters/" + binding.ArtBases[0] + "aa.frm";
                var seen = new HashSet<string>();
                var ids = Enumerable.Range(1, 40);
                foreach (var id in pass == 0 ? ids : ids.Reverse())
                {
                    var row = placed with { ObjectId = id, Tile = placed.Tile + pass, Serial = placed.Serial + pass };
                    var model = owner.Create(art, _ => new Node3D(), placed: row) ?? throw new InvalidDataException("Missing resident body.");
                    try
                    {
                        var key = model.GetMeta("donor_face").AsString();
                        if (!seen.Add(key) || pass != 0 && previous[(art, id)] != key)
                            throw new InvalidDataException("Resident face source was duplicated or changed after rebuilding the actor.");
                        previous[(art, id)] = key;
                        if (pass == 0) count++;
                    }
                    finally { model.Free(); }
                }
            }
        }
        return count;
    }

    private static void InspectDonors(ClassicHumanRecipe recipe, RuntimeLiveContentSource source)
    {
        using var records = FalloutPluginStack.Load(source.PluginSources);
        var used = recipe.Bindings.Select(row => row.FaceDonor).ToHashSet();
        var outfit = FalloutDialogueTopic.Find(records, "ARMO", "VaultSuit101");
        foreach (var entry in records.EffectiveRecordsInRegistrationOrder("NPC_"))
        {
            if (!entry.FormKey.OwnerPlugin.Equals("FalloutNV.esm", StringComparison.OrdinalIgnoreCase)) continue;
            var id = entry.FormKey.ObjectId;
            var field = entry.ReadSubrecords().FirstOrDefault(s => s.Signature == "EDID");
            if (field.Data.IsEmpty) continue;
            var edid = System.Text.Encoding.ASCII.GetString(field.Data.Span).TrimEnd('\0');
            if (!used.Contains(id) && !System.Text.RegularExpressions.Regex.IsMatch(edid,
                "(settler|farmer|citizen|trooper|traveler|wastelander|prospector|refugee|commoner|tribal)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)) continue;
            try
            {
                var person = FalloutNpcAppearanceResolver.Resolve(records, entry.FormKey, equippedArmor: [outfit.FormKey]);
                var head = person.RaceParts.SingleOrDefault(r => r.Role == "head")?.TexturePath;
                var hand = person.RaceParts.SingleOrDefault(r => r.Role == "hand-left")?.TexturePath;
                if (!used.Contains(id) && (person.ModelOwner != entry.FormKey || person.Blockers.Count > 0 || person.Hair is null)) continue;
                GD.Print($"FACE {(used.Contains(id) ? "current" : "possible")} {id} {edid} {(person.Female ? "F" : "M")} {person.Race.ObjectId:x} {head} {hand}");
            }
            catch (Exception e) when (e is InvalidDataException or InvalidOperationException or NotSupportedException)
            { GD.Print($"FACE unbound {id} {e.Message}"); }
        }
    }

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 2) throw new ArgumentException("Expected owned FO2 installation and FNV Data directory.");
            // Fallout 2 has every weapon of the first game under the same number.
            using IFalloutClassicOwnedSource classic = Fo2NativeOwnedSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(classic, "fallout-2");
            using var source = RuntimeLiveContentSource.Open(args[1], RuntimeLiveContentSource.FalloutNewVegasGame);
            using var library = new ClassicOwnedWorldAssets(args[1]);
            using var humans = new ClassicOwnedHumanoids(source, library.OwnWeapon);
            var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!;
            var count = 0;
            if (OS.GetEnvironment("OPENNV_DONOR_REVIEW") == "1")
            {
                InspectDonors(recipe, source);
                GetTree().Quit();
                return;
            }
            var definitions = new ClassicItemDefinitions(catalog);
            foreach (var held in recipe.HeldItems!)
                if (definitions.Read(held.Pid).Weapon?.Animation != held.WeaponAnimation)
                    throw new InvalidDataException($"Held recipe disagrees with source weapon {held.Pid}.");
            var faceCount = CheckFaces(recipe, catalog, source);
            foreach (var premade in ClassicPremadeReader.Load(catalog.Campaign, path => catalog.Read(path, out _)))
            {
                var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, catalog.Campaign, catalog.ProfileId,
                    premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
                foreach (var held in recipe.HeldItems!)
                {
                    var art = premade.Character.Female ? "art/critters/hfjmpsaa.frm" : "art/critters/hmjmpsaa.frm";
                    var body = humans.Create(art, _ => new Node3D(), choice) ?? throw new InvalidDataException("Source humanoid was not admitted.");
                    try
                    {
                        AddChild(body);
                        body.BindHeldItem(source, held, library.OwnWeapon);
                        var socket = body.Actor.Skeleton.Node.GetChildren().OfType<BoneAttachment3D>()
                            .Single(row => row.Name == "ClassicHeldItemSocket");
                        if (socket.BoneIdx != body.Actor.Skeleton.BoneIndex(held.Socket) || socket.GetChildCount() != 1)
                            throw new InvalidDataException("Held geometry left its authored hand socket.");
                        if (socket.FindChildren("*", "", true, false).OfType<CollisionObject3D>().Any())
                            throw new InvalidDataException("Dropped-item donor physics entered the held socket.");
                        var others = body.Actor.Skeleton.Node.GetChildren().OfType<BoneAttachment3D>().Where(row => row.Name == "ClassicOtherHandSocket").ToArray();
                        if (others.Length != (held.Other is null ? 0 : 1) || others.Any(row => row.BoneIdx != body.Actor.Skeleton.BoneIndex("Bip01 L Hand") || row.GetChildCount() != 1))
                            throw new InvalidDataException("The left hand does not hold exactly its own model.");
                        foreach (var part in body.Actor.FindChildren("*", "", true, false).OfType<Node3D>().Where(node => node.HasMeta("opennv_source_part")))
                            if (part.GetMeta("opennv_source_part").AsString() is var role && (role == "hand-right" || role == "hand-left") &&
                                part.Visible == (held.Covers && (role == "hand-right" || held.Other is not null)))
                                throw new InvalidDataException("A bare hand shows through what is worn on it, or is missing beside it.");
                        var skeleton = body.Actor.Skeleton.Node;
                        ClassicWorldPreview.Layer(body, ClassicWorldPreview.ModelLayer);
                        var parts = socket.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToArray();
                        var helpers = parts.Where(mesh => mesh.GetActiveMaterial(0)?.HasMeta("opennv_nif_no_render_shader") == true).ToArray();
                        if (helpers.Any(mesh => mesh.Layers != 0) || !parts.Any(mesh => mesh.Layers == ClassicWorldPreview.ModelLayer))
                            throw new InvalidDataException("Held model lost a visible draw or exposed an unrendered source helper.");
                        var bodySockets = body.GetMeta("held_body_attachments").AsStringArray();
                        if (bodySockets.Any(name => !body.Actor.Skeleton.TryBoneIndex(name, out _)))
                            throw new InvalidDataException("A secondary attachment has no anatomical socket.");
                        Transform3D[] Pose() => Enumerable.Range(0, skeleton.GetBoneCount()).Select(skeleton.GetBonePose).ToArray();
                        body.Publish(true, .1, Vector3.Forward);
                        var first = Pose();
                        body.Publish(true, .6, Vector3.Right);
                        var second = Pose();
                        if (first.Zip(second).All(pair => pair.First.IsEqualApprox(pair.Second)))
                            throw new InvalidDataException("Held pose suppressed every locomotion channel.");
                        body.Publish(false, 0, Vector3.Right);
                        if (body.GetMeta("classic_pose_moving").AsBool() || body.GetMeta("classic_pose_facing").AsVector3() != Vector3.Right)
                            throw new InvalidDataException("Held actor lost stop/direction publication.");
                        var targets = body.GetMeta("held_source_targets").AsStringArray();
                        var absent = body.GetMeta("held_absent_source_targets").AsStringArray();
                        if (targets.Length == 0 && !held.Model.StartsWith("own:", StringComparison.Ordinal) || targets.Intersect(absent, StringComparer.Ordinal).Any())
                            throw new InvalidDataException("A selected model target was classified as absent.");
                        GD.Print(JsonSerializer.Serialize(new
                        {
                            premade.Id,
                            held.Pid,
                            held.Model,
                            held.Pose,
                            held.Grip,
                            targets = targets.Length,
                            shaderless = helpers.Length,
                            bodySockets,
                            absent = absent.Length,
                            socket = held.Socket,
                            movementSamples = 2,
                            fixture = true,
                            gameplay = false,
                            visualAcceptance = false
                        }));
                        count++;
                    }
                    finally { body.Free(); }
                }
            }
            // The original draws these as empty hands: only the very item in use may fill them, and nothing else may stand in for it.
            var bystander = catalog.Load("maps/arvillag.map").Objects.TopLevelObjects.First(row => row.Prototype.ObjectType == 1);
            var bareArt = "art/critters/" + recipe.Bindings.First(row => row.VaryResidents).ArtBases[0] + "aa.frm";
            foreach (var held in recipe.HeldItems!.Where(row => row.WeaponAnimation == 0))
            {
                var item = new Fallout1NativeMapObject[] { bystander with { Pid = held.Pid, Fid = 0, Flags = 0x02000000, Inventory = [], Prototype = bystander.Prototype with { ObjectType = 0, Subtype = 3 } } };
                foreach (var (carried, full) in new[] { (item, true), ([item[0] with { Flags = 0 }], false), ([item[0] with { Pid = 999 }], false) })
                {
                    var body = humans.Create(bareArt, _ => new Node3D(), placed: bystander with { Inventory = carried }) ?? throw new InvalidDataException("Missing resident body.");
                    try
                    {
                        if (body.HasMeta("classic_held_item") != full) throw new InvalidDataException($"Empty-handed art and item {held.Pid} disagree.");
                    }
                    finally { body.Free(); }
                }
            }
            GC.Collect();
            GC.WaitForPendingFinalizers();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            GD.Print($"OPENNV_CLASSIC_HELD_ITEM_AUDIT_PASS components={count} residentFaces={faceCount} sourceTargets=true socket=true motion=true gameplay=false");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }
}
