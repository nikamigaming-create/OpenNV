using Godot;

internal sealed class IslandRig
{
    private static readonly string[] slots = ["Head","Head","Neck","Chest","Groin","Groin",
        "Right Hand","Left Hand","Right Wrist","Left Wrist","Shield Bone","Right Forearm","Left Forearm",
        "Right Upper Arm","Left Upper Arm","Right Foot","Left Foot","Right Ankle","Left Ankle","Right Knee",
        "Left Knee","Right Upper Leg","Left Upper Leg","Right Clavicle","Left Clavicle","Weapon Bone","Tail"];
    private static readonly int[] skin = [0, 1, 2, 3, 4, -1, 5, 5, 6, 6, -1, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, -1, -1, -1, 14];
    private readonly Skeleton3D skeleton = new();
    private readonly Dictionary<string, int> bones = new(StringComparer.OrdinalIgnoreCase);
    private sealed record Cycle(float Start, float End, (int Bone, IslandTrack Track, Transform3D Bind)[] Tracks);
    private readonly Cycle stand, walk;
    private readonly int rootBone;
    private readonly List<(MeshInstance3D Piece, int Bone, Transform3D Offset)> rigid = [];
    private readonly List<(MeshInstance3D Piece, Vector3[] Points)> boots = [];
    internal readonly Node3D Root = new();
    internal float Stride { get; private set; }
    internal float Period => walk.End - walk.Start;
    internal float IdleDuration => stand.End - stand.Start;

