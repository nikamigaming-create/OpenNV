using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
namespace OpenNV.Runtime.Tools;
public sealed partial class FistProbe : Node3D
{
    public override void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs(); using var source = RuntimeLiveContentSource.Open(args[1], RuntimeLiveContentSource.FalloutNewVegasGame); using var humans = new ClassicOwnedHumanoids(source);
            using var lib = new ClassicOwnedWorldAssets(args[1]); var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!;
            foreach (var pid in new[] { 0, 21, 19, 25 })
            {
                var body = humans.Create("art/critters/hmcmbtaa.frm", _ => new Node3D())!; AddChild(body); var sk = body.Actor.Skeleton; var node = sk.Node;
                void Say(string what) { var into = node.GetBoneGlobalPose(sk.BoneIndex("Bip01 R Hand")).AffineInverse(); GD.Print($"POSE {pid} {what} " + string.Join(' ', new[] { "Finger1", "Finger11", "Finger12", "Finger2", "Finger21", "Finger22", "Thumb1", "Thumb11", "Thumb12" }.Select(n => { var p = into * node.GetBoneGlobalPose(sk.BoneIndex("Bip01 R " + n)).Origin * 1000; return $"{n}({p.X:0},{p.Y:0},{p.Z:0})"; }))); }
                Say("made"); if (pid != 0) body.BindHeldItem(source, recipe.HeldItems!.First(r => r.Pid == pid), lib.OwnWeapon); Say("bound"); body.Publish(false, 0, Vector3.Back); Say("published"); body.Free();
            }
        }
        catch (Exception e) { GD.PushError(e.ToString()); }
        GetTree().Quit();
    }
}
