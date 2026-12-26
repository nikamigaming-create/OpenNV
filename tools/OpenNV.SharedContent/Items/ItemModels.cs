using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.Items;

/// <summary>What the running game shows for a thing: in the hand, and lying on the ground.</summary>
internal sealed class ItemModels
{
    private readonly string _game;
    private readonly ClassicHumanRecipe _people;
    private readonly ClassicWorldAssetRecipe _world;
    private readonly Dictionary<string, ClassicMatchedProp> _props;
    private readonly PropPieces _pieces;

    internal ItemModels(ExportJob job, SharedPart part)
    {
        _game = job.Game;
        byte[] Read(string path) => part.ReadRepository(job.Repository, "runtime/" + path);
        _people = ClassicHumanRecipe.Read(Read(ClassicHumanRecipe.Path));
        _world = ClassicWorldAssetRecipe.Read(Read(ClassicWorldAssetRecipe.Path));
        _props = ClassicMatchedRecipe.Read(Read(ClassicMatchedRecipe.Path)).Props.ToDictionary(prop => prop.Art, StringComparer.OrdinalIgnoreCase);
        _pieces = new(part, job.OpenStage(part).Files);
    }

    internal HeldBinding[]? Held(int pid)
    {
        var rows = _people.HeldItems!.Where(item => item.Pid == pid).Select(item => Bind(item, SharedIdentity.Item(_game, pid))).ToArray();
        return rows.Length > 0 ? rows : null;
    }

    private HeldBinding Bind(ClassicHeldItem item, string id)
    {
        var inPalm = item.Pose is null;
        HeldModel Place(string name, bool left)
        {
            if (!OurModels.IsOurs(name)) return new(_pieces.InExport(name, id));
            var (model, turn) = ClassicHeldItem.Lay(name);
            var place = (inPalm ? item.InPalm(left) : Transform3D.Identity) * new Transform3D(turn, Vector3.Zero);
            return new(_pieces.InExport(model, id), Row(place.Origin), Row(place.Basis), place.Basis.Scale.X);
        }
        return new(item.WeaponAnimation, item.Socket, Place(item.Model, left: false), item.Pose, item.Grip, inPalm ? item.Curl : null,
            item.Other is { } other ? Place(other, left: true) : null, item.Covers);
    }

    /// <summary>What lies on the ground for a picture, or nothing where we have no model for it.</summary>
    internal LyingModel? Lying(string art, int pid)
    {
        var id = SharedIdentity.Item(_game, pid);
        var binding = _world.Prop(Path.GetFileName(art), pid, _game);
        var matched = binding is { Exact: true } ? null : _props.GetValueOrDefault(Path.GetFileNameWithoutExtension(art));
        if (matched?.Model is { } prop && !prop.StartsWith("pile:", StringComparison.Ordinal))
            return new(_pieces.Read(prop, id), ClassicPropPiece.IsLaidOut(prop), Row(new Basis(Vector3.Up, Mathf.DegToRad(matched.Yaw))), matched.Scale, matched.At, Dye: matched.Dye);
        return binding is null ? null : new(_pieces.Read(binding.Model, id), LaidOut: false,
            Row(Euler(new(binding.PitchDegrees, binding.YawDegrees, binding.RollDegrees))), FitsPicture: binding.FitSourceArt, Dye: binding.Dye);
    }

    private static Basis Euler(Vector3 degrees) => Basis.FromEuler(degrees * (Mathf.Pi / 180));

    private static float[] Row(Vector3 place) => [place.X, place.Y, place.Z];

    private static float[] Row(Basis turn)
    {
        var row = turn.Orthonormalized().GetRotationQuaternion();
        return [row.X, row.Y, row.Z, row.W];
    }
}