    internal IslandRig(MorrowindArt art, IslandRecords records, IslandRecords.Item npc, float scale)
    {
        Root.AddChild(skeleton);
        try
        {
            var race = records.Races[npc.Race];
            int sex = npc.Female ? 1 : 0;
            // A specialist file can contain just one group (e.g. the female walk).
            // Resolve each group as a unit, using the common file for missing groups.
            string ordinary = race.Beast ? "base_animkna.nif" : npc.Female ? "base_anim_female.nif" : "base_anim.nif";
            string selected = string.IsNullOrWhiteSpace(npc.Model) ? ordinary : npc.Model;
            var (nodes, roots) = art.BodyFile(selected);
            void Bone(int index, int parent)
            {
                if (index < 0) return;
                var b = nodes[index];
                if (b.Kind != "NiNode" || b.Name == "Bounding Box") return;
                int bone = skeleton.GetBoneCount();
                skeleton.AddBone(b.Name.Replace(".", "_"));
                bones.Add(b.Name, bone);
                if (parent >= 0) skeleton.SetBoneParent(bone, parent);
                skeleton.SetBoneRest(bone, b.Local);
                skeleton.SetBonePose(bone, b.Local);
                foreach (int j in b.Children) Bone(j, bone);
            }
            foreach (int root in roots) Bone(root, -1);
            rootBone = bones["Bip01"];
            Cycle Resolve(string start, string stop)
            {
                foreach (string file in new[] { selected, ordinary, "base_anim.nif" }.Distinct(StringComparer.OrdinalIgnoreCase))
                {
                    var blocks = art.BodyFile(file).Blocks;
                    var tags = new Dictionary<string, float>(StringComparer.OrdinalIgnoreCase);
                    foreach (var b in blocks.Where(b => b.Events != null))
                        foreach (var e in b.Events!)
                            foreach (string tag in e.Key.Split(['\r', '\n'], StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                                tags.TryAdd(tag, e.Time);
                    if (!tags.TryGetValue(start, out var first)) continue;
                    if (!tags.TryGetValue(stop, out var last) || !(last > first))
                        throw new InvalidDataException($"Incomplete motion {start} in {file}");
                    var channels = new List<(int, IslandTrack, Transform3D)>();
                    foreach (var b in blocks)
                    {
                        if (b.Kind != "NiNode" || b.Controller < 0 || !bones.TryGetValue(b.Name, out int bone)) continue;
                        var controller = blocks[b.Controller];
                        if (controller.Kind != "NiKeyframeController" || controller.Data < 0 || blocks[controller.Data].Track is not { } track)
                            throw new InvalidDataException($"Missing joint keys {b.Name} in {file}");
                        channels.Add((bone, track, skeleton.GetBoneRest(bone)));
                    }
                    if (!channels.Any(c => c.Item1 == rootBone)) throw new InvalidDataException($"No root motion {file}");
                    return new(first, last, [.. channels]);
                }
                throw new InvalidDataException($"Missing motion {start}");
            }
            stand = Resolve("Idle: Start", "Idle: Stop");
            walk = Resolve("WalkForward: Loop Start", "WalkForward: Loop Stop");
            var pelvis = walk.Tracks.Single(t => t.Bone == rootBone);
            var delta = pelvis.Track.Pose(walk.End, pelvis.Bind).Origin - pelvis.Track.Pose(walk.Start, pelvis.Bind).Origin;
            Stride = new Vector2(delta.X, delta.Y).Length() * race.Widths[sex] * scale;
            if (!(Stride > 0 && Period > 0 && IdleDuration > 0)) throw new InvalidDataException("Missing gait");
            skeleton.Scale = new Vector3(race.Widths[sex], race.Widths[sex], race.Heights[sex]) * scale;

            var outfit = new Dictionary<int, string> { [0] = npc.Head, [1] = npc.Hair };
            foreach (var item in records.Body.Values.Where(b => b.Skin && b.Race.Equals(npc.Race, StringComparison.OrdinalIgnoreCase)
                && (!b.Female || npc.Female)).OrderBy(b => b.Female))
                for (int i = 2; i < skin.Length; i++)
                    if (skin[i] == item.Slot) outfit[i] = item.Id;
            records.Dress(npc, outfit);
            foreach (var (slot, id) in outfit)
            {
                if (string.IsNullOrEmpty(id)) continue;
                if (!bones.TryGetValue(slots[slot], out var bone)) throw new InvalidDataException($"Socket {slots[slot]}");
                Attach(art, records.Body[id].Model, bone, slots[slot].StartsWith("Left "));
            }
            Sample(false, 0);
        }
        catch { Root.Free(); throw; }
    }

    private void Attach(MorrowindArt art, string model, int bone, bool mirror)
    {
        var (parts, roots) = art.BodyFile(model);
        void Visit(int index, Transform3D parent)
        {
            if (index < 0) return;
            var node = parts[index];
            var transform = parent * node.Local;
            foreach (int child in node.Children) Visit(child, transform);
            if (node.Kind != "NiTriShape" || node.Hidden) return;
            var data = parts[node.Data];
            var mesh = new ArrayMesh();
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = data.Points;
            arrays[(int)Mesh.ArrayType.Index] = data.Indices.Reverse().ToArray();
            if (data.Normals.Length > 0) arrays[(int)Mesh.ArrayType.Normal] = data.Normals;
            if (data.UV.Length > 0) arrays[(int)Mesh.ArrayType.TexUV] = data.UV;
            var material = new StandardMaterial3D { CullMode = BaseMaterial3D.CullModeEnum.Disabled, Roughness = 1 };
            foreach (int prop in node.Properties)
            {
                var b = parts[prop];
                if (b.Source >= 0) material.AlbedoTexture = art.Texture(parts[b.Source].File);
                if (b.Alpha) material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor;
            }
            var piece = new MeshInstance3D { MaterialOverride = material };
            skeleton.AddChild(piece);
            bool weighted = node.Skin >= 0;
            if (weighted)
            {
                var instance = parts[node.Skin];
                var links = parts[instance.Data].Bones!;
                var binding = new Skin();
                var indices = new int[data.Points.Length * 8];
                var weights = new float[indices.Length];
                for (int j = 0; j < links.Count; j++)
                {
                    binding.AddBind(bones[parts[instance.Children[j]].Name], links[j].Bind);
                    foreach (var (v, w) in links[j].Weights)
                    {
                        if (w <= 0) continue;
                        int slot = 8 * v;
                        while (slot < 8 * v + 8 && weights[slot] != 0) slot++;
                        if (slot == 8 * v + 8) throw new InvalidDataException("Excess joint weights");
                        indices[slot] = j;
                        weights[slot] = w;
                    }
                }
                arrays[(int)Mesh.ArrayType.Bones] = indices;
                arrays[(int)Mesh.ArrayType.Weights] = weights;
                piece.Skin = binding;
                piece.Skeleton = "..";
            }
            else
            {
                rigid.Add((piece, bone, mirror ? new Transform3D(Basis.FlipX, Vector3.Zero) * transform : transform));
                if (skeleton.GetBoneName(bone) is "Right Foot" or "Left Foot") boots.Add((piece, data.Points));
            }
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: weighted ? Mesh.ArrayFormat.FlagUse8BoneWeights : 0);
            piece.Mesh = mesh;
        }
        foreach (int root in roots) Visit(root, Transform3D.Identity);
    }

    internal float? Sole()
    {
        float lowest = float.PositiveInfinity;
        foreach (var (piece, points) in boots)
        {
            var pose = skeleton.Transform * piece.Transform;
            foreach (var point in points) lowest = Math.Min(lowest, (pose * point).Z);
        }
        return float.IsFinite(lowest) ? lowest : null;
    }

    internal void Sample(bool moving, float elapsed)
    {
        var cycle = moving ? walk : stand;
        float t = cycle.Start + elapsed % (cycle.End - cycle.Start);
        foreach (var (bone, track, rest) in cycle.Tracks)
        {
            var pose = track.Pose(t, rest);
            if (bone == rootBone) pose.Origin = new(0, 0, pose.Origin.Z);
            skeleton.SetBonePose(bone, pose);
        }
        foreach (var (piece, bone, offset) in rigid) piece.Transform = skeleton.GetBoneGlobalPose(bone) * offset;
    }
}
