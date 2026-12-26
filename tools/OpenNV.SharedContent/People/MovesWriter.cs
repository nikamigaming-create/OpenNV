using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.People;

/// <summary>Describes the poses we made for people, and which of them follow each other when somebody does something.</summary>
internal sealed class MovesWriter(ExportJob job, SharedPart part)
{
    internal PeopleMoves Write()
    {
        var people = ClassicHumanRecipe.Read(Ours(ClassicHumanRecipe.Path));
        var scenery = ClassicMatchedRecipe.Read(Ours(ClassicMatchedRecipe.Path));
        return new([.. (people.Poses ?? []).Concat(scenery.Poses ?? []).Select(row => Describe(row.Key, row.Value))],
            [.. (people.Actions ?? []).Select(action => new BodyAction(action.Animations,
                [.. action.Steps.Select(step => new BodyMoment(step.At, step.Pose))], action.Becomes is { } remains ? Remains(remains) : null))]);
    }

    private byte[] Ours(string path) => part.ReadRepository(job.Repository, "runtime/" + path);

    private string Remains(string model) => OurModels.IsOurs(model) ? part.Model($"props/{OurModels.Name(model)}") : model;

    private static BodyPose Describe(string name, ClassicBodyPose pose) => new(name,
        [.. pose.Bones.Keys.Select(bone => new TurnedBone(bone, Quaternion(pose.Turn(bone))))], pose.Move, pose.Origin, pose.Gone);

    private static float[] Quaternion(Vector3 degrees)
    {
        var turn = Basis.FromEuler(degrees * Mathf.Pi / 180).GetRotationQuaternion();
        return [turn.X, turn.Y, turn.Z, turn.W];
    }
}
