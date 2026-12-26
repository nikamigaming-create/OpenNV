using System.Numerics;
using OpenNV.Runtime.Formats.FaceGen;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

internal sealed class FalloutNpcFaceGeometry
{
    private readonly FalloutEgmFile _egm;
    private readonly float[] _symmetric;
    private readonly float[] _asymmetric;
    private readonly string? _selectedShape;

    // The resource owner supplies the resolved EGM. Missing companion resources
    // and the eligibility of hair/equipment are not guessed here.
    internal FalloutNpcFaceGeometry(FalloutNpcAppearance appearance, FalloutNpcAppearancePart part,
        ReadOnlyMemory<byte> ownedEgm)
        : this(appearance, part, FalloutEgmFile.Read(ownedEgm))
    {
    }

    internal FalloutNpcFaceGeometry(FalloutNpcAppearance appearance, FalloutNpcAppearancePart part,
        FalloutEgmFile ownedEgm, string? selectedShape = null)
    {
        SourcePart = part;
        _egm = ownedEgm;
        _selectedShape = selectedShape;
        _symmetric = FalloutFaceGenCoefficients.AddSourceGeometry(appearance.FaceGen.SymmetricGeometry,
            appearance.RaceFaceGen.SymmetricGeometry, _egm.SymmetricModes.Count);
        _asymmetric = FalloutFaceGenCoefficients.AddSourceGeometry(appearance.FaceGen.AsymmetricGeometry,
            appearance.RaceFaceGen.AsymmetricGeometry, _egm.AsymmetricModes.Count);
    }

    internal FalloutNpcAppearancePart SourcePart { get; }
    internal uint GeometryBasisVersion => _egm.BasisVersion;

    internal FalloutNifMeshData Apply(FalloutNifFile source, FalloutNifGeometry geometry, FalloutNifMeshData mesh)
    {
        var geometries = source.Blocks.Where(block => block.TypeName is "NiTriShape" or "NiTriStrips")
            .Where(block => _selectedShape is null || source.ReadGeometry(block.Index).Name.Equals(_selectedShape, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (!geometries.Any(block => block.Index == geometry.Block.Index) || geometry.Data != mesh.Block.Index)
            throw new NotSupportedException("FaceGen EGM is applied to a shape that is not its own.");
        if (geometries.Length > 1)
        {
            // Several shapes share one table, one after the other as the file lists them. A table that does not hold them all moves none.
            var before = 0;
            var all = new List<Vector3>();
            foreach (var block in geometries)
            {
                if (block.Index == geometry.Block.Index) before = all.Count;
                all.AddRange(((FalloutNifMeshData)source.ReadObject(source.ReadGeometry(block.Index).Data)).Vertices.Select(value => new Vector3(value.X, value.Y, value.Z)));
            }
            if (all.Count > _egm.VertexCount) return mesh;
            var moved = _egm.EvaluateSourcePrefixPositions(all, _symmetric, _asymmetric);
            return mesh with { Vertices = moved.Skip(before).Take(mesh.Vertices.Length).Select(value => new FalloutNifVector3(value.X, value.Y, value.Z)).ToArray() };
        }
        var positions = _egm.EvaluateSourcePrefixPositions(
            mesh.Vertices.Select(value => new Vector3(value.X, value.Y, value.Z)).ToArray(), _symmetric, _asymmetric);
        // The observed native base FaceGen pass retains source normal/tangent
        // bytes. Expressions and runtime morph controllers remain separate.
        return mesh with { Vertices = positions.Select(value => new FalloutNifVector3(value.X, value.Y, value.Z)).ToArray() };
    }
}
