using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Moves the original assembly under the same frame clock as the source scenery or item.</summary>
internal sealed partial class ClassicInteriorAssembly : Node3D
{
    private readonly List<(Node3D Part, Transform3D Neutral, ClassicMovingPart Motion)> _parts = [];
    private ShaderMaterial? _sheet;
    private int _frames;
    private IReadOnlyList<float>? _travel;

    internal void SetTravel(IReadOnlyList<float> travel, int frames)
    {
        if (_travel is not null || frames < 2 || travel.Count != frames || travel[0] != 0 || travel[^1] != 1 ||
            travel.Any(value => !float.IsFinite(value)) ||
            travel.Zip(travel.Skip(1)).Any(pair => pair.First >= pair.Second))
            throw new InvalidDataException("Travel must have one increasing position per source pose, from closed to open.");
        _travel = travel;
    }

    // Oscillating scenery returns to the neutral pose across the last-to-first
    // source frame. Door travel keeps its separate monotonicity contract.
    internal void SetCycle(IReadOnlyList<float> poses, int frames)
    {
        if (_travel is not null || frames < 3 || poses.Count != frames || poses[0] != 0 || poses[^1] == 0 ||
            poses.Any(value => !float.IsFinite(value) || Math.Abs(value) > 1) ||
            poses.Zip(poses.Skip(1)).Any(pair => pair.First == pair.Second))
            throw new InvalidDataException("A cycle needs finite, distinct positions per successive source frame.");
        _travel = poses;
    }

    internal bool HasMotion => _parts.Count > 0 || _sheet is not null;

    internal void AddPart(Node3D part, ClassicMovingPart motion)
    {
        if (!float.IsFinite(motion.X + motion.Y + motion.Z + motion.Pitch + motion.Yaw + motion.Roll +
            motion.HingeX + motion.HingeY + motion.HingeZ))
            throw new InvalidDataException("Assembly articulation is non-finite.");
        _parts.Add((part, part.Transform, motion));
    }

    internal void Pose(int frame, int frames)
    {
        if (frame < 0 || frame >= frames || HasMotion && frames < 2 || _frames != 0 && frames != _frames)
            throw new InvalidDataException("Source frame is incompatible with the interior assembly.");
        _frames = frames;
        var extension = _travel?[frame] ?? (frames <= 1 ? 0 : frame / (float)(frames - 1));
        foreach (var (part, rest, motion) in _parts)
        {
            var pivot = new Vector3(motion.HingeX, motion.HingeY, motion.HingeZ);
            var turn = Basis.FromEuler(new Vector3(motion.Pitch, motion.Yaw, motion.Roll) * (extension * Mathf.Pi / 180));
            var travel = new Vector3(motion.X, motion.Y, motion.Z) * extension;
            part.Transform = new Transform3D(turn, pivot - turn * pivot + travel) * rest;
        }
        _sheet?.SetShaderParameter("phase", frame / (float)frames);
        SetMeta("source_pose", frame);
    }

    private static readonly Shader Spillway = new() { Code = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform float phase;
        varying float flow;
        void vertex() {
            flow = UV.y;
            VERTEX.z += .014*sin(52.*UV.x+6.283*phase)*UV.y + .17*UV.y*(1.-UV.y);
        }
        void fragment() {
            float lane = .5 + .5*sin(44.*UV.x + 1.7*sin(21.*UV.x));
            float drops = .5 + .5*sin(6.283*(flow*6.-phase) + 32.*lane);
            float ripple = .5 + .5*sin(6.283*(flow*3.-phase)+2.3*sin(UV.x*26.));
            float foam = smoothstep(.82,1.,flow + .03*drops);
            vec3 water = mix(vec3(.14,.074,.019),vec3(.48,.334,.15),.42*lane+.28*ripple+.30*foam);
            ALBEDO = water;
            NORMAL = normalize(NORMAL+vec3(.23*lane-.11,.23*drops-.12,0.));
            ROUGHNESS = .16 + .28*foam;
            SPECULAR = .69;
            ALPHA = (.46+.22*lane+.15*drops+.12*foam)*smoothstep(0.,.09,min(UV.x,1.-UV.x));
        }
        """ };

    internal void BindWater(Node3D mount)
    {
        _sheet = new ShaderMaterial { Shader = Spillway };
        mount.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(.98f, 3.54f), SubdivideWidth = 27, SubdivideDepth = 9 }),
            Position = new(0, -1.765f, .369f),
            MaterialOverride = _sheet,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        });
    }
}
