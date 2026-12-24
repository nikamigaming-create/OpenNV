using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The quest player goes on foot: from where it stands through the doors on the way to whoever or whatever it is after, with the keys a player
/// presses. Where the way is too long it travels to the last door outside first. What it learns on the way is written down and read again by
/// the next run: which ways and doors work, where it got stuck, which words led to a line, and which deeds moved a quest.
/// </summary>
public sealed partial class FlightAudit
{
    private const float FarMetres = 140;
    private sealed class Lesson { internal int Worked, Failed; internal string Detail = ""; }
    private readonly Dictionary<string, Lesson> _lessons = new(StringComparer.Ordinal); private string? _notes;
    private static readonly string Build = typeof(RuntimeCoordinator).Module.ModuleVersionId.ToString("N")[..12];

    /// <summary>Opens the notes of earlier runs. What failed in another build says nothing about this one; what worked is still worth trying first.</summary>
    private void OpenNotes()
    {
        if (OS.GetEnvironment("OPENNV_PLAY_NOTES") is not { Length: > 0 } path) return; _notes = path; Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        if (!File.Exists(path)) return; var rows = Alone(() => File.ReadAllLines(path));
        foreach (var row in rows.Select(line => line.Split('\t')).Where(row => row.Length == 5)) Learn(row[0] + "\t" + row[1], row[2] == "ok", row[3], row[4]);
        GD.Print($"OPENNV_PLAY_NOTES {path} rows={rows.Length} lessons={_lessons.Count}");
    }

    private void Learn(string about, bool worked, string detail, string build)
    {
        if (!worked && build != Build) return; if (!_lessons.TryGetValue(about, out var lesson)) _lessons.Add(about, lesson = new());
        if (worked) { lesson.Worked++; lesson.Failed = 0; lesson.Detail = detail; } else { lesson.Failed++; if (lesson.Worked == 0) lesson.Detail = detail; }
    }

    /// <summary>Writes down how something went. The same thing learned again is not written again.</summary>
    private void Note(string kind, string what, bool worked, string detail)
    {
        detail = detail.Replace('\t', ' ').Replace('\n', ' '); var about = kind + "\t" + what; var known = _lessons.GetValueOrDefault(about); var news = known is null || worked && (known.Worked == 0 || known.Detail != detail) || !worked && known.Failed < 2;
        Learn(about, worked, detail, Build); if (_notes is { } path && news) Alone(() => { File.AppendAllText(path, $"{about}\t{(worked ? "ok" : "no")}\t{detail}\t{Build}\n"); return 0; });
    }

    // Several games may learn at the same time.
    private static T Alone<T>(Func<T> deed)
    {
        using var one = new System.Threading.Mutex(false, "Local\\OpenNV.PlayNotes"); try { one.WaitOne(10000); } catch (AbandonedMutexException) { }
        try { return deed(); } finally { one.ReleaseMutex(); }
    }

    private Lesson? Known(string kind, string what) => _lessons.GetValueOrDefault(kind + "\t" + what);

    /// <summary>Goes to somebody or something, on foot as far as that is a walk, and says how it went.</summary>
    private async Task<bool> GoTo(FalloutFormKey reference, float near = 1.6f)
    {
        var doors = _game.PlayDoors(reference);
        if (_game.PlayTalk is { Stands.Phase: not "closed" }) await EndTalk();
        if (doors is { Count: > 0 })
            foreach (var door in doors)
            {
                var way = $"door {door}"; if (Known("door", door.ToString()) is { Worked: 0, Failed: > 1 }) break;
                if (_game.PlayAway(door) > FarMetres) await Jump(door); else if (_game.PlayAway(door) > 2.5f) await Walk(door, 1.5f);
                if (_game.PlayNode(door) is null) { Note("door", door.ToString(), false, "not shown"); break; }
                var from = _game.PlayPlace; _game.PlayFace(door, 1.2f); await Wait(.3); _game.PlaySay(door, "unlock"); var touched = _game.PlayTouch(door);
                for (var since = Time.GetTicksMsec(); _game.PlayPlace == from && (_game.Travelling || Time.GetTicksMsec() - since < 12000) && Time.GetTicksMsec() - since < 90000;) { Answer(); await Frames(1); }
                var opened = _game.PlayPlace != from; if (opened) await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The door did not open the way");
                Note("door", door.ToString(), opened, $"from {from} touched={touched}"); Report($"OPENNV_QUEST_DOOR {way} {(opened ? "leads to " + _game.PlayPlace : "does not open")}"); if (!opened) break;
            }
        for (var since = Time.GetTicksMsec(); _game.PlayNode(reference) is null && _game.PlaySamePlace(reference) && Time.GetTicksMsec() - since < 4000;) { Answer(); await Frames(1); }
        if (_game.PlayAway(reference) > FarMetres) await Jump(reference);
        else if (_game.PlayAway(reference) > near + .9f && !await Walk(reference, near)) await Jump(reference);
        return _game.PlayNode(reference) is not null;
    }

