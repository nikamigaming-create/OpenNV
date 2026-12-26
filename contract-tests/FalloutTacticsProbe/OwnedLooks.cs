using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Tactics;

/// <summary>Goes through everything an installed game can show and says where its body comes from: ours, the owned game's, or nowhere yet. Fails for what nobody has written down.</summary>
internal static class OwnedLooks
{
    // Lights, starts and the like are only marks of the makers. The game shows nothing there.
    private static readonly HashSet<string> Unseen = new(StringComparer.Ordinal) { "Light", "WayPoint", "SpawnPoint", "Radiation", "EffectSpawn" };

    /// <summary>Everything that makes two people look different.</summary>
    private sealed record Appearance(string Sprite, string Armour, string Race, string Hand, TacticsDyes Dyes);

    /// <param name="Place">The mission it is in, or nothing for what comes out of a file of its own.</param>
    private sealed record Use(string Sprite, string? Place);

    internal static void Check(TacticsInstall install, string? newVegas)
    {
        var root = Repository();
        var looks = TacticsLooks.Read(File.ReadAllBytes(Path.Combine(root, "runtime", TacticsLooks.Path)));
        var likeness = TacticsLikeness.Read(File.ReadAllBytes(Path.Combine(root, "runtime", TacticsLikeness.Path)));
        var content = new TacticsContent(install);
        var missions = install.Files(".mis").AsParallel().Select(content.Mission).ToArray();
        var fromFiles = FromFiles(install);
        var named = missions.SelectMany(UsesIn).Concat(fromFiles.SelectMany(OfOne).Select(sprite => new Use(sprite, null))).ToArray();
        // The game draws nothing for the sprites it does not have.
        var uses = named.Where(use => Has(install, use.Sprite)).ToArray();
        var absent = named.Except(uses).ToArray();
        Console.WriteLine($"sprites the install does not have={absent.Select(use => use.Sprite).Distinct().Count()}, in missions: {string.Join(", ", absent.Where(use => use.Place is not null).Select(use => use.Sprite).Distinct())}");
        TellAbsentPeople(content, install, looks, likeness);

        var unknown = uses.Select(use => use.Sprite).Where(sprite => looks.OriginOf(sprite) is null).Distinct().Order(StringComparer.Ordinal).ToArray();
        if (unknown.Length > 0) throw new InvalidDataException($"Nobody has said what these look like: {string.Join(' ', unknown)}");
        Tell("missions", looks, uses.Where(use => use.Place is not null));
        Tell("files of their own", looks, uses.Where(use => use.Place is null));
        TellMissing(looks, uses, root);
        TellAppearances(looks, missions);
        CheckNames(likeness, missions.SelectMany(mission => mission.Actors).Concat(fromFiles.OfType<TacticsActor>()));
        CheckOurs(looks, root);
        if (newVegas is not null) CheckOwned(looks, root, newVegas);
    }

    private static bool Has(TacticsInstall install, string plain) => install.Has("sprites/" + plain);

    /// <summary>Whom the campaign can bring into play, though the game has no pictures of them.</summary>
    private static void TellAbsentPeople(TacticsContent content, TacticsInstall install, TacticsLooks looks, TacticsLikeness likeness)
    {
        var file = content.Campaign.File;
        var names = file.Forces.SelectMany(force => force.Members).Select(member => member.Entity).Concat(file.Characters).Where(install.Has).Distinct(StringComparer.OrdinalIgnoreCase)
            .Where(name => TacticsEntity.ReadFile(install.Read(name), name).Kind == "Actor").ToArray();
        var unseen = names.Where(name => !Has(install, PlainOf(content.Actor(name).Placed))).ToArray();
        Console.WriteLine($"people the campaign names={names.Length}, without a sprite in the install={unseen.Length} {string.Join(", ", unseen)}");
        foreach (var name in unseen)
        {
            var actor = content.Actor(name);
            var suit = looks.SealedSuit(actor.Hands.Armour?.Placed.Sprite, likeness.Of(actor).Female);
            Console.WriteLine($"  {name}: missing {PlainOf(actor.Placed)}, equipped body={(suit is not null && Has(install, suit) ? suit : "unavailable")}");
        }
    }

