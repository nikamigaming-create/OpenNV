using Godot;
using System.Text;
using static System.Buffers.Binary.BinaryPrimitives;
using Row = OblivionRecords.Row;

// This is an observation of the initial master. Leveled templates, packages
// and quest-driven equipment require gameplay state that this camera lacks.
internal sealed class ModernCast(bool fallout)
{
    internal readonly OblivionRecords Records = new();
    internal static bool Uses(string type) => type is "NPC_" or "RACE" or "OTFT" or "ARMO" or "ARMA" or "CLFM" or "HDPT";
    private HashSet<string>? damageParts;
    internal static bool LocalAppearance(ReadOnlySpan<byte> stats, ReadOnlySpan<byte> table, bool isFallout)
    {
        // Template bits select groups, not the entire NPC. We need traits
        // (0) and inventory (8). In FO4 check both flags and per-group links.
        int at = isFallout ? 14 : 18;
        if (stats.Length < at + 2 || (ReadUInt16LittleEndian(stats[at..]) & 0x101) != 0) return false;
        if (!isFallout) return true;
        return table.Length == 13 * 4 && ReadUInt32LittleEndian(table) == 0 && ReadUInt32LittleEndian(table[32..]) == 0;
    }

    internal static void Fixture()
    {
        byte[] info = new byte[20], table = new byte[52];
        info[14] = 2;
        table[4] = 5;
        if (!LocalAppearance(info, table, true) || LocalAppearance(info, table.AsSpan(1), true))
            throw new InvalidDataException("Template group boundaries");
        table[32] = 1;
        if (LocalAppearance(info, table, true)) throw new InvalidDataException("Template inventory ignored");
        info[18] = 1;
        if (LocalAppearance(info, [], false)) throw new InvalidDataException("Template traits ignored");
    }
    internal readonly Dictionary<bool, ModernMotion> Motions = new();
    internal sealed record Part(string File, bool Blend);
    private static string FileName(ReadOnlySpan<byte> bytes) =>
        Archives.Key("meshes", Encoding.Latin1.GetString(bytes).TrimEnd('\0'));

    private static uint Mask(Row record)
    {
        var field = record.Data("BOD2");
        if (field.IsEmpty) field = record.Data("BODT");
        return field.Length >= 4 ? ReadUInt32LittleEndian(field) : throw new InvalidDataException("No body mask");
    }

    private List<Part> Outfit(Row npc, Row race, bool female)
    {
        uint torso = fallout ? 8u : 4u, hands = fallout ? 0x30u : 8u;
        uint required = hands | (fallout ? 0u : 0x80u);
        var clothing = new List<Part>();
        uint covered = 0;
        void Armor(uint form, bool bare)
        {
            var armor = Records.Require(form, "ARMO");
            uint mask = Mask(armor);
            if (!bare && (covered & mask) != 0) throw new InvalidDataException("Overlapping outfit slots");
            int initial = clothing.Count;
            foreach (uint link in armor.List("MODL"))
            {
                var addon = Records.Require(link, "ARMA");
                if (addon.Form("RNAM") != race.Id && !addon.List("MODL").Contains(race.Id)) continue;
                uint slots = Mask(addon);
                if (bare && ((slots & required & ~covered) == 0 || (slots & torso) != 0)) continue;
                var bytes = addon.Data(female ? "MOD3" : "MOD2");
                if (bytes.IsEmpty) throw new InvalidDataException($"Missing outfit model {link:x8}");
                var flags = addon.Data("DNAM");
                string path = FileName(bytes);
                bool blend = !fallout && flags.Length >= 4 && (flags[female ? 3 : 2] & 2) != 0 &&
                    path.EndsWith("_1.nif", StringComparison.OrdinalIgnoreCase);
                clothing.Add(new(path, blend));
                if (bare) covered |= slots;
            }
            if (!bare)
            {
                if (clothing.Count == initial) throw new InvalidDataException($"No race-compatible add-on for {armor.Name}");
                covered |= mask;
            }
        }
        var list = Records.Require(npc.Form("DOFT"), "OTFT").Data("INAM");
        if (list.Length % 4 != 0) throw new InvalidDataException("Invalid outfit");
        for (int p = 0; p < list.Length; p += 4) Armor(ReadUInt32LittleEndian(list[p..]), false);
        if ((covered & torso) == 0) throw new InvalidDataException("No equipped torso");
        if ((covered & required) != required)
            Armor(npc.Data("WNAM").IsEmpty ? race.Form("WNAM") : npc.Form("WNAM"), true);
        if ((covered & required) != required) throw new InvalidDataException("Incomplete outfit");
        return clothing;
    }

