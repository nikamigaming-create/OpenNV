using OpenNV.Runtime.Gameplay.State;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

/// <summary>
/// Puts every weapon a player can own into the player's hands, as seen by the player and as seen by others: drawn, aimed, used, reloaded, put away.
/// Each needs a movement the game's own files supply, with the moment of the blow, the shot or the change of hands marked in it.
/// </summary>
internal static class HandRun
{
    internal static int Run(FalloutPluginStack records, RuntimeLiveContentSource content)
    {
        var refused = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        int tried = 0, faults = 0, weapons = 0;
        var kept = new Dictionary<string, (FalloutNifControllerSequence Sequence, IReadOnlyList<FalloutNifTextKey> Keys)>(StringComparer.OrdinalIgnoreCase);
        foreach (var record in records.EffectiveRecords("WEAP"))
        {
            FalloutWeaponPresentation? near = null, far = null;
            void Try(string deed, Action action)
            {
                tried++;
                try { action(); }
                catch (Exception error)
                {
                    faults++;
                    var reason = deed + ": " + error.GetType().Name + " " + Regex.Replace(error.Message, @"\S+\.es[mp]:[0-9a-fA-F]+", "*");
                    if (!refused.TryGetValue(reason, out var list)) refused.Add(reason, list = []);
                    list.Add(record.FormKey + " " + (record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } name ? FalloutDialogueTopic.Text(name.Span) : ""));
                }
            }
            Try("hold", () =>
            {
                near = FalloutWeaponPresentation.Read(records, record.FormKey);
                far = FalloutWeaponPresentation.Read(records, record.FormKey, firstPerson: false);
            });
            if (near is null || far is null || !near.Playable || near.Embedded) continue;
            weapons++;
            foreach (var weapon in new[] { near, far })
            {
                var first = ReferenceEquals(weapon, near);
                var folder = first ? "meshes/characters/_1stperson" : "meshes/characters/_male";
                var seen = first ? "own eyes" : "from outside";
                (FalloutNifControllerSequence Sequence, IReadOnlyList<FalloutNifTextKey> Keys) File(string path)
                {
                    if (kept.TryGetValue(path, out var found)) return found;
                    if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("Missing " + path);
                    var nif = FalloutNifFile.Read(bytes);
                    var sequence = nif.Roots.Select(nif.ReadObject).OfType<FalloutNifControllerSequence>().Single();
                    return kept[path] = (sequence, sequence.TextKeys == -1 ? [] : ((FalloutNifTextKeyExtraData)nif.ReadObject(sequence.TextKeys)).Keys);
                }
                IReadOnlyList<string> Ways(string group)
                {
                    var whole = weapon.AnimationGroup + group;
                    if (!FalloutWeaponPresentation.IsAttackGroup(group)) return [group.StartsWith("reload") && weapon.FindReload(content.ActorAnimations, folder, group) is { } reload ? reload : content.ActorAnimations.Require(folder, whole)];
                    var ways = content.ActorAnimations.Variants(folder, whole);
                    if (ways.Count != 0) return ways;
                    if (FalloutWeaponPresentation.Instead(group) is { } other) ways = content.ActorAnimations.Variants(folder, weapon.AnimationGroup + other);
                    return ways.Count != 0 ? ways : [content.ActorAnimations.Require(folder, whole)];
                }
                FalloutWeaponAnimationTimeline Move(string path, bool attack)
                {
                    var (sequence, keys) = File(path);
                    var timeline = new FalloutWeaponAnimationTimeline(keys, sequence.StartTime, sequence.StopTime, sequence.Frequency, weaponCadence: attack && weapon.Automatic && weapon.AttackAnimation == 74 && sequence.CycleType == 0);
                    if (attack && timeline.Discharges == 0) throw new NotSupportedException("Nothing marks the moment of the blow or shot.");
                    if (sequence.CycleType != 2 && !(attack && weapon.Automatic && sequence.CycleType == 0)) throw new NotSupportedException("It repeats where it should end.");
                    return timeline;
                }
                Try("show, " + seen, () =>
                {
                    if (weapon.Model?.ModelPath is { } model)
                    {
                        if (!content.TryRead(model, null, out var bytes, out _)) throw new FileNotFoundException("Its model is missing.");
                        _ = FalloutNifFile.Read(bytes);
                    }
                });
                Try("grip, " + seen, () =>
                {
                    if (weapon.HandGripGroup is { } grip && content.ActorAnimations.Find(folder, grip) is not null) _ = File(content.ActorAnimations.Require(folder, grip));
                });
                foreach (var aiming in new[] { false, true }) Try((aiming ? "aim, " : "stand ready, ") + seen, () => _ = File(content.ActorAnimations.Find(folder, weapon.AimGroup(first, aiming)) ?? content.ActorAnimations.Require(folder, weapon.AimGroup(first, false))));
                foreach (var hand in new[] { "equip", "unequip" }) Try(hand + ", " + seen, () =>
                {
                    var path = Ways(hand)[0];
                    _ = Move(path, false);
                    if (first) return;
                    var keys = File(path).Keys;
                    var change = hand == "equip" ? "Attach" : "Detach";
                    if (keys.Count(key => key.Value.Trim().Equals(change, StringComparison.OrdinalIgnoreCase)) != 1) throw new NotSupportedException("Nothing marks the moment it changes hands.");
                    if (hand == "unequip" && !keys.Any(key => key.Value.Trim().StartsWith("prn:", StringComparison.OrdinalIgnoreCase))) throw new NotSupportedException("It names no place to be carried.");
                });
                if (!weapon.IsNonDischargeAction || content.ActorAnimations.Find(folder, weapon.AnimationGroup + weapon.AttackGroup) is not null) Try("use, " + seen, () =>
                {
                    foreach (var path in Ways(weapon.AttackGroup)) _ = Move(path, true);
                });
                if (weapon is { IsMeleeWeapon: true, Automatic: false, WeaponAnimationType: 0 or 1 or 2 })
                {
                    foreach (var way in new[] { "", "forward", "back", "left", "right" }) Try("strike hard, " + seen, () => _ = Move(Ways("attack" + way + "power")[0], true));
                    foreach (var ward in new[] { "blockidle", "blockhit" }) Try("ward off, " + seen, () => _ = File(content.ActorAnimations.Require(folder, (weapon.AnimationGroup == "h2h" ? "mt" : weapon.AnimationGroup) + ward)));
                    if (first) Try("sizes", () =>
                    {
                        foreach (var name in new[] { "fPowerAttackDelay", "fAIPowerAttackNPCChance", "fAIPowerAttackCreatureChance" }) _ = records.NumericSettings.Float(name);
                        foreach (var way in new[] { "", "forward", "back", "left" }) _ = FalloutMeleeRules.Heavy(records, way);
                        if (FalloutMeleeRules.Warded(records, 100, false) <= 0) throw new InvalidDataException("A block does nothing.");
                    });
                }
                if (weapon is { ClipSize: > 0, AmmoUse: > 0, HasAmmunitionSource: true, AmmoRegenerationSeconds: <= 0, ReloadAnimation: not 255 }) Try("reload, " + seen, () =>
                {
                    var path = Ways(weapon.ReloadGroup)[0];
                    _ = Move(path, false);
                    if (weapon.ReloadAnimation is < 19 or > 22) return;
                    _ = Move(Ways(weapon.ReloadGroup + "start")[0], false);
                    if (File(path).Keys.SelectMany(key => key.Value.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries)).Count(text => text.Trim().Equals("Hit", StringComparison.OrdinalIgnoreCase)) != 1) throw new NotSupportedException("Nothing marks the moment a round goes in.");
                });
                if (first && weapon.IsNonDischargeAction && weapon.HasAmmunitionSource) foreach (var round in weapon.Ammunition) Try("use up", () => _ = FalloutWeaponShot.Read(records, weapon.Form, round, true, nothingLeaves: true));
                if (first && !weapon.IsNonDischargeAction && !weapon.IsMeleeWeapon) foreach (var round in weapon.HasAmmunitionSource ? weapon.Ammunition.Select(round => (FalloutFormKey?)round) : [null]) Try("fire", () =>
                {
                    var shot = FalloutWeaponShot.Read(records, weapon.Form, round, weapon.HasAmmunitionSource);
                    if (weapon.IsMine) shot.Projectile.ExplosionSource!.RequireRuntimeDamageOwner(); else shot.RequireRuntimeAttackOwner();
                });
                if (!first && !weapon.IsNonDischargeAction) Try("the same ways from outside and inside", () =>
                {
                    var outside = Ways(weapon.AttackGroup).Select(Path.GetFileName).ToArray();
                    var inside = content.ActorAnimations.Variants("meshes/characters/_1stperson", weapon.AnimationGroup + weapon.AttackGroup).Select(Path.GetFileName).ToArray();
                    if (inside.Length != 0 && !inside.SequenceEqual(outside, StringComparer.OrdinalIgnoreCase)) throw new NotSupportedException($"Different: {string.Join(',', inside)} / {string.Join(',', outside)}");
                });
            }
        }
        foreach (var (reason, list) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{list.Count,5} {reason} | {string.Join(" ; ", list.Distinct().Take(4))}");
        Console.WriteLine($"OPENNV_HAND_RUN weapons={weapons} deeds={tried} refused={faults} reasons={refused.Count}");
        return 0;
    }
}