    private static void Tell(string where, TacticsLooks looks, IEnumerable<Use> uses)
    {
        var origins = uses.GroupBy(use => looks.OriginOf(use.Sprite)!.Value).OrderBy(origin => origin.Key);
        Console.WriteLine($"looks in {where}: {string.Join(' ', origins.Select(origin => $"{origin.Key}={origin.Select(use => use.Sprite).Distinct().Count()} sprites/{origin.Count()} uses"))}");
    }

    private static void TellMissing(TacticsLooks looks, Use[] uses, string root)
    {
        var bySprite = uses.ToLookup(use => use.Sprite);
        var rows = looks.Rows.Missing.Select(row => (Row: row, Uses: row.Sprites.SelectMany(sprite => bySprite[sprite]).ToArray())).OrderByDescending(row => row.Uses.Length);
        foreach (var (row, used) in rows)
        {
            var state = row.Model is not { } model ? "no model" : File.Exists(OnDisk(root, model)) ? $"there as {model}" : $"waits for {model}";
            Console.WriteLine($"  missing: {row.What} x{used.Length} in {used.Select(use => use.Place).OfType<string>().Distinct().Count()} missions, {string.Join(" x ", row.Metres)} m, {state}");
        }
    }

    private static void TellAppearances(TacticsLooks looks, TacticsMissionContent[] missions)
    {
        const int Shown = 40;
        var people = missions.SelectMany(mission => mission.Actors.Select(actor => (mission.Name, Look: Of(actor)))).GroupBy(person => person.Look).ToArray();
        Console.WriteLine($"actors={people.Sum(look => look.Count())} in {people.Length} looks with colours, {people.Select(look => look.Key with { Dyes = new(null, null, null, null) }).Distinct().Count()} without");
        var plain = people.SelectMany(look => look.Select(person => (person.Name, Look: look.Key with { Dyes = new(null, null, null, null), Hand = "" }))).GroupBy(person => person.Look).OrderByDescending(look => look.Count());
        foreach (var look in plain.Take(Shown))
            Console.WriteLine($"  {look.Count()} in {look.Select(person => person.Name).Distinct().Count()} missions: {look.Key.Sprite} {look.Key.Race} {look.Key.Armour} -> {looks.OriginOf(look.Key.Sprite)?.ToString() ?? "no sprite"}");
    }

    private static Appearance Of(TacticsActor actor) => new(PlainOf(actor.Placed), actor.Hands.Armour is { } armour ? PlainOf(armour.Placed) : "", actor.Race ?? "", actor.Hands.First is { } hand ? PlainOf(hand.Placed) : "", actor.Dyes);

    private static string PlainOf(TacticsPlaced placed) => TacticsLooks.Plain(placed.Sprite ?? "");

    private static void CheckNames(TacticsLikeness likeness, IEnumerable<TacticsActor> everybody)
    {
        var strangers = likeness.Names.Except(everybody.Select(actor => actor.Placed.Name).OfType<string>(), StringComparer.OrdinalIgnoreCase).ToArray();
        if (strangers.Length > 0) throw new InvalidDataException($"Nobody in the game is called {string.Join(' ', strangers)}.");
        Console.WriteLine($"people described by name={likeness.Names.Count}");
    }

    private static void CheckOurs(TacticsLooks looks, string root)
    {
        var models = Models(looks).Where(model => !model.StartsWith("meshes/", StringComparison.Ordinal)).Distinct().ToArray();
        var absent = models.Where(model => !File.Exists(OnDisk(root, model))).ToArray();
        if (absent.Length > 0) throw new FileNotFoundException($"We have no {string.Join(' ', absent)}.");
        foreach (var rig in looks.Rows.Rigs) CheckRig(rig, OnDisk(root, rig.Model));
        Console.WriteLine($"skinned rigs={looks.Rows.Rigs.Length} required clips={looks.Rows.Rigs.Sum(row => row.Movements.Length)}");
        Console.WriteLine($"models of ours={models.Length}");
    }

