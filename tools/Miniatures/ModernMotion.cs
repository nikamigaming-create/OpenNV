using Godot;
using System.Text.Json;

internal sealed class ModernMotion
{
    internal readonly HavokSkeleton Rig;
    internal readonly HavokClip Idle, Walk;
    internal readonly string DefaultPose, WalkForward;
    internal readonly int[] Feet;

    internal ModernMotion(Archives assets, bool fallout, bool female)
    {
        const string actor = @"meshes\actors\character\";
        string skeleton = actor + (fallout ? @"characterassets\skeleton.hkx" : @"character assets\skeleton.hkx");
        string prefix = actor + @"animations\" + (fallout ? @"mt\neutral\" : "") +
            (female ? @"female\" : fallout ? "" : @"male\");
        DefaultPose = prefix + (fallout ? "posea_idle1.hkx" : "mt_idle.hkx");
        WalkForward = prefix + (fallout ? "walkforward.hkx" : "mt_walkforward.hkx");
        Rig = new(new HavokPack(assets.Read(skeleton)));
        Idle = new(new HavokPack(assets.Read(DefaultPose)), Rig);
        Walk = new(new HavokPack(assets.Read(WalkForward)), Rig);
        string[] feet = fallout ? ["LLeg_Foot", "RLeg_Foot"] : ["NPC L Foot [Lft ]", "NPC R Foot [Rft ]"];
        Feet = feet.Select(n => Rig.Bones[n]).ToArray();
    }

    internal static void Audit(string master)
    {
        bool fallout = Path.GetFileName(master).Equals("Fallout4.esm", StringComparison.OrdinalIgnoreCase);
        using var assets = new Archives(master);
        foreach (bool female in new[] { false, true })
        {
            var source = new ModernMotion(assets, fallout, female);
            foreach (bool moving in new[] { false, true })
            {
                var clip = moving ? source.Walk : source.Idle;
                var pose = new Transform3D[source.Rig.Names.Length];
                var low = new Vector3(float.PositiveInfinity, float.PositiveInfinity, float.PositiveInfinity);
                var high = -low;
                float peak = 0, step = 0, max = 0;
                Vector3? previous = null;
                var feet = new float[clip.Frames];
                for (int k = 0; k < clip.Frames; ++k)
                {
                    clip.Sample(clip.Duration * k / (clip.Frames - 1), pose);
                    foreach (var t in pose)
                    {
                        if (!t.IsFinite() || t.Basis.Determinant() <= 0) throw new InvalidDataException("Non-finite actor pose");
                        max = Math.Max(max, t.Origin.Length());
                    }
                    var point = pose[source.Feet[0]].Origin;
                    var other = pose[source.Feet[1]].Origin;
                    low = low.Min(point);
                    high = high.Max(point);
                    if (previous.HasValue) step = Math.Max(step, point.DistanceTo(previous.Value));
                    previous = point;
                    feet[k] = Math.Min(point.Z, other.Z);
                    peak = Math.Max(peak, Math.Abs(point.Y - other.Y));
                }
                GD.Print("Motion " + JsonSerializer.Serialize(new
                {
                    skeleton = source.Rig.Root,
                    bones = pose.Length,
                    female,
                    moving,
                    source = moving ? source.WalkForward : source.DefaultPose,
                    frames = clip.Frames,
                    seconds = clip.Duration,
                    blocks = clip.BlockCount,
                    ignoredScalars = clip.ScalarTracks,
                    displacement = clip.Displacement?.Y,
                    max,
                    step,
                    peak,
                    travel = high.Y - low.Y,
                    ankleMin = feet.Min(),
                    ankleMax = feet.Max()
                }));
            }
        }
    }
}
