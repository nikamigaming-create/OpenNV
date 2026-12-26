using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>One kind of thing that stands somewhere in a country. Its shape is on the card once, however many of it there are.</summary>
internal sealed class NativeFarModel(string path, bool tree, FalloutFormKey form, FalloutFormKey first)
{
    internal string Path { get; } = path;
    internal bool Tree { get; } = tree;
    internal FalloutFormKey Form { get; } = form;
    /// <summary>A tree grows after the one that stands somewhere; all of this kind have grown alike.</summary>
    internal FalloutFormKey First { get; } = first;

    // Made on another thread, and only looked at once all of them are.
    /// <summary>Nothing for a model without anything in it that can be seen.</summary>
    internal ArrayMesh? Shape { get; set; }
    /// <summary>What it keeps the sun away with.</summary>
    internal NativeRayShape? Solid { get; set; }
    /// <summary>How far the shape reaches from the point it stands on.</summary>
    internal float Extent { get; set; }
}