    // Inspect the exported scene before import. An empty transform with a convincing filename cannot pass as a rig.
    private static void CheckRig(TacticsRigLook rig, string path)
    {
        using var file = File.OpenRead(path);
        using var reader = new BinaryReader(file);
        if (reader.ReadUInt32() != 0x46546C67 || reader.ReadUInt32() != 2 || reader.ReadUInt32() != file.Length)
            throw new InvalidDataException($"{rig.Model} is not a complete binary glTF scene.");
        var size = reader.ReadInt32();
        if (reader.ReadUInt32() != 0x4E4F534A || size <= 0 || size > file.Length - file.Position)
            throw new InvalidDataException($"{rig.Model} has no scene description.");
        using var scene = JsonDocument.Parse(reader.ReadBytes(size));
        var root = scene.RootElement;
        var nodes = root.GetProperty("nodes");
        var joints = root.GetProperty("skins").EnumerateArray().SelectMany(skin => skin.GetProperty("joints").EnumerateArray()).Select(joint => joint.GetInt32()).ToHashSet();
        var bones = joints.Select(index => nodes[index].GetProperty("name").GetString()).ToHashSet(StringComparer.Ordinal);
        if (joints.Count < 2 || !nodes.EnumerateArray().Any(node => node.TryGetProperty("mesh", out _) && node.TryGetProperty("skin", out _)))
            throw new InvalidDataException($"{rig.Model} has no articulated body.");
        if (rig.Muzzle && !nodes.EnumerateArray().Any(node => node.TryGetProperty("name", out var name) && name.ValueEquals("muzzle")))
            throw new InvalidDataException($"{rig.Model} has no muzzle.");
        if (rig.Rig is TacticsRig.Humanoid or TacticsRig.Suit)
        {
            foreach (var joint in new[] { "Bip01 Pelvis", "Bip01 Head", "Bip01 R Hand", "Bip01 L Hand", "Bip01 R Foot", "Bip01 L Foot" })
                if (!bones.Contains(joint)) throw new InvalidDataException($"{rig.Model} has no {joint} for the owned animation skeleton.");
            return;
        }
        var clips = root.GetProperty("animations").EnumerateArray().ToDictionary(clip => clip.GetProperty("name").GetString()!, StringComparer.Ordinal);
        foreach (var name in rig.Movements)
        {
            if (!clips.TryGetValue(name, out var clip) || !clip.GetProperty("channels").EnumerateArray().Any(channel =>
                    channel.GetProperty("target").TryGetProperty("node", out var target) && joints.Contains(target.GetInt32())))
                throw new InvalidDataException($"{rig.Model} has no joint tracks for {name}.");
        }
    }

    private static IEnumerable<string> Models(TacticsLooks looks) => looks.Rows.Things.Select(row => row.Model).Concat(looks.Rows.Arms.Select(row => row.Model)).Concat(looks.Rows.Rigs.Select(row => row.Model));

    private static string OnDisk(string root, string model)
    {
        const string Anywhere = "res://", Prop = "own:";
        if (model.StartsWith(Anywhere, StringComparison.Ordinal)) return Path.Combine(root, "runtime", model[Anywhere.Length..]);
        return Path.Combine(root, "runtime", "assets", "classic", "props", model[Prop.Length..].Split('@')[0] + ".glb");
    }

    /// <summary>Everything we take from the player's own later game is in its archives, and its garments, hair and beards are called what we call them.</summary>
    private static void CheckOwned(TacticsLooks looks, string root, string data)
    {
        const string People = "meshes/characters/_male/";
        var rows = looks.Rows;
        var clips = rows.Holds.Values.SelectMany(hold => hold.Moves.Values).Concat(rows.Moves.Values).Select(move => move.Clip).Concat(rows.Holds.Values.SelectMany(hold => new[] { hold.Aim, "sneak" + hold.Aim, hold.Grip })).OfType<string>().Select(clip => People + clip);
        var beasts = rows.Beasts.SelectMany(beast => beast.Models.Concat(beast.Clips.Values).Append("skeleton.nif").Concat((beast.Holds?.Values.AsEnumerable() ?? []).SelectMany(hold => new[] { hold.Aim, hold.Attack, hold.Reload }).OfType<string>()).Select(file => beast.Folder + file));
        var files = Models(looks).Where(model => model.StartsWith("meshes/", StringComparison.Ordinal)).Concat(clips).Concat(beasts).Distinct().ToArray();
        var archives = Directory.GetFiles(data, "*.bsa").Select(file => new FalloutBsaArchive(file)).ToArray();
        try
        {
            var absent = files.Where(file => !archives.Any(archive => archive.Contains(file))).ToArray();
            if (absent.Length > 0) throw new FileNotFoundException($"Fallout: New Vegas has no {string.Join(' ', absent)}.");
        }
        finally
        {
            foreach (var archive in archives) archive.Dispose();
        }
        Console.WriteLine($"models and clips of the owned game={files.Length}");
        CheckWords(looks, root, data);
    }

