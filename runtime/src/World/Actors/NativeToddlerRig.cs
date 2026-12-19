using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

// The installed cohort has first-person toddler clips but no matching world
// gait. Fit the authored garment to the same bones used by the player's
// hands, child face, lighting, shadow and hit volumes. No extra actor or
// collision controller is introduced.
internal sealed class NativeToddlerRig
{
    private const string Suit = "res://assets/player/play_suit.glb";
    private readonly Skeleton3D _bones;
    private readonly record struct Joint(int Id, int Parent, Basis Rest, Vector3 Position);
    private readonly record struct Side(int Sign, Joint Thigh, Joint Knee, Joint Foot,
        Joint Upper, Joint Elbow, Joint Wrist);
    private readonly Joint _pelvis, _waist, _chest, _neck, _neckTop, _head;
    private readonly Side _left, _right;
    private float _cycle, _energy, _clock;
    private Vector3 _direction = Vector3.Forward;
    internal MeshInstance3D Garment { get; }

    internal NativeToddlerRig(RuntimeNativeNifSkeleton source)
    {
        _bones = source.Node;
        var scene = GD.Load<PackedScene>(Suit) ?? throw new FileNotFoundException("Missing play suit.", Suit);
        var tailor = scene.Instantiate();
        try
        {
            var pattern = tailor.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
            var skin = pattern.Skin ?? throw new InvalidDataException("Garment is missing its authored skin.");
            var joints = new Dictionary<string, Joint>();
            var fitted = new Skin();
            for (int binding = 0; binding < skin.GetBindCount(); binding++)
            {
                var name = skin.GetBindName(binding).ToString();
                var bone = name switch
                {
                    "Hip" => "Pelvis", "Waist" => "Spine", "Chest" => "Spine2", "Collar" => "Neck",
                    "ThighL" or "ThighR" => name[^1] + " Thigh",
                    "KneeL" or "KneeR" => name[^1] + " Calf",
                    "FootL" or "FootR" => name[^1] + " Foot",
                    "UpperL" or "UpperR" => name[^1] + " UpperArm",
                    "ElbowL" or "ElbowR" => name[^1] + " Forearm",
                    "WristL" or "WristR" => name[^1] + " Hand",
                    _ => throw new InvalidDataException("Unknown garment joint " + name)
                };
                var joint = Resolve(bone, skin.GetBindPose(binding).AffineInverse().Origin);
                joints.Add(name, joint);
                fitted.AddBind(joint.Id, new Transform3D(joint.Rest, joint.Position).AffineInverse());
            }
            _pelvis = joints["Hip"]; _waist = joints["Waist"]; _chest = joints["Chest"]; _neck = joints["Collar"];
            _neckTop = Resolve("Neck1", _neck.Position + Vector3.Up * .021f);
            _head = Resolve("Head", new(0, 1.501f, -.041f));
            _left = Limb("L", -1); _right = Limb("R", 1);
            Garment = new MeshInstance3D
            {
                Name = "PlaySuit", Mesh = pattern.Mesh, Skeleton = "..", Skin = fitted,
                CustomAabb = new(new(-1.1f, -.2f, -1), new(2.2f, 2.3f, 2))
            };
            FinishCloth(Garment);
            _bones.AddChild(Garment);
            Side Limb(string side, int sign) => new(sign, joints["Thigh" + side], joints["Knee" + side],
                joints["Foot" + side], joints["Upper" + side], joints["Elbow" + side], joints["Wrist" + side]);
            Joint Resolve(string name, Vector3 position)
            {
                var id = source.BoneIndex("Bip01 " + name);
                return new(id, _bones.GetBoneParent(id), _bones.GetBoneGlobalRest(id).Basis.Orthonormalized(), position);
            }
        }
        finally { tailor.Free(); }
    }