    internal ModernResident Create(Archives archive, Landscape world, Landscape.Placement actor)
    {
        var npc = Records.Require(actor.Base, "NPC_");
        var config = npc.Data("ACBS", fallout ? 20 : 24);
        bool female = (config[0] & 1) != 0;
        if ((!npc.Data("TPLT").IsEmpty || !npc.Data("TPTA").IsEmpty) && !LocalAppearance(config, npc.Data("TPTA"), fallout))
            throw new InvalidDataException("Inherited actor traits or equipment");
        var race = Records.Require(npc.Form("RNAM"), "RACE");
        var models = race.Where(f => f.Signature == "ANAM").ToArray();
        if (models.Length != 2) throw new InvalidDataException("Unknown race skeletons");
        string skeleton = FileName(models[female ? 1 : 0].Data.Span);
        if (!skeleton.StartsWith(@"meshes\actors\character\", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"Non-character skeleton for {race.Name}");
        string prefix = fallout ? "Fallout4.esm" : "Skyrim.esm";
        string head = $@"meshes\actors\character\facegendata\facegeom\{prefix}\{actor.Base:x8}.nif";
        if (!archive.Contains(head)) throw new InvalidDataException("No precomputed face");
        var parts = Outfit(npc, race, female);
        var physical = race.Data("DATA");
        int heightOffset = (fallout ? 0 : 16) + (female ? 4 : 0);
        if (physical.Length < heightOffset + 4) throw new InvalidDataException("Missing race height");
        float scale = actor.Scale * ReadSingleLittleEndian(physical[heightOffset..]) * ReadSingleLittleEndian(npc.Data("NAM6", 4));
        float weight = fallout ? 1 : ReadSingleLittleEndian(npc.Data("NAM7", 4)) / 100f;
        if (!float.IsFinite(scale) || scale <= 0 || !float.IsFinite(weight) || weight < 0 || weight > 1)
            throw new InvalidDataException("Actor scale or weight");
        if (!Motions.TryGetValue(female, out var motion)) Motions.Add(female, motion = new ModernMotion(archive, fallout, female));
        var skin = new ModernSkin(motion.Rig) { Weight = weight, Initial = new Transform3D[motion.Rig.Names.Length] };
        motion.Idle.Sample(ModernResident.Start(actor.Reference, motion.Idle), skin.Initial);
        // FO4 HDPT type 7 stores the alternate damage cap, even in the
        // exported face of an intact character. Its membership comes from the master.
        if (fallout)
            skin.DamageParts = damageParts ??= Records.Data.Values.Where(r => r.Type == "HDPT" &&
                r.Data("PNAM").Length == 4 && r.Form("PNAM") == 7).Select(r => r.Name).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var rgb = npc.Data("QNAM");
        if (rgb.Length is 12 or 16)
            skin.SkinColor = new Vector3(ReadSingleLittleEndian(rgb), ReadSingleLittleEndian(rgb[4..]), ReadSingleLittleEndian(rgb[8..]));
        if (npc.Data("HCLF").Length == 4 && Records.Data.TryGetValue(npc.Form("HCLF"), out var color))
        {
            var c = color.Data("CNAM");
            if (c.Length == 4 && !fallout) skin.HairColor = Color.Color8(c[0], c[1], c[2]);
            if (c.Length == 4 && fallout && ReadSingleLittleEndian(c) is >= 0 and <= 1)
                skin.HairPalette = ReadSingleLittleEndian(c);
        }
        string tint = $@"textures\actors\character\facegendata\facetint\{prefix}\{actor.Base:x8}.dds";
        if (!fallout && archive.Contains(tint)) skin.TintMap = tint;
        var loader = new Scenery(archive, world.Paints, new(skeleton, 0, null)) { Character = skin };
        loader.ReadCharacterRig(skeleton);
        foreach (var part in parts)
        {
            if (part.Blend && weight < 1)
            {
                skin.Low = true;
                loader.ReadCharacterRig(part.File[..^5] + "0.nif");
                skin.Low = false;
            }
            loader.ReadCharacterRig(part.File);
            if (skin.Lighter.Count != 0) throw new InvalidDataException("Unused weight surfaces");
        }
        skin.Face = true;
        var mesh = loader.Load(head);
        if (!skin.Lowest.IsFinite()) throw new InvalidDataException("Missing weighted outfit vertices");
        var person = new ModernResident(npc.Name, actor, scale, motion, mesh, skin.Skin, skin.Lowest);
        GD.Print($"Actor assembled {actor.Reference:x8} {npc.Name} race={race.Name} parts={parts.Count} surfaces={mesh.GetSurfaceCount()} effectsSkipped={skin.Effects} damageParts={skin.DamageSkipped} pose=idle");
        return person;
    }
}

internal sealed class ModernResident
{
    internal readonly string Name;
    internal readonly Node3D Root;
    private readonly Skeleton3D skeleton = new();
    private readonly Transform3D[] pose;
    private readonly HavokClip idle;
    private float elapsed;
    internal readonly Vector3 Support;
    internal readonly float Sole;

    internal static float Start(uint form, HavokClip clip) => (form % 997) / 997f * clip.Duration;

    internal ModernResident(string name, Landscape.Placement actor, float scale, ModernMotion motion, ArrayMesh mesh, Skin skin, Vector3 low)
    {
        Name = name;
        pose = new Transform3D[motion.Rig.Names.Length];
        idle = motion.Idle;
        elapsed = Start(actor.Reference, idle);
        var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 4096);
        var p = actor.Position;
        var r = actor.Rotation;
        var rotation = Basis.FromEuler(new(-r.X, -r.Y, -r.Z), EulerOrder.Xyz);
        var point = rotation * low * scale;
        Support = new(p.X + point.X, p.Y + point.Y, p.Z);
        Sole = point.Z;
        Root = new Node3D { Transform = new(axis * rotation.Scaled(Vector3.One * scale), axis * new Vector3(p.X, p.Y, p.Z)) };
        Root.SetMeta("opennv_reference", actor.Reference);
        Root.AddChild(skeleton);
        // Sample supplies composed transforms. Bone indices are flat in this
        // presentation skeleton so no ancestor is applied a second time.
        for (int i = 0; i < pose.Length; ++i) skeleton.AddBone(motion.Rig.Names[i]);
        Advance(0);
        skeleton.AddChild(new MeshInstance3D
        {
            Mesh = mesh,
            Skin = skin,
            Skeleton = new NodePath("..")
        });
    }

    internal void Advance(float seconds)
    {
        elapsed = (elapsed + seconds) % idle.Duration;
        idle.Sample(elapsed, pose);
        for (int i = 0; i < pose.Length; ++i) skeleton.SetBonePose(i, pose[i]);
    }
}

public partial class Atlas
{
    private readonly Dictionary<uint, ModernResident> modern = [];
    private List<ModernResident> AddModern(Landscape world, Archives archive, Landscape.Placement[] actors, HashSet<Vector2I> wanted)
    {
        List<ModernResident> added = [];
        foreach (var (key, person) in modern.ToArray())
        {
            if (wanted.Contains(new(Mathf.FloorToInt(person.Root.Position.X), Mathf.FloorToInt(-person.Root.Position.Z)))) continue;
            sightNames.Remove(person.Root);
            bodySize.Remove(person.Root);
            person.Root.Visible = false;
            person.Root.QueueFree();
            modern.Remove(key);
        }
        var failures = new Dictionary<string, int>();
        foreach (var actor in actors)
        {
            if (world.Enabled(actor.Reference) != true || modern.ContainsKey(actor.Reference)) continue;
            try
            {
                var person = world.Cast!.Create(archive, world, actor);
                AddChild(person.Root);
                modern.Add(actor.Reference, person);
                added.Add(person);
                sightNames.Add(person.Root, person.Name);
            }
            catch (Exception e) when (e is InvalidDataException or NotSupportedException or ArgumentException or IOException or KeyNotFoundException)
            {
                failures[e.Message] = failures.GetValueOrDefault(e.Message) + 1;
            }
        }
        if (actors.Length > 0)
            GD.Print($"Initial actor poses {modern.Count} visible candidates, unsupported {failures.Values.Sum()} " +
                string.Join(", ", failures.Select(p => $"{p.Value} x {p.Key}")));
        return added;
    }

    private void SupportModern(List<ModernResident> arrivals, WalkSurface floors)
    {
        foreach (var resident in arrivals)
        {
            var p = resident.Support;
            float ground = Floor(new Vector3(p.X, 0, -p.Y) * Units, float.NaN) / Units;
            if (floors.Below(p, ground) is { } h)
            {
                float shift = h - p.Z - resident.Sole;
                resident.Root.Position += Vector3.Up * (shift / 4096);
                GD.Print($"Foot support {resident.Name} base={p.Z:F2} low={resident.Sole:F2} surface={h:F2} shift={shift:F2}");
            }
            else GD.Print($"Foot support unresolved {resident.Name}");
        }
    }
}