    private static void CheckWords(TacticsLooks looks, string root, string data)
    {
        using var wardrobe = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "runtime", "config", "classic-humanoids-v1.json")));
        var ours = wardrobe.RootElement.GetProperty("OwnOutfits").EnumerateObject().Select(outfit => outfit.Name).ToHashSet(StringComparer.Ordinal);
        var known = JsonSerializer.Deserialize<TacticsKnownRows>(File.ReadAllBytes(Path.Combine(root, "runtime", TacticsLikeness.Path)))!.People;
        var words = looks.Rows.People.SelectMany(row => row.Outfits.Concat(row.Womens ?? []).Append(row.Helmet)).Concat(looks.Rows.Armours.SelectMany(row => (row.Outfits ?? []).Append(row.Helmet)))
            .Concat(known.SelectMany(person => (person.Beard ?? []).Concat(person.Also ?? []).Append(person.Hair).Append(person.Eyes))).OfType<string>().Where(word => !ours.Contains(word)).Distinct().ToArray();
        var records = File.ReadAllBytes(Path.Combine(data, "FalloutNV.esm"));
        var absent = words.AsParallel().Where(word => records.AsSpan().IndexOf(NameField(word)) < 0).ToArray();
        if (absent.Length > 0) throw new InvalidDataException($"Fallout: New Vegas knows no {string.Join(' ', absent)}.");
        Console.WriteLine($"garments, hair and beards of the owned game={words.Length}");
    }

    /// <summary>The name of a record as a plugin holds it.</summary>
    private static byte[] NameField(string name) => [.. "EDID"u8, .. BitConverter.GetBytes((ushort)(name.Length + 1)), .. Encoding.ASCII.GetBytes(name), 0];

    private static IEnumerable<Use> UsesIn(TacticsMissionContent mission) => mission.Actors.SelectMany(OfActor).Concat(mission.Items.Concat(mission.Hidden).SelectMany(OfItem)).Concat(mission.Fixtures.SelectMany(OfFixture)).Select(sprite => new Use(sprite, mission.Name));

    private static List<object> FromFiles(TacticsInstall install)
    {
        var others = new TacticsEntityReader(new Dictionary<int, TacticsEntity>());
        return [.. install.Files(".ent").Concat(install.Files(".chr")).Select(name => TacticsEntity.ReadFile(install.Read(name), name)).Select(entity =>
            entity.Kind == "Actor" ? TacticsActor.Read(entity, others) : TacticsItem.Kinds.Contains(entity.Kind) ? TacticsItem.Read(entity, others) : (object)TacticsFixture.Read(entity, others))];
    }

    private static IEnumerable<string> OfOne(object thing) => thing switch
    {
        TacticsActor actor => OfActor(actor),
        TacticsItem item => OfItem(item),
        _ => OfFixture((TacticsFixture)thing),
    };

    private static IEnumerable<string> OfActor(TacticsActor actor) =>
        Seen(actor.Placed).Concat(new[] { actor.Hands.First, actor.Hands.Second, actor.Hands.Armour }.OfType<TacticsItem>().Concat(actor.Things.Select(thing => thing.Item)).SelectMany(OfItem));

    private static IEnumerable<string> OfItem(TacticsItem item) => item.Use is TacticsWeapon { Loaded: { } loaded } ? Seen(item.Placed).Concat(OfItem(loaded)) : Seen(item.Placed);

    private static IEnumerable<string> OfFixture(TacticsFixture fixture) => fixture.Part is TacticsContainer chest ? Seen(fixture.Placed).Concat(chest.Things.SelectMany(thing => OfItem(thing.Item))) : Seen(fixture.Placed);

    private static IEnumerable<string> Seen(TacticsPlaced placed) => placed.Sprite is { Length: > 0 } sprite && !Unseen.Contains(placed.Kind) ? [TacticsLooks.Plain(sprite)] : [];

    internal static string Repository()
    {
        for (var folder = new DirectoryInfo(AppContext.BaseDirectory); folder is not null; folder = folder.Parent)
            if (File.Exists(Path.Combine(folder.FullName, "runtime", TacticsLooks.Path))) return folder.FullName;
        throw new DirectoryNotFoundException("The probe was built outside of the repository.");
    }
}
