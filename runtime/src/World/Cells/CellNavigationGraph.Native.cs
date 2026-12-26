using Godot;
using OpenNV.Runtime.Content;
using System.Security.Cryptography;
using System.Text;

namespace OpenNV.Runtime.World.Cells;

internal sealed record NavigationDoorAssociation(FalloutFormKey Mesh, FalloutNavigationDoor Source, int TriangleCount)
{
    internal bool Resolvable => Source.Triangle < TriangleCount;
    internal string? Error => Resolvable ? null :
        $"NAVM {Mesh} door {Source.Door} triangle {Source.Triangle} exceeds its {TriangleCount} triangles.";
}

internal sealed partial class CellNavigationGraph
{
    internal IReadOnlyList<NavigationDoorAssociation> DoorAssociations { get; private set; } = [];
    internal IReadOnlyList<string> DoorAssociationErrors { get; private set; } = [];

    private ILookup<(string Mesh, int Triangle), NavigationDoorAssociation> _doors = Array.Empty<NavigationDoorAssociation>().ToLookup(_ => ("", 0));

    /// <summary>The doors that stand on one triangle of the ground.</summary>
    internal IEnumerable<NavigationDoorAssociation> DoorsOn(FalloutWanderTriangle triangle) => _doors[(triangle.Mesh, triangle.Triangle)];

    internal void RequireDoorAssociations(FalloutFormKey door)
    {
        foreach (var association in DoorAssociations.Where(value => value.Source.Door == door))
            if (association.Error is { } error) throw new InvalidDataException(error);
    }

    internal static CellNavigationGraph LoadOwned(FalloutPluginStack stack, FalloutFormKey cell)
        => LoadOwned(stack, new HashSet<FalloutFormKey> { cell });

    internal static CellNavigationGraph LoadOwned(FalloutPluginStack stack, IReadOnlySet<FalloutFormKey> cells,
        Action<FalloutFormKey, Exception>? unavailable = null, CancellationToken cancellation = default)
    {
        cancellation.ThrowIfCancellationRequested();
        var sources = FalloutNavigationMesh.ReadCells(stack, cells, unavailable, cancellation);
        var meshes = sources.Select(source =>
        {
            cancellation.ThrowIfCancellationRequested();
            return new NavigationMeshRecord(source.Form.ToString(), source.Cell.ToString(), source.Version,
            source.Vertices.Select(value => new Vector3(value.X, value.Y, value.Z)).ToArray(),
            source.Triangles.Select(value => new NavigationTriangle(value.Vertices.Select(index => (int)index).ToArray(),
                value.Edges.Select(index => (int)index).ToArray(), value.Flags)).ToArray(),
            source.Edges.Select(value => new NavigationExternalConnection(value.Mesh.ToString(), value.Triangle, value.Type)).ToArray());
        }).ToArray();
        foreach (var mesh in meshes) mesh.ValidateAdjacency(cancellation);
        var graph = new CellNavigationGraph(meshes) { Closed = stack.NavigationClosed };
        graph.DoorAssociations = sources.SelectMany(source => source.Doors.Select(door =>
            new NavigationDoorAssociation(source.Form, door, source.Triangles.Length))).ToArray();
        graph._doors = graph.DoorAssociations.ToLookup(value => (value.Mesh.ToString(), (int)value.Source.Triangle));
        // Made here, where whoever reads the map waits for it, and not when somebody first goes for a stroll.
        graph._openBoundaryEdges = graph.EdgesBySquare();
        graph.DoorAssociationErrors = graph.DoorAssociations.Where(value => !value.Resolvable)
            .Select(value => value.Error!).ToArray();
        var sourceIdentity = string.Join("\n", sources.OrderBy(value => value.Form.ToString(), StringComparer.OrdinalIgnoreCase)
            .Select(source =>
            {
                cancellation.ThrowIfCancellationRequested();
                return source.Form + ":" + Convert.ToHexString(SHA256.HashData(stack.GetEffective(source.Form).ReadData()));
            }));
        graph.SourceSha256 = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sourceIdentity)));
        cancellation.ThrowIfCancellationRequested();
        return graph;
    }
}
