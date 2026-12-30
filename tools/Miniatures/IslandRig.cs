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
    private readonly List<(int Bone, IslandTrack Track, Transform3D Bind)> tracks = [];
    private readonly List<(MeshInstance3D Piece, int Bone, Transform3D Offset)> rigid = [];
    private readonly Dictionary<string, float> tags = new(StringComparer.OrdinalIgnoreCase);
    internal readonly Node3D Root = new();
    internal float Stride { get; private set; }
    internal float Period => tags["WalkForward: Loop Stop"] - tags["WalkForward: Loop Start"];
    internal float IdleDuration => tags["Idle: Stop"] - tags["Idle: Start"];

    internal IslandRig(MorrowindArt art, IslandRecords records, IslandRecords.Item npc, float scale)
    {
        Root.AddChild(skeleton);
        try
        {
            var race = records.Races[npc.Race];
            int sex = npc.Female ? 1 : 0;
            if (race.Beast || npc.Model != "") throw new NotSupportedException("Alternate skeleton");
            var (nodes, roots) = art.Parse(npc.Female ? "base_anim_female.nif" : "base_anim.nif");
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
                if (b.Controller >= 0)
                {
                    var track = nodes[nodes[b.Controller].Data].Track ?? throw new InvalidDataException("Missing joint keys");
                    tracks.Add((bone, track, b.Local));
                }
                foreach (int j in b.Children) Bone(j, bone);
            }
            foreach (int root in roots) Bone(root, -1);
            foreach (var b in nodes.Where(b => b.Events != null))
                foreach (var e in b.Events!)
                    foreach (string tag in e.Key.Split(['\r', '\n'], StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                        tags.TryAdd(tag, e.Time);
            var pelvis = tracks.Single(t => t.Bone == bones["Bip01"]);
            var delta = pelvis.Track.Pose(tags["WalkForward: Loop Stop"], pelvis.Bind).Origin -
                pelvis.Track.Pose(tags["WalkForward: Loop Start"], pelvis.Bind).Origin;
            Stride = new Vector2(delta.X, delta.Y).Length() * race.Widths[sex] * scale;
            if (!(Stride > 0 && Period > 0 && IdleDuration > 0)) throw new InvalidDataException("Missing gait");
            skeleton.Scale = new Vector3(race.Widths[sex], race.Widths[sex], race.Heights[sex]) * scale;

            var outfit = new Dictionary<int, string> { [0] = npc.Head, [1] = npc.Hair };
            foreach (var item in records.Body.Values.Where(b => b.Skin && b.Race.Equals(npc.Race, StringComparison.OrdinalIgnoreCase)
                && (!b.Female || npc.Female)).OrderBy(b => b.Female))
                for (int i = 2; i < skin.Length; i++)
                    if (skin[i] == item.Slot) outfit[i] = item.Id;
            foreach (var inventory in new[] { records.Clothes, records.Armor })
                foreach (var id in npc.Gear)
                {
                    if (!inventory.TryGetValue(id, out var gear)) continue;
                    foreach (int part in gear.MaleParts.Keys.Union(gear.FemaleParts.Keys))
                    {
                        if (part is 10 or 25) continue;
                        if (part == 0) outfit.Remove(1);
                        var choice = npc.Female ? gear.FemaleParts.GetValueOrDefault(part) : null;
                        outfit[part] = string.IsNullOrEmpty(choice) ? gear.MaleParts.GetValueOrDefault(part, "") : choice;
                    }
                }
            if (!outfit.TryGetValue(3, out var chest) || !outfit.TryGetValue(4, out var lower) ||
                records.Body[chest].Skin || records.Body[lower].Skin && !outfit.ContainsKey(5))
                throw new NotSupportedException("Unresolved clothing");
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
        var (parts, roots) = art.Parse(model);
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
            if (node.Skin >= 0)
            {
                var instance = parts[node.Skin];
                var links = parts[instance.Data].Bones!;
                var binding = new Skin();
                var indices = new int[data.Points.Length * 4];
                var weights = new float[indices.Length];
                for (int j = 0; j < links.Count; j++)
                {
                    binding.AddBind(bones[parts[instance.Children[j]].Name], links[j].Bind);
                    foreach (var (v, w) in links[j].Weights)
                    {
                        if (w <= 0) continue;
                        int slot = 4 * v;
                        while (slot < 4 * v + 4 && weights[slot] != 0) slot++;
                        if (slot == 4 * v + 4) throw new InvalidDataException("Excess joint weights");
                        indices[slot] = j;
                        weights[slot] = w;
                    }
                }
                arrays[(int)Mesh.ArrayType.Bones] = indices;
                arrays[(int)Mesh.ArrayType.Weights] = weights;
                piece.Skin = binding;
                piece.Skeleton = "..";
            }
            else rigid.Add((piece, bone, mirror ? new Transform3D(Basis.FlipX, Vector3.Zero) * transform : transform));
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            piece.Mesh = mesh;
        }
        foreach (int root in roots) Visit(root, Transform3D.Identity);
    }

    internal void Sample(bool moving, float elapsed)
    {
        float t = moving ? tags["WalkForward: Loop Start"] + elapsed % Period : tags["Idle: Start"] + elapsed % IdleDuration;
        foreach (var (bone, track, rest) in tracks)
        {
            var pose = track.Pose(t, rest);
            if (bone == bones["Bip01"]) pose.Origin = new(0, 0, pose.Origin.Z);
            skeleton.SetBonePose(bone, pose);
        }
        foreach (var (piece, bone, offset) in rigid) piece.Transform = skeleton.GetBoneGlobalPose(bone) * offset;
    }
}
