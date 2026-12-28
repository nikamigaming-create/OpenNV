using System.Reflection;
using System.Buffers.Binary;
using System.Text;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeDefaultActivationAudit
{
    /// <summary>Nobody chats with the player while fighting them, and a talk is over when whoever was talking dies.</summary>
    private void ExerciseTalk()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-default-talk-");
        var root = new Node3D();
        AddChild(root);
        try
        {
            File.WriteAllBytes(Path.Combine(directory.FullName, "Default.esm"), TalkFixture());
            using var records = FalloutPluginStack.Load(directory.FullName, ["Default.esm"]);
            var cell = FalloutCellSceneReader.Read(records, Key(0x800));
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(cell);
            var (person, other) = (Key(0x900), Key(0x901));
            foreach (var reference in cell.References)
            {
                var node = new Node3D();
                node.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
                root.AddChild(node);
            }
            var talks = 0;
            var events = new RuntimeNativeReferenceEvents();
            events.Configure(records, world, new(records), cell, root, new((_, _) => false, effect =>
            {
                Require(effect.Kind == FalloutReferenceEffectKind.Conversation && effect.Source == person, "Talking to somebody asked for something else.");
                talks++;
            }), _ => Transform3D.Identity, 1, 1);
            root.AddChild(events);
            events.SetProcess(false);

            events.DefaultActivate(person);
            Require(talks == 1, "Somebody at peace would not talk.");
            world.Get(person).Engagement = new(other);
            events.DefaultActivate(person);
            Require(talks == 2, "Somebody fighting another would not talk to the player.");
            world.Get(person).Engagement = new(records.RuntimeFormKey(0x14));
            events.DefaultActivate(person);
            Require(talks == 2, "Somebody stopped fighting the player for a chat.");
            world.Get(person).Engagement = null;

            TalkEndsWithTheSpeaker(records, world, person);
            GD.Print("OPENNV_NATIVE_TALK_PASS foesDoNotChat=true deathEndsTalk=true");
        }
        finally
        {
            root.Free();
            directory.Delete(true);
        }
    }

    private static void TalkEndsWithTheSpeaker(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey person)
    {
        const BindingFlags hidden = BindingFlags.Instance | BindingFlags.NonPublic;
        var player = new RuntimeNativePlayer();
        var speech = new RuntimeNativeSpeech();
        var conversation = new RuntimeNativeConversation();
        try
        {
            conversation.Configure(records, new(records), player, speech, _ => 0, (_, _, _) => { }, world: world);
            void Set(object owner, string field, object value) => owner.GetType().GetField(field, hidden)!.SetValue(owner, value);
            var told = 0;
            Set(conversation, "_speaker", person);
            Set(conversation, "_layer", new CanvasLayer());
            Set(conversation, "_completed", () => { told++; });
            var talk = conversation.GetType().GetField("_conversation", hidden)!.GetValue(conversation)!;
            typeof(FalloutConversation).GetProperty("Phase", hidden)!.SetValue(talk, "choices");
            player.SetModalInput(true);

            conversation._Process(0);
            Require(conversation.Active && player.ModalInput && told == 0, "A talk ended while its speaker lived.");
            world.Get(person).Injury = new(true, null, new Dictionary<byte, float>());
            conversation._Process(0);
            Require(!conversation.Active && !player.ModalInput && told == 1, "The player went on talking to a dead man.");
            conversation._Process(0);
            Require(told == 1, "The end of a talk was told twice.");
        }
        finally
        {
            conversation.Free();
            speech.Free();
            player.Free();
        }
    }

    private static byte[] TalkFixture()
    {
        var header = new byte[12];
        BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
        var people = Join(Record("ACHR", 0x900, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("ACHR", 0x901, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])));
        var group = new byte[24 + people.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        UInt(group, 4, (uint)group.Length);
        UInt(group, 8, 0x800);
        UInt(group, 12, 6);
        people.CopyTo(group, 24);
        return Join(Record("TES4", 0, Field("HEDR", header)),
            Record("NPC_", 1, Field("EDID", Text("Person")), Field("ACBS", new byte[24])),
            Record("CELL", 0x800, Field("DATA", [1])), group);
    }
}