    private async Task Jump(FalloutFormKey reference)
    {
        _game.PlayGo(reference); await Frames(4); await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The place did not open");
        for (var since = Time.GetTicksMsec(); _game.PlayNode(reference) is null && Time.GetTicksMsec() - since < 15000;) { Answer(); await Frames(1); }
    }

    // The scene a new game opens with gives the player their legs back when it is over. It is skipped here, so a word does it, and the log says so.
    private void Unbind()
    {
        if (!_game.PlayModal && _game.HandState.Contains("furniture=0 camera=True", StringComparison.Ordinal)) Report($"OPENNV_QUEST_UNBOUND the opening scene still holds the eyes: {_game.PlaySay(_game.PlayKey(0x14), "player.removescriptpackage")}");
        if (_game.PlayModal || _game.PlayTalk is { Stands.Phase: not "closed" } || _game.LiveHarness?.WalkingNow is not { } now || !now.Contains("is disabled", StringComparison.Ordinal)) return;
        Report($"OPENNV_QUEST_UNBOUND {now}: {_game.PlaySay(_game.PlayKey(0x14), "enableplayercontrols")}");
    }

    private async Task<bool> Walk(FalloutFormKey reference, float near)
    {
        if (_game.LiveHarness is not { } legs) return false; var from = _game.PlayPlace; var leg = $"{from} {_game.PlayCorner} {reference}"; if (Known("walk", leg) is { Worked: 0, Failed: > 1 }) return false;
        var far = _game.PlayAway(reference); var began = Time.GetTicksMsec(); var limit = 45 + far * 1.5; var ended = "too slow"; var doing = ""; var held = 0ul; var stood = _game.PlayStands; var since = began; legs.Walk(reference.ToString(), "approach", near);
        while (Time.GetTicksMsec() - began < limit * 1000)
        {
            await Wait(.2); Unbind();
            // Somebody may stop the player on the way, or a notice may come up. Both are answered, and then the walk goes on.
            if (_game.PlayTalk is { Stands.Phase: not "closed" }) { var spent = Time.GetTicksMsec(); await EndTalk(); began += Time.GetTicksMsec() - spent; }
            if (!_game.PlayModal) held = 0; else if (held == 0) held = Time.GetTicksMsec(); else if (Time.GetTicksMsec() - held > 2000) { Press(Key.Escape); held = 0; }
            if (legs.WalkingNow is { Length: > 0 } now0) doing = now0; if (_game.PlayAway(reference) <= near + .6f) { ended = ""; break; }
            if (legs.Walking is not { Active: true } now) { ended = _game.PlayAway(reference) <= near + 1.5f ? "" : "stopped " + legs.Walking?.Error; break; }
            if (now.Error is { Length: > 0 } error) { ended = error; break; }
            if (_game.PlayPlace != from) { ended = "came to " + _game.PlayPlace; break; }
            // Who has not got any further for a while will not get any further by waiting.
            if (_game.PlayModal || _game.PlayStands.DistanceTo(stood) > .7f) { stood = _game.PlayStands; since = Time.GetTicksMsec(); }
            else if (Time.GetTicksMsec() - since > 15000) { ended = "wedged"; GD.Print("OPENNV_QUEST_SEARCH " + _game.PlaySearch); GD.Print("OPENNV_QUEST_GROUND " + _game.PlayGround(6, .25f)); break; }
        }
        legs.Halt(); var seconds = (Time.GetTicksMsec() - began) / 1000.0; var where = _game.PlayWhere;
        if (!doing.Contains("is disabled", StringComparison.Ordinal)) Note("walk", leg, ended.Length == 0, ended.Length == 0 ? "" : $"{ended.Split(". ")[0]} while {doing} at {where}");
        Report($"OPENNV_QUEST_WALK {reference} {far.ToString("f0", CultureInfo.InvariantCulture)} m in {seconds.ToString("f0", CultureInfo.InvariantCulture)} s {(ended.Length == 0 ? "arrived" : $"STUCK {ended} while {doing} at {where}")}"); return ended.Length == 0;
    }
}