    private static void FinishCloth(MeshInstance3D cloth)
    {
        var weave = new Shader { Code = """
            shader_type spatial;
            render_mode diffuse_burley, specular_schlick_ggx;
            uniform vec4 dye : source_color;
            uniform float rough;
            float pulp(vec2 p) {
                vec3 p3 = fract(p.xyx * vec3(.1031, .0973, .1031));
                p3 += dot(p3, p3.yzx + 33.33);
                return fract((p3.x + p3.y) * p3.z);
            }
            void fragment() {
                vec2 yarn = UV * 95.0;
                float fade = 1.0 - smoothstep(.16, .67, length(fwidth(yarn)));
                float diagonal = sin(6.28318 * (yarn.x + .63 * yarn.y));
                float cross_thread = sin(6.28318 * yarn.y);
                float warp = fade * (.075 * diagonal + .065 * cross_thread);
                float wear = (.046 * (pulp(floor(yarn*.24)) - .5)) *
                    (1.0 - smoothstep(.65, 2.5, length(fwidth(yarn))));
                float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
                ALBEDO = dye.rgb * (1.0 + warp + wear - .17 * rim);
                ROUGHNESS = clamp(rough + warp, .45, 1.0);
                RIM = .15;
                RIM_TINT = .78;
            }
            """ };
        for (var surface = 0; surface < cloth.Mesh.GetSurfaceCount(); surface++)
        {
            if (cloth.GetActiveMaterial(surface) is not StandardMaterial3D source || source.Metallic > .1f) continue;
            var material = new ShaderMaterial { Shader = weave };
            material.SetShaderParameter("dye", source.AlbedoColor);
            material.SetShaderParameter("rough", source.Roughness);
            cloth.SetSurfaceOverrideMaterial(surface, material);
        }
    }

    private void Place(in Joint joint, Vector3 position, Basis turn, float size = 1f)
    {
        var target = new Transform3D((turn * joint.Rest).Scaled(Vector3.One * size), position);
        var local = _bones.GetBoneGlobalPose(joint.Parent).AffineInverse() * target;
        _bones.SetBonePose(joint.Id, local);
    }

    private Basis Swing(in Joint joint, in Joint end, Vector3 segment)
    {
        var rest = _bones.GetBoneGlobalRest(end.Id).Origin - _bones.GetBoneGlobalRest(joint.Id).Origin;
        return new Basis(new Quaternion(rest.Normalized(), segment.Normalized()));
    }

    internal void Advance(double delta, Vector3 velocity, bool grounded)
    {
        float dt = (float)delta;
        _clock = (_clock + dt) % (Mathf.Tau * 60);
        velocity.Y = 0;
        var speed = velocity.Length();
        if (speed > .04f) _direction = velocity.Normalized();
        _energy = Mathf.MoveToward(_energy, Mathf.Clamp(speed / 1.4f, 0, 1), dt * 7);
        // One foot is planted for the first half of each stride. Advancing
        // phase from travelled distance avoids a walk cycle while blocked.
        _cycle = (_cycle + speed * dt / .84f) % 1f;
        var step = _cycle * Mathf.Tau;
        float rolling = Mathf.Sin(step) * _energy;
        float walking = Mathf.Cos(step) * _energy;
        float breathing = Mathf.Sin(3 * _clock);
        Vector3 shift = new(-.042f * rolling + .007f * Mathf.Sin(2 * _clock),
            -.025f - .021f * _energy + .013f * rolling * rolling,
            -.015f * _energy);
        var tilt = new Basis(Vector3.Back, .055f * rolling) * new Basis(Vector3.Up, .11f * walking);
        var lean = new Basis(Vector3.Right, -.038f - _energy * .09f + .012f * breathing) *
            new Basis(Vector3.Back, .068f * rolling) * new Basis(Vector3.Up, -.106f * walking);
        var hip = _pelvis.Position + shift;
        var chest = hip + lean * (_chest.Position - _pelvis.Position) + Vector3.Up * (.004f * breathing);
        Place(_pelvis, hip, tilt);
        Place(_waist, hip + tilt * (_waist.Position - _pelvis.Position), tilt.Slerp(lean, .45f));
        Place(_chest, chest, lean);
        var neck = chest + lean * (_neck.Position - _chest.Position);
        var gaze = new Basis(Vector3.Up, .056f * Mathf.Sin(_clock * 1.78f) + walking * .07f) *
            new Basis(Vector3.Right, .018f + .025f * breathing) * new Basis(Vector3.Back, .035f * rolling);
        Place(_neck, neck, lean, 1.2f);
        Place(_neckTop, neck + gaze * (_neckTop.Position - _neck.Position), gaze, 1.34f);
        Place(_head, neck + gaze * (_head.Position - _neck.Position),
            gaze, 1.89f);
        Stride(_left, hip, chest, tilt, lean, grounded);
        Stride(_right, hip, chest, tilt, lean, grounded);
    }

