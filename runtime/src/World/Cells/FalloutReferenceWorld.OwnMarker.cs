using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>The mark that the player has set on the map, in the measure of the land whose map it is on.</summary>
internal sealed record FalloutOwnMarker(FalloutFormKey World, float X, float Y)
{
    internal void Validate(FalloutPluginStack records)
    {
        if (World.ObjectId == 0 || !float.IsFinite(X) || !float.IsFinite(Y) || FalloutWorldMap.Read(records, World).World != World)
            throw new InvalidDataException("The mark on the map is on no land that has a map.");
    }
}

internal sealed partial class FalloutReferenceWorld
{
    internal FalloutOwnMarker? OwnMarker { get; private set; }

    internal void SetOwnMarker(FalloutOwnMarker? marker)
    {
        marker?.Validate(records);
        OwnMarker = marker;
    }

    /// <summary>How far away the mark is for somebody in a land, along its two axes and in its measure. Nothing when the mark is on another map.</summary>
    internal (float X, float Y)? OwnMarkerFrom(FalloutFormKey world, float x, float y)
    {
        if (OwnMarker is not { } marker || FalloutWorldMap.Read(records, world).World != marker.World) return null;
        var (hereX, hereY, scale) = FalloutWorldMap.OnParent(records, world, x, y);
        return ((marker.X - hereX) / scale, (marker.Y - hereY) / scale);
    }
}
