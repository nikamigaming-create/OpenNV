using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.World.Guns;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.Items;

/// <summary>Our own models of what is held: their nodes, which of them move and how, and how a gun is loaded.</summary>
internal sealed class WeaponWriter(ExportJob job, SharedPart part)
{
    private static readonly float[] AlongTheBarrel = [1, 0, 0], AcrossTheGun = [0, 0, -1];

    private readonly Dictionary<string, GunHandling> _guns = GunHandling.Read(part.ReadRepository(job.Repository, "runtime/" + GunHandling.Path));
    private readonly ClassicMatchedRecipe _props = ClassicMatchedRecipe.Read(part.ReadRepository(job.Repository, "runtime/" + ClassicMatchedRecipe.Path));

    internal WeaponModels Write()
    {
        var recipe = ClassicHumanRecipe.Read(part.ReadRepository(job.Repository, "runtime/" + ClassicHumanRecipe.Path));
        var ours = recipe.HeldItems!.SelectMany(item => new[] { (item.Pid, Model: item.Model), (item.Pid, Model: item.Other) })
            .Where(held => held.Model is not null && OurModels.IsOurs(held.Model))
            .Select(held => (Name: OurModels.Name(ClassicHeldItem.Lay(held.Model!).Model), User: SharedIdentity.Item(job.Game, held.Pid)))
            .DistinctBy(held => held.Name).OrderBy(held => held.Name, StringComparer.Ordinal);
        return new([.. ours.Select(held => Describe(held.Name, held.User))]);
    }

    private WeaponModel Describe(string name, string user)
    {
        var nodes = AuthoredModel.Read($"props/{name}.glb", user, job, part).Nodes;
        var workings = _guns.TryGetValue(name, out var how) ? Workings(how) : null;
        foreach (var piece in how?.Pieces ?? [])
            if (!nodes.Any(node => node.HasMesh && node.Name.Equals(piece, StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException($"{name} has no {piece}.");
        var portrait = _props.Portraits?.GetValueOrDefault(name);
        return new(part.Model($"props/{name}"), nodes, workings, string.IsNullOrEmpty(portrait) ? null : portrait);
    }

    private static GunWorkings Workings(GunHandling how) => new(
        new(how.Feed.Piece, how.Feed.Kind, how.Feed.Way, how.Feed.Grab, how.Feed.Each, how.Feed.Open, how.Feed.Pull),
        LoadingGuide.Follow(how),
        how.Work is { } work ? Worked(work) : null,
        how.Trigger is { } trigger ? new("trigger", new(trigger.Pivot, AcrossTheGun, Mathf.DegToRad(trigger.Degrees))) : null,
        how.Spin is { } spin ? new(spin.Piece, spin.Pivot, AlongTheBarrel) : null,
        how.Round, how.Port, how.Seat);

    private static WorkedPiece Worked(GunWork work) => new(
        work.Piece, work.Way, work.Grab, work.Springs, work.Stays, work.Chambers,
        work.Degrees != 0 ? new(work.Pivot!, work.Axis!, Mathf.DegToRad(work.Degrees)) : null,
        work.Lift != 0 ? new(work.Pivot!, AlongTheBarrel, Mathf.DegToRad(work.Lift)) : null,
        work.Lift != 0 ? GunWork.LiftShare : null, work.Name);
}
