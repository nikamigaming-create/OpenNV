using System.ComponentModel;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Models;

/// <summary>One of the things a prop, seat or desk is put together from: a model, or a person of the later game frozen in a pose.</summary>
internal sealed record PropPiece(
    float[] Position,
    float[] Turn,
    float Scale,
    [property: Description("A model of ours, or one of the later game by its path.")] string? Model = null,
    PosedPerson? Body = null);

/// <param name="Wears">A garment of the later game, or an outfit listed under Outfits in the looks.</param>
/// <param name="Face">The person of the later game who lends the face, by the hexadecimal number of their record.</param>
/// <param name="Pose">One of the poses in people/moves.</param>
internal sealed record PosedPerson(string Wears, string Face, string Pose);

/// <summary>Says what a prop is put together from, and notes the models it needs.</summary>
internal sealed class PropPieces(SharedPart part, RuntimeLiveContentSource stage)
{
    /// <param name="user">The identity of whatever the prop belongs to, for whoever has to find a mistake.</param>
    internal PropPiece[] Read(string prop, string user) => [.. ClassicPropPiece.Parse(prop).Select(piece => Describe(piece, user))];

    internal string InExport(string model, string user)
    {
        if (OurModels.IsOurs(model)) return part.Model($"props/{OurModels.Name(model)}");
        if (!stage.TryRead(model, null, out _, out _)) throw new FileNotFoundException($"{user} needs {model}, which the owned New Vegas does not have.");
        return model;
    }

    private PropPiece Describe(ClassicPropPiece piece, string user)
    {
        var turn = Basis.FromEuler(piece.Degrees * (Mathf.Pi / 180)).GetRotationQuaternion();
        return new([piece.Position.X, piece.Position.Y, piece.Position.Z], [turn.X, turn.Y, turn.Z, turn.W], piece.Scale,
            piece.Body is null ? InExport(piece.Model, user) : null,
            piece.Body is { } body ? new(body.Outfit, body.Face, body.Pose) : null);
    }
}
