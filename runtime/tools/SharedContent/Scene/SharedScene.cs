using System.ComponentModel;
using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("Everything that a document shows. Things name a shape and a row of Places. A row of Places holds the ends of the three axes and then the middle, twelve numbers in " +
    "all. Shapes are lists of layers; layers name pieces and surfaces, surfaces name pictures.")]
internal sealed record SharedScene(SharedPicture[] Pictures, SharedSurface[] Surfaces, SharedPiece[] Pieces, SharedLayer[][] Shapes, SharedArray Places, SharedArray Tones);

/// <summary>Collects what a document shows, while its maker goes from thing to thing.</summary>
internal sealed class SceneBook : IDisposable
{
    private readonly SharedPart _part;
    private readonly SharedPieces _pieces;

    /// <param name="name">What the document is called, for the file with its numbers.</param>
    /// <param name="shown">The render layers of what is seen.</param>
    internal SceneBook(SharedPart part, StageFiles stage, string name, uint shown)
    {
        _part = part;
        Numbers = part.Arrays(name, SharedOrigin.Local);
        Pictures = new(part, stage);
        Surfaces = new(Pictures);
        _pieces = new(part, Numbers);
        Shapes = new(_pieces, Surfaces, shown);
    }

    internal SharedArrays Numbers { get; }
    internal SharedPictures Pictures { get; }
    internal SharedSurfaces Surfaces { get; }
    internal SharedShapes Shapes { get; }

    /// <summary>Whatever cannot be seen in the export as it is in the game goes with a reason, not in silence.</summary>
    internal SharedScene Close()
    {
        foreach (var surface in Surfaces.Unknown) _part.Unsupported(surface, "Nobody has described this kind of surface yet. Its values are given.");
        return new([.. Pictures.All], [.. Surfaces.All], [.. _pieces.All], [.. Shapes.All],
            Numbers.Add(Shapes.Places, SharedNumbers.PlaceLength), Numbers.Add(Shapes.Tones, SharedNumbers.ToneLength));
    }

    public void Dispose() => Numbers.Dispose();
}