    private void Stride(in Side side, Vector3 hip, Vector3 chest, Basis tilt, Basis lean, bool grounded)
    {
        var phase = (_cycle + (side.Sign == 1 ? .5f : 0)) % 1;
        var stride = phase * Mathf.Tau;
        var progress = Mathf.Clamp((phase - .5f) * 2, 0, 1);
        var lift = Mathf.Sin(progress * Mathf.Pi);
        float amplitude = _energy;
        var planted = phase < .5f ? .21f - phase * .84f : -.21f * Mathf.Cos(progress * Mathf.Pi);
        var thigh = hip + tilt * (side.Thigh.Position - _pelvis.Position);
        var ankle = side.Foot.Position + Vector3.Right * (side.Sign * .034f) +
            _direction * (amplitude * planted) + Vector3.Up * (grounded ? .104f * amplitude * lift : .115f);
        // Two-link solve with a forward knee and a little toe-out.
        var upper = side.Thigh.Position.DistanceTo(side.Knee.Position);
        var lower = side.Knee.Position.DistanceTo(side.Foot.Position);
        var axis = (ankle - thigh).Normalized();
        float reach = Mathf.Clamp(thigh.DistanceTo(ankle), Math.Abs(upper - lower) + .001f, upper + lower - .001f);
        ankle = thigh + axis * reach;
        float along = (upper * upper - lower * lower + reach * reach) / (2 * reach);
        var pole = (Vector3.Forward + Vector3.Right * (.19f * side.Sign)).Slide(axis).Normalized();
        var knee = thigh + axis * along + pole * Mathf.Sqrt(Mathf.Max(0, upper * upper - along * along));
        Place(side.Thigh, thigh, Swing(side.Thigh, side.Knee, knee - thigh));
        Place(side.Knee, knee, Swing(side.Knee, side.Foot, ankle - knee));
        Place(side.Foot, ankle, new Basis(Vector3.Up, -.156f * side.Sign) *
            new Basis(Vector3.Right, -.165f * lift * amplitude * Mathf.Cos(Mathf.Pi * progress)));

        // Arms lift to balance. The hand inherits the forearm's rotation and
        // retains its actual finger hierarchy, so the cuff follows the wrist.
        var shoulder = chest + lean * (side.Upper.Position - _chest.Position);
        var arm = new Vector3(side.Sign * (.32f + amplitude * .50f), -.87f,
            -.13f - .11f * amplitude + amplitude * .39f * Mathf.Cos(stride)).Normalized();
        var elbow = shoulder + lean * arm * side.Upper.Position.DistanceTo(side.Elbow.Position);
        var forearm = new Vector3(side.Sign * (.038f + .18f * amplitude), -.715f + amplitude * .92f,
            -.451f - .217f * amplitude + .13f * Mathf.Sin(_clock * 2.4f + side.Sign)).Normalized();
        var wrist = elbow + lean * forearm * side.Elbow.Position.DistanceTo(side.Wrist.Position);
        Place(side.Upper, shoulder, Swing(side.Upper, side.Elbow, elbow - shoulder));
        var swing = Swing(side.Elbow, side.Wrist, wrist - elbow);
        Place(side.Elbow, elbow, swing);
        Place(side.Wrist, wrist, swing, 1.08f);
    }
}
