using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;
using OpenNV.Runtime.World.Cells;

public partial class NativeReferenceEventsAudit
{
    /// <summary>
    /// Most doors have no script and are looked at only when somebody asks for them. Whoever asks has to be answered:
    /// a person on their way, a door that follows another, and one whose turn did not come because a script ended the frame.
    /// </summary>
    private void PeopleAtPlainDoors(FalloutPluginStack records)
    {
        var person = Key(0x920);
        var plain = Key(0x921);
        var scripted = Key(0x922);
        var leading = Key(0x927);
        var following = Key(0x92A);
        var followingPlain = Key(0x929);
        using var world = new FalloutReferenceWorld(records);
        var source = FalloutCellSceneReader.Read(records, Key(0x800));
        FalloutFormKey[] placed = [person, plain, scripted, leading, following, followingPlain];
        var cell = source with { References = source.References.Where(reference => placed.Contains(reference.FormKey)).ToArray() };
        world.LoadCell(cell);
        var root = new Node3D();
        AddChild(root);
        try
        {
            var nodes = new Dictionary<FalloutFormKey, Node3D>();
            foreach (var reference in placed)
            {
                var node = reference == person ? new Node3D() : RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(AnimatedActivatorNifFixture()), 1).Root;
                node.SetMeta("opennv_reference_form_key", reference.ToString());
                root.AddChild(node);
                nodes[reference] = node;
                if (reference == person) continue;
                var controllers = NodeTraversal.SelfAndDescendants<RuntimeNifControllerPlayer>(node).ToArray();
                RuntimeNativeDoorMotion.Attach(node, world.Get(reference), controllers, () => { });
            }
            var events = new RuntimeNativeReferenceEvents { ReportDivergence = error => throw new InvalidDataException(error) };
            events.SetProcess(false);
            events.Configure(records, world, new(records), cell, root, new((_, _) => false, effect =>
            {
                Require(effect.Kind == FalloutReferenceEffectKind.DefaultActivate, "A plain door produced another effect.");
                var target = effect.Target ?? effect.Source;
                if (target == scripted) events.SetProcess(false);
                events.DefaultActivate(target, effect.Argument);
            }), _ => Transform3D.Identity, 1, 1);
            root.AddChild(events);
            void Frame()
            {
                events.SetProcess(true);
                events._Process(0);
                events.SetProcess(false);
            }

            Require(events.RouteDoor(person, nodes[leading].GetInstanceId(), true).Admitted, "A person could not ask for a plain door.");
            Frame();
            Require(world.Get(leading).DoorOpen, "A plain door did not open for a person who asked for it.");
            Frame();
            Require(world.Get(following).DoorOpen, "A plain door did not follow the one it belongs to.");
            Require(!events.HasPendingActivations, "An answered request for a door still held up the save.");

            // The script of this door passes the second request on, and that ends the frame.
            events.ScriptActivate(scripted, person, true);
            Frame();
            events.ScriptActivate(scripted, person, true);
            Require(events.RouteDoor(person, nodes[plain].GetInstanceId(), true).Admitted, "A person could not ask for a second plain door.");
            Frame();
            Require(world.Get(scripted).DoorOpen && !world.Get(plain).DoorOpen, "The frame went on after a script had ended it.");
            Frame();
            Require(world.Get(plain).DoorOpen, "A request was forgotten because its frame ended early.");
            Frame();
            Require(world.Get(followingPlain).DoorOpen && !events.HasPendingActivations, "The door behind a late one was forgotten, or still held up the save.");
            GD.Print("OPENNV_NATIVE_PLAIN_DOOR_PASS person=true follower=true endedFrame=true saveFree=true");
        }
        finally { root.Free(); }
    }
}
