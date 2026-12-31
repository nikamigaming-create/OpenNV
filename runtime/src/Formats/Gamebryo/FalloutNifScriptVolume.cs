using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Formats.Gamebryo;

// A TES placed primitive overrides the editor volume's dimensions and shape.
// The editor model must describe only a non-solid contact and its marker.
// Mixed renderable/collidable models stay on the ordinary NIF owner.
internal static class FalloutNifScriptVolume
{
    internal static bool Candidate(FalloutNifFile model) =>
        model.Blocks.Any(block => block.TypeName == "bhkSimpleShapePhantom");

    internal static bool UsesReferenceContacts(FalloutNifFile model, FalloutReferencePrimitive? primitive)
    {
        if (primitive is null || primitive.CollisionLayer is not (null or 12) ||
            !(primitive.Type == 1 || primitive.Type == 2 && primitive.X == primitive.Y && primitive.X == primitive.Z) ||
            model.Roots.Count != 1 || model.ReadObject(model.Roots[0]) is not FalloutNifNode
            {
                CollisionObject: >= 0, Controller: -1, Effects.Length: 0, Properties.Length: 0,
            } root ||
            model.ReadObject(root.CollisionObject) is not FalloutNifCollisionObject
            {
                Body: >= 0, Flags: 1, IsBlend: false, Block.TypeName: "bhkSPCollisionObject",
            } collision || collision.Target != root.Block.Index ||
            model.ReadObject(collision.Body) is not FalloutNifSimpleShapePhantom
            {
                Shape: >= 0, Filter: { Layer: 12, Flags: 0, Group: 0 }, BroadPhaseType: 2, Property.Size: 0,
            } phantom) return false;

        var shape = model.ReadObject(phantom.Shape);
        if (shape is FalloutNifConvexTransformShape transform) shape = model.ReadObject(transform.Child);
        if (shape is not (FalloutNifBoxShape or FalloutNifSphereShape)) return false;
        if (root.ExtraData.Select(model.ReadObject).OfType<FalloutNifBsxFlags>().SingleOrDefault() is not { } flags ||
            flags.Flags != (FalloutNifBsxContract.EditorMarkers | FalloutNifBsxContract.Havok) ||
            root.Children.Length == 0) return false;
        foreach (var child in root.Children)
        {
            if (model.ReadObject(child) is not FalloutNifNode
                { Name: "EditorMarker", CollisionObject: -1, Controller: -1, Effects.Length: 0 } marker) return false;
            foreach (var geometry in marker.Children)
                if (model.ReadObject(geometry) is not FalloutNifGeometry { Controller: -1, CollisionObject: -1 }) return false;
        }
        return true;
    }
}
