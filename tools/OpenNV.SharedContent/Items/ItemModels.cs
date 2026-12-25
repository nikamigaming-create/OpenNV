using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Items;

/// <summary>What the running game shows for a thing: in the hand, and lying on the ground.</summary>
internal sealed class ItemModels
{
    private const string Ours = "own:";

    private readonly SharedPart _part;
    private readonly string _game;
    private readonly ClassicHumanRecipe _people;
    private readonly ClassicWorldAssetRecipe _world;
    private readonly Dictionary<string, ClassicMatchedProp> _props;
    private readonly RuntimeLiveContentSource _stage;

    internal ItemModels(ExportJob job, SharedPart part)
    {
        (_part, _game) = (part, job.Game);
        byte[] Read(string path) => part.ReadRepository(job.Repository, "runtime/" + path);
        _people = ClassicHumanRecipe.Read(Read(ClassicHumanRecipe.Path));
        _world = ClassicWorldAssetRecipe.Read(Read(ClassicWorldAssetRecipe.Path));
        _props = ClassicMatchedRecipe.Read(Read(ClassicMatchedRecipe.Path)).Props.ToDictionary(prop => prop.Art, StringComparer.OrdinalIgnoreCase);
        _stage = job.OpenStage(part).Files;
    }

    internal static bool IsOurs(string model) => model.StartsWith(Ours, StringComparison.Ordinal);

    /// <summary>The name of a model of ours without the word that marks it as one.</summary>
    internal static string Name(string model) => model[Ours.Length..];

    internal HeldBinding[]? Held(int pid)
    {
        var rows = _people.HeldItems!.Where(item => item.Pid == pid).Select(Bind).ToArray();
        return rows.Length > 0 ? rows : null;
    }

    private HeldBinding Bind(ClassicHeldItem item)
    {
        var inPalm = item.Pose is null;
        HeldModel Place(string name, bool left)
        {
            if (!IsOurs(name)) return new(InExport(name));
            var (model, turn) = ClassicHeldItem.Lay(name);
            var place = (inPalm ? item.InPalm(left) : Transform3D.Identity) * new Transform3D(turn, Vector3.Zero);
            return new(InExport(model), Row(place.Origin), Row(place.Basis), place.Basis.Scale.X);
        }
        return new(item.WeaponAnimation, item.Socket, Place(item.Model, left: false), item.Pose, item.Grip, inPalm ? item.Curl : null,
            item.Other is { } other ? Place(other, left: true) : null, item.Covers);
    }

    /// <summary>What lies on the ground for a picture, or nothing where we have no model for it.</summary>
    internal LyingModel? Lying(string art, int pid)
    {
        var binding = _world.Prop(Path.GetFileName(art), pid, _game);
        var matched = binding is { Exact: true } ? null : _props.GetValueOrDefault(Path.GetFileNameWithoutExtension(art));
        if (matched?.Model is { } prop && !prop.StartsWith("pile:", StringComparison.Ordinal))
            return new(Pieces(prop), ClassicPropPiece.IsLaidOut(prop), Row(new Basis(Vector3.Up, Mathf.DegToRad(matched.Yaw))), matched.Scale, matched.At, Dye: matched.Dye);
        return binding is null ? null : new(Pieces(binding.Model), LaidOut: false,
            Row(Euler(new(binding.PitchDegrees, binding.YawDegrees, binding.RollDegrees))), FitsPicture: binding.FitSourceArt, Dye: binding.Dye);
    }

    private PropPiece[] Pieces(string prop) => [.. ClassicPropPiece.Parse(prop).Select(piece =>
        new PropPiece(InExport(piece.Model), Row(piece.Position), Row(Euler(piece.Degrees)), piece.Scale))];

    private string InExport(string model)
    {
        if (IsOurs(model)) return _part.Model($"props/{Name(model)}");
        if (!_stage.TryRead(model, null, out _, out _)) throw new FileNotFoundException($"The owned New Vegas has no {model}.");
        return model;
    }

    private static Basis Euler(Vector3 degrees) => Basis.FromEuler(degrees * (Mathf.Pi / 180));

    private static float[] Row(Vector3 place) => [place.X, place.Y, place.Z];

    private static float[] Row(Basis turn)
    {
        var row = turn.Orthonormalized().GetRotationQuaternion();
        return [row.X, row.Y, row.Z, row.W];
    }
}
