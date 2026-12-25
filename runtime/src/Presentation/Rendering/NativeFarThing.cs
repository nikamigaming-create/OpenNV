using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>One thing where it stands in the country.</summary>
/// <param name="Ordinary">Nothing in the records themselves ever takes it away. Whether it stands is up to the game all the same.</param>
/// <param name="Beside">What <see cref="NativeExteriorDetailBlend.Beside"/> says about it.</param>
/// <param name="Light">Which light it has been given; nought if it keeps its own.</param>
internal sealed record NativeFarThing(NativeFarModel Model, FalloutFormKey Reference, bool Ordinary, Transform3D Place, float Beside, int Light)
{
    internal bool Stands { get; set; }
    /// <summary>The crowd it is drawn with.</summary>
    internal NativeFarCrowd? Crowd { get; set; }
    /// <summary>What it keeps the sun away with.</summary>
    internal NativeRayWorld.Piece? Shade { get; set; }
    /// <summary>How far it reaches from the point it stands on.</summary>
    internal float Extent => Model.Extent * Place.Basis.X.Length();
}
