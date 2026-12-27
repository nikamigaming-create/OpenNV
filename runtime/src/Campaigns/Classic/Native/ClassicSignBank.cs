using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Independent banks of real light geometry. Only their materials
/// vary with the script-owned frame. Mesh resources shared by other instances
/// stay untouched.</summary>
internal sealed class ClassicSignBank
{
    private sealed record Lamp(StandardMaterial3D Surface, int Bright, Color Albedo, float Energy);
    private readonly List<Lamp> _lamps = [];

    internal static ClassicSignBank Bind(Node3D model, ClassicSignFrames signal, int serial, float pixelsPerMetre)
    {
        var surfaces = new List<(MeshInstance3D Node, Transform3D Place, int Slot, StandardMaterial3D Material)>();
        void Visit(Node3D part, Transform3D parent)
        {
            var at = parent * part.Transform;
            if (part is MeshInstance3D { Mesh: ArrayMesh shape, Skin: null } mesh)
                for (int i = 0; i < shape.GetSurfaceCount(); ++i)
                    if (mesh.GetActiveMaterial(i) is StandardMaterial3D { EmissionEnabled: true } emitter)
                        surfaces.Add((mesh, at, i, emitter));
            foreach (var child in part.GetChildren().OfType<Node3D>()) Visit(child, at);
        }
        Visit(model, Transform3D.Identity);
        if (surfaces.Count != 1) throw new NotSupportedException("No unique emissive surface for the animated slice.");
        var (part, at, slot, material) = surfaces[0];
        var geometry = (ArrayMesh)part.Mesh;
        if (geometry.GetBlendShapeCount() != 0 || geometry.SurfaceGetPrimitiveType(slot) != Mesh.PrimitiveType.Triangles)
            throw new NotSupportedException("The animated slice does not have a static bank of lights.");
        using var arrays = geometry.SurfaceGetArrays(slot);
        var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
        if (order.Length == 0) order = [.. Enumerable.Range(0, points.Length)];
        var phase = signal.TrianglePhases(points, order, at, pixelsPerMetre);
        var bank = new ClassicSignBank();
        var local = NativeHold.Keep(new ArrayMesh());
        var count = geometry.GetSurfaceCount();
        for (int i = 0; i < count; ++i)
        {
            if (i != slot)
            {
                using var keep = geometry.SurfaceGetArrays(i);
                local.AddSurfaceFromArrays(geometry.SurfaceGetPrimitiveType(i), keep);
                local.SurfaceSetMaterial(local.GetSurfaceCount() - 1, part.GetActiveMaterial(i));
                continue;
            }
            foreach (var group in new[] { 0, 1, -1 })
            {
                var indices = new List<int>();
                for (int j = 0; j < phase.Length; j++)
                    if (phase[j] == group)
                    {
                        indices.Add(order[3 * j]);
                        indices.Add(order[3 * j + 1]);
                        indices.Add(order[3 * j + 2]);
                    }
                if (indices.Count == 0) continue;
                arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
                local.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
                var own = material;
                if (group != 0)
                {
                    own = NativeHold.Keep((StandardMaterial3D)material.Duplicate());
                    int bright = group == 1 ? 0 : 1;
                    own.SetMeta("source_lamp_serial", serial);
                    own.SetMeta("source_bright_frame", bright);
                    own.SetMeta("source_lamp_fps", signal.FramesPerSecond);
                    own.SetMeta("source_lamp_energy", own.EmissionEnergyMultiplier);
                    own.SetMeta("source_lamp_albedo", own.AlbedoColor);
                    bank._lamps.Add(new(own, bright, own.AlbedoColor, own.EmissionEnergyMultiplier));
                }
                local.SurfaceSetMaterial(local.GetSurfaceCount() - 1, own);
            }
        }
        if (bank._lamps.Count != 2) throw new InvalidDataException("An alternating lamp group was lost.");
        for (var i = 0; i < count; ++i) part.SetSurfaceOverrideMaterial(i, null);
        part.Mesh = local;
        GD.Print($"OPENNV_SIGN_LIGHTS serial={serial} sourceClusters={signal.Pulses.Count} firstFaces={phase.Count(p => p > 0)} secondFaces={phase.Count(p => p < 0)} constantFaces={phase.Count(p => p == 0)}");
        return bank;
    }

    internal void Show(int frame)
    {
        if (frame is not (0 or 1)) throw new InvalidDataException("The lamp frame is outside the two-position sequence.");
        foreach (var lamp in _lamps)
        {
            if (!GodotObject.IsInstanceValid(lamp.Surface)) throw new InvalidDataException("The sign lost a lamp surface.");
            var on = frame == lamp.Bright;
            lamp.Surface.EmissionEnergyMultiplier = on ? lamp.Energy : 0;
            lamp.Surface.AlbedoColor = on ? lamp.Albedo : (lamp.Albedo * .36f) with { A = lamp.Albedo.A };
        }
    }
}
