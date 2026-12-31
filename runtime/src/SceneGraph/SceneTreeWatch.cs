using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// Tells its listeners which nodes enter and leave the scene tree. The engine calls into C# once for every node and every listener of its own
/// signal; with this one listener in between, a place of ten thousand nodes costs ten thousand calls and not that many for each listener.
/// </summary>
internal static class SceneTreeWatch
{
    private static SceneTree? _tree;
    private static readonly Dictionary<Node, Action<MeshInstance3D>> MeshListeners = new(ReferenceEqualityComparer.Instance);

    internal static event Action<Node>? Entered;
    internal static event Action<Node>? Left;

    /// <summary>Must be called once a tree exists; calling it again for the same tree does nothing.</summary>
    internal static void Observe(SceneTree tree)
    {
        if (ReferenceEquals(_tree, tree)) return;
        _tree = tree;
        tree.NodeAdded += OnEntered;
        tree.NodeRemoved += node => Left?.Invoke(node);
    }

    /// <summary>Reports only the meshes that enter somewhere below one node.</summary>
    internal static void ListenForMeshesBelow(Node ancestor, Action<MeshInstance3D> listener) => MeshListeners.Add(ancestor, listener);

    internal static void StopListeningBelow(Node ancestor) => MeshListeners.Remove(ancestor);

    private static void OnEntered(Node node)
    {
        Entered?.Invoke(node);
        if (MeshListeners.Count == 0 || node is not MeshInstance3D mesh) return;
        for (var ancestor = node.GetParent(); ancestor is not null; ancestor = ancestor.GetParent())
            if (MeshListeners.TryGetValue(ancestor, out var listener)) listener(mesh);
    }
}
