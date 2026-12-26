using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>
/// Readies every person and creature placed in the loaded game for a fight with every weapon they carry, the way the running game does: a way to
/// come closer, to stand, to strike with a marked moment, to reload, a place shots leave from, a shot that can be carried out, and a body to be hit.
/// </summary>
internal static class FightRun
{
    internal static int Run(FalloutPluginStack records, RuntimeLiveContentSource content)
    {
        var refused = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        int tried = 0, faults = 0, bodies = 0, loot = 0, harmless = 0;
        var done = new HashSet<string>(StringComparer.Ordinal);
        var moves = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var bones = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
        using var world = new FalloutReferenceWorld(records);
        var globals = FalloutGlobalState.Read(records);
        world.Selecting = (() => 20, globals);
        FalloutNifFile Nif(string path) => content.TryRead(path, null, out var bytes, out _) ? FalloutNifFile.Read(bytes) : throw new FileNotFoundException("Missing " + path);
        foreach (var kind in new[] { "ACHR", "ACRE" }) foreach (var placed in records.EffectiveRecords(kind))
        {
            void Try(string deed, Action action)
            {
                tried++;
                try { action(); }
                catch (Exception error)
                {
                    faults++;
                    var reason = deed + ": " + error.GetType().Name + " " + Regex.Replace(error.Message, @"\S+\.es[mp]:[0-9a-fA-F]+", "*");
                    if (!refused.TryGetValue(reason, out var list)) refused.Add(reason, list = []);
                    list.Add(placed.FormKey.ToString());
                }
            }
            FalloutReferenceInstance? who = null;
            string directory = "", skeleton = "";
            IReadOnlyList<string> own = [];
            var person = kind == "ACHR";
            Try("be somebody", () =>
            {
                who = world.Get(placed.FormKey);
                _ = world.InitializeActorTemplates(placed.FormKey, 20, globals);
                if (who.Templates?.Absent == true)
                {
                    who = null;
                    return;
                }
                if (person) skeleton = FalloutNpcAppearanceResolver.Resolve(records, who.Base, placed.FormKey, selection: who.Templates).SkeletonPath;
                else
                {
                    var look = FalloutCreatureAppearanceResolver.Resolve(records, who.Base, placed.FormKey, who.Templates);
                    skeleton = look.SkeletonPath;
                    own = look.AnimationFiles;
                }
                directory = skeleton[..skeleton.LastIndexOf('/')];
            });
            if (who is null || directory.Length == 0) continue;
            bodies++;
            string Pick(params string[] groups) => groups.Select(group => content.ActorAnimations.Find(directory, group)).FirstOrDefault(path => path is not null) ?? throw new FileNotFoundException("No way to: " + directory + " " + string.Join(',', groups));
            IReadOnlyList<string> Strikes(params string[] groups) => groups.Select(group => person ? content.ActorAnimations.Variants(directory, group) : content.ActorAnimations.Variants(directory, group, own)).FirstOrDefault(paths => paths.Count != 0) ??
                throw new FileNotFoundException("No strike: " + directory + " " + string.Join(',', groups));
            int Moments(string path, bool cadence)
            {
                if (moves.TryGetValue(path + cadence, out var known)) return known;
                var nif = Nif(path);
                var sequences = nif.Roots.Select(nif.ReadObject).OfType<FalloutNifControllerSequence>().ToArray();
                var said = content.ActorAnimations.SelectedGroup(path);
                var match = sequences.Where(row => said is not null ? row.Name.Equals(said, StringComparison.OrdinalIgnoreCase) : Path.GetFileNameWithoutExtension(path).EndsWith(row.Name, StringComparison.OrdinalIgnoreCase)).ToArray();
                var one = said is null && sequences.Length == 1 ? sequences[0] : match.Length == 1 ? match[0] : throw new NotSupportedException("Several movements in one file: " + path);
                var keys = one.TextKeys == -1 ? [] : ((FalloutNifTextKeyExtraData)nif.ReadObject(one.TextKeys)).Keys;
                return moves[path + cadence] = new FalloutWeaponAnimationTimeline(keys, one.StartTime, one.StopTime, one.Frequency, weaponCadence: cadence && one.CycleType == 0).Discharges;
            }
            // An eye on a wall and a thing in a tank take no part in a fight.
            if (!person && content.ActorAnimations.Find(directory, "locomotion/mtidle") is null && content.ActorAnimations.Find(directory, "mtidle") is null && Useless())
            {
                harmless++;
                continue;
            }
            bool Useless() => !new[] { "h2hattackleft", "h2hattackright" }.Any(way => content.ActorAnimations.Variants(directory, way, own).Count != 0);
            if (done.Add("body " + directory + string.Join('|', own)))
            {
                Try("stand", () => _ = Moments(Pick("locomotion/mtidle", "mtidle"), false));
                Try("come closer", () => _ = Moments(Pick("locomotion/h2hfastforward", "locomotion/h2hforward", "locomotion/male/mtfastforward", "locomotion/mtfastforward", "locomotion/mtforward", "mtforward", "locomotion/mtidle", "mtidle"), false));
            }
            if (done.Add("hit " + who.Base)) Try("be hit", () =>
            {
                if (world.BodyParts(placed.FormKey).Parts.Count == 0) throw new InvalidDataException("Nothing to hit.");
                _ = world.Health(placed.FormKey);
                _ = world.CombatStyle(placed.FormKey);
            });
            var armed = false;
            Try("look for a weapon", () =>
            {
                foreach (var item in world.Inventory(placed.FormKey, 20, globals).Contents.Items.Where(item => item.RecordType == "WEAP"))
                {
                    var weapon = world.WeaponPresentation(item.FormKey, false);
                    if (weapon.IsMine || weapon.IsNonDischargeAction) continue;
                    // What a creature has on it and cannot use is for whoever kills it.
                    if (!person && !weapon.AttackGroups.Any(way => content.ActorAnimations.Variants(directory, way, own).Count != 0))
                    {
                        loot++;
                        continue;
                    }
                    armed = true;
                    if (!done.Add($"{directory} {string.Join('|', own)} {item.FormKey}")) continue;
                    var group = weapon.AnimationGroup;
                    Try("strike with a weapon", () =>
                    {
                        
                        foreach (var path in Strikes([.. weapon.AttackGroups, "2haattack", "2hrattackloop"]))
                            if (Moments(path, weapon.Automatic && weapon.AttackAnimation == 74 || path.Contains("attackloop", StringComparison.OrdinalIgnoreCase)) == 0) throw new NotSupportedException("Nothing marks the blow or shot: " + path);
                    });
                    if (person) Try("hold ready", () => _ = Moments(Pick(group + "aim"), false));
                    if (weapon.IsMeleeWeapon) continue;
                    Try("shoot", () =>
                    {
                        foreach (var round in weapon.HasAmmunitionSource ? weapon.Ammunition.Select(round => (FalloutFormKey?)round) : [null]) FalloutWeaponShot.Read(records, weapon.Form, round, weapon.HasAmmunitionSource).RequireRuntimeAttackOwner();
                    });
                    if (weapon.HasAmmunitionSource && weapon.AmmoUse > 0 && weapon.AmmoRegenerationSeconds <= 0 && person)
                        Try("reload", () =>
                        {
                            if (weapon.FindReload(content.ActorAnimations, directory, weapon.ReloadGroup) is null) throw new FileNotFoundException("No way to reload: " + directory + " " + group + weapon.ReloadGroup);
                        });
                    Try("shots leave from", () =>
                    {
                        if (weapon.Model?.ModelPath is { } model)
                        {
                            var nif = Nif(model);
                            if (!FalloutNifGeometryOrder.HasSkinnedGeometry(nif)) return;
                            throw new NotSupportedException("The weapon is part of a skin.");
                        }
                        if (!bones.TryGetValue(skeleton, out var names))
                        {
                            var nif = Nif(skeleton);
                            bones.Add(skeleton, names = [.. nif.Blocks.Select(block => block.TypeName is "NiNode" or "BSFadeNode" ? (nif.ReadObject(block.Index) as FalloutNifNode)?.Name : null).OfType<string>()]);
                        }
                        _ = weapon.ResolveEmbeddedProjectileNode(names);
                    });
                }
            });
            if (!armed && done.Add("hands " + directory + string.Join('|', own))) Try("strike bare-handed", () =>
            {
                if (!person && !new[] { "h2hattackleft", "h2hattackright" }.Any(way => content.ActorAnimations.Variants(directory, way, own).Count != 0))
                {
                    harmless++;
                    return;
                }
                foreach (var path in Strikes("h2hattackleft", "h2hattackright")) if (Moments(path, false) == 0) throw new NotSupportedException("Nothing marks the blow: " + path);
                if (person) _ = Moments(Pick("h2haim"), false);
            });
        }
        foreach (var (reason, list) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{list.Count,5} {reason} | {string.Join(" ; ", list.Distinct().Take(4))}");
        Console.WriteLine($"OPENNV_FIGHT_RUN bodies={bodies} loot={loot} harmless={harmless} deeds={tried} refused={faults} reasons={refused.Count}");
        return 0;
    }
}
