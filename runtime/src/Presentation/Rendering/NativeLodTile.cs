using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>One loaded tile of the distant land: the ground, and the buildings and rocks that were shipped to stand on it.</summary>
internal sealed class NativeLodTile(Node3D root, Node3D? land, Node3D? things)
{
    internal Node3D Root { get; } = root;
    internal Part Land { get; } = new(land, NativeRayScene.Far);
    internal Part Things { get; } = new(things, NativeRayScene.Horizon);
    internal bool Shown => Land.Shown || Things.Shown;
    internal void MeetRays() { Land.MeetRays(); Things.MeetRays(); }

    /// <summary>One tile taking over from another draws exactly the grains that the other has already given up.</summary>
    internal sealed class Part(Node3D? node, byte kind)
    {
        private const float FadeSeconds = .7f;
        private readonly ShaderMaterial[] _surfaces = node is null ? [] : [.. node.FindChildren("*", "", true, false).OfType<MeshInstance3D>()
            .SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial)).OfType<ShaderMaterial>()
            .Where(material => material.ResourceName == NativeNifLodMaterial.ResourceIdentity).Distinct()];
        private float _share; private bool _wanted;
        internal bool Loaded => node is not null;
        /// <summary>The looks that need the pictures of the full land.</summary>
        internal IEnumerable<ShaderMaterial> Painted => _surfaces.Where(surface => surface.Shader == NativeNifLodMaterial.GroundShader);
        internal bool Shown => node is not null && (_wanted || _share > 0);

        /// <summary>Lets rays meet this from now on. Needed each time it enters the scene.</summary>
        internal void MeetRays() { if (node is not null) NativeRayScene.Admit(node, kind, _wanted); }

        /// <summary>Shows or hides this, and says whether it takes time to.</summary>
        internal bool Want(bool wanted, bool atOnce)
        {
            if (node is null || _wanted == wanted) return false;
            _wanted = wanted; if (atOnce) _share = wanted ? 1 : 0;
            Draw();
            return !atOnce;
        }

        /// <summary>Goes on dissolving, and says whether it has come to its end.</summary>
        internal bool Advance(float seconds)
        {
            _share = Mathf.MoveToward(_share, _wanted ? 1 : 0, seconds / FadeSeconds); Draw();
            return _share == (_wanted ? 1 : 0);
        }

        private void Draw()
        {
            node!.Visible = Shown;
            NativeRayScene.Show(node, _wanted);
            var grains = _wanted ? new Vector2(0, _share) : new Vector2(1 - _share, 1);
            foreach (var surface in _surfaces) surface.SetShaderParameter("shown", grains);
        }
    }
}
