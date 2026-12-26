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
    private sealed class Lesson
    {
        internal int Worked, Failed;
        internal string Detail = "";
    }
    private readonly Dictionary<string, Lesson> _lessons = new(StringComparer.Ordinal);
    private string? _notes;
    private static readonly string Build = typeof(RuntimeCoordinator).Module.ModuleVersionId.ToString("N")[..12];

    /// <summary>Opens the notes of earlier runs. What failed in another build says nothing about this one; what worked is still worth trying first.</summary>
    private void OpenNotes()
    {
        if (OS.GetEnvironment("OPENNV_PLAY_NOTES") is not { Length: > 0 } path) return;
        _notes = path;
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        if (!File.Exists(path)) return;
        var rows = Alone(() => File.ReadAllLines(path));
        foreach (var row in rows.Select(line => line.Split('\t')).Where(row => row.Length == 5)) Learn(row[0] + "\t" + row[1], row[2] == "ok", row[3], row[4]);
        GD.Print($"OPENNV_PLAY_NOTES {path} rows={rows.Length} lessons={_lessons.Count}");
    }

    private void Learn(string about, bool worked, string detail, string build)
    {
        if (!worked && build != Build) return;
        if (!_lessons.TryGetValue(about, out var lesson)) _lessons.Add(about, lesson = new());
        if (worked)
        {
            lesson.Worked++;
            lesson.Failed = 0;
            lesson.Detail = detail;
        }
        else
        {
            lesson.Failed++;
            if (lesson.Worked == 0) lesson.Detail = detail;
        }
    }

    /// <summary>Writes down how something went. The same thing learned again is not written again.</summary>
    private void Note(string kind, string what, bool worked, string detail)
    {
        detail = detail.Replace('\t', ' ').Replace('\n', ' ');
        var about = kind + "\t" + what;
        var known = _lessons.GetValueOrDefault(about);
        var news = known is null || worked && (known.Worked == 0 || known.Detail != detail) || !worked && known.Failed < 2;
        Learn(about, worked, detail, Build);
        if (_notes is { } path && news) Alone(() =>
        {
            File.AppendAllText(path, $"{about}\t{(worked ? "ok" : "no")}\t{detail}\t{Build}\n");
            return 0;
        });
    }

    // Several games may learn at the same time.
    private static T Alone<T>(Func<T> deed)
    {
        using var one = new System.Threading.Mutex(false, "Local\\OpenNV.PlayNotes");
        try { one.WaitOne(10000); } catch (AbandonedMutexException) { }
        try { return deed(); } finally { one.ReleaseMutex(); }
    }

    private Lesson? Known(string kind, string what) => _lessons.GetValueOrDefault(kind + "\t" + what);

    /// <summary>Goes straight for the next corners of a way with the player's own keys. True when that led somewhere.</summary>
    private async Task<bool> Scramble(Vector3[] way)
    {
        var from = _game.PlayStands;
        var place = _game.PlayPlace;
        var corners = way.Where(corner => new Vector2(corner.X - from.X, corner.Z - from.Z).Length() > .6f).Take(4).ToArray();
        try
        {
            foreach (var corner in corners)
            {
                Input.ActionPress(_game.PlayAheadAction);
                var leapt = 0ul;
                for (var began = Now; Now - began < 2500 && _game.PlayPlace == place;)
                {
                    var at = _game.PlayStands;
                    var left = new Vector2(corner.X - at.X, corner.Z - at.Z).Length();
                    if (left < .4f) break;
                    _game.PlayLook(new(corner.X, at.Y + .6f, corner.Z));
                    var now = Now;
                    if (corner.Y > at.Y - .3f && now - began > 350 && now - leapt > 900)
                    {
                        Input.ActionPress(_game.PlayJumpAction);
                        leapt = now;
                    }
                    else if (now - leapt > 150) Input.ActionRelease(_game.PlayJumpAction);
                    await Frames(1);
                }
                if (new Vector2(corner.X - _game.PlayStands.X, corner.Z - _game.PlayStands.Z).Length() > 1.2f) break;
            }
        }
        finally
        {
            Input.ActionRelease(_game.PlayAheadAction);
            Input.ActionRelease(_game.PlayJumpAction);
        }
        await Wait(.6);
        var went = _game.PlayStands - from;
        Report($"OPENNV_QUEST_SCRAMBLE {from:f1} -> {_game.PlayStands:f1}");
        return went.Length() > .9f || _game.PlayPlace != place;
    }

    /// <summary>
    /// Runs along the walking map with the player's own keys, as anybody would who can see where they are going. False when it got no further:
    /// then the careful search has to find the next few steps.
    /// </summary>
    private async Task<bool> Run(FalloutFormKey reference, float near, HashSet<FalloutFormKey> doors)
    {
        static float Flat(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();
        var place = _game.PlayPlace;
        var way = _game.PlayPath(reference);
        var next = 0;
        if (way.Length == 0) return false;
        var goal = way[^1];
        var asked = Now;
        var since = asked;
        var gained = asked;
        var healed = asked;
        var stood = _game.PlayStands;
        var least = float.PositiveInfinity;
        var opened = false;
        var side = "";
        var ducked = 0ul;
        var start = asked;
        var begun = stood;
        var ran = 0f;
        var step = stood;
        void Aside(string action)
        {
            if (side == action) return;
            if (side.Length != 0) Input.ActionRelease(side);
            side = action;
            if (side.Length != 0) Input.ActionPress(side);
        }
        Input.ActionPress(_game.PlayAheadAction);
        try
        {
            while (_game.PlayPlace == place && !_game.PlayModal && !_game.Travelling && _game.PlayTalk is not { Stands.Phase: not "closed" })
            {
                var now = Now;
                var at = _game.PlayStands;
                ran += at.DistanceTo(step);
                step = at;
                if (_game.PlayAway(reference) <= near + .5f) return true;
                if (now - healed > 1000)
                {
                    healed = now;
                    _game.PlaySay(_game.PlayKey(0x14), "player.restoreactorvalue health 1000");
                }
                // Whoever is walked up to may be walking too.
                if (now - asked > 1500 && _game.PlayNode(reference) is { } node && Flat(node.GlobalPosition, goal) > 2.5f)
                {
                    way = _game.PlayPath(reference);
                    if (way.Length == 0) return false;
                    next = 0;
                    goal = node.GlobalPosition;
                    asked = now;
                    least = float.PositiveInfinity;
                }
                while (next < way.Length && Flat(way[next], at) < .55f && Math.Abs(way[next].Y + .9f - at.Y) < 1.6f) next++;
                if (next >= way.Length) return _game.PlayAway(reference) <= near + 1.5f;
                var left = Flat(way[next], at);
                for (var index = next + 1; index < way.Length; index++) left += Flat(way[index], way[index - 1]);
                if (left < least - .5f)
                {
                    least = left;
                    gained = now;
                }
                else if (now - gained > 7000) return false;
                if (at.DistanceTo(stood) > .3f)
                {
                    stood = at;
                    since = now;
                    opened = false;
                    Aside("");
                    Input.ActionRelease(_game.PlayJumpAction);
                }
                // Low things are gone under, for a few steps.
                if (ducked != 0 && now - ducked > 2500)
                {
                    ducked = 0;
                    _game.PlayDuck(false);
                }
                else if (now - since > 5200) return false;
                else if (now - since > 3600 && ducked == 0)
                {
                    ducked = now;
                    _game.PlayDuck(true);
                    Aside("");
                    Input.ActionRelease(_game.PlayJumpAction);
                }
                else if (now - since > 350 && !opened)
                {
                    opened = true;
                    if (_game.PlayShutDoor(doors, way.Skip(next)) is { } shut)
                    {
                        doors.Add(shut);
                        Input.ActionRelease(_game.PlayAheadAction);
                        await Wait(.2);
                        _game.PlaySay(shut, "unlock");
                        var touched = _game.PlayTouch(shut);
                        await Wait(.3);
                        for (var waited = Now; !_game.PlayDoorSettled(shut) && Now - waited < 6000;)
                        {
                            Answer();
                            await Frames(1);
                        }
                        Report($"OPENNV_QUEST_OPENS {shut} touched={touched}");
                        since = gained = Now;
                        Input.ActionPress(_game.PlayAheadAction);
                    }
                }
                // Held up by an edge: over it, or round it to one side and then to the other.
                else if (now - since > 400 && ducked == 0)
                {
                    if ((now - since) / 450 % 2 == 0) Input.ActionPress(_game.PlayJumpAction); else Input.ActionRelease(_game.PlayJumpAction);
                    Aside(now - since > 3000 ? _game.PlaySideActions[1] : now - since > 1700 ? _game.PlaySideActions[0] : "");
                }
                _game.PlayLook(new(way[next].X, at.Y + .6f, way[next].Z));
                Answer();
                await Frames(1);
            }
            return true;
        }
        finally
        {
            Input.ActionRelease(_game.PlayAheadAction);
            Input.ActionRelease(_game.PlayJumpAction);
            Aside("");
            _game.PlayDuck(false);
            GD.Print($"OPENNV_QUEST_RUN {way.Length} corners, {next} passed, {begun.DistanceTo(_game.PlayStands):f0} m away from the start in {(Now - start) / 1000.0:f1} s, ran {ran:f0} m, running={_game.PlayRuns} at {_game.PlayStands:f1}");
        }
    }

    /// <summary>Goes to somebody or something, on foot as far as that is a walk, and says how it went.</summary>
    private async Task<bool> GoTo(FalloutFormKey reference, float near = 1.6f)
    {
        var doors = _game.PlayDoors(reference);
        if (_game.PlayTalk is { Stands.Phase: not "closed" }) await EndTalk();
        if (doors is { Count: > 0 })
            foreach (var door in doors)
            {
                var way = $"door {door}";
                if (Known("door", door.ToString()) is { Worked: 0, Failed: > 1 }) break;
                if (_game.PlayAway(door) > FarMetres) await Jump(door); else if (_game.PlayAway(door) > 2.5f) await Walk(door, 1.5f);
                if (_game.PlayNode(door) is null)
                {
                    Note("door", door.ToString(), false, "not shown");
                    break;
                }
                var from = _game.PlayPlace;
                _game.PlayFace(door, 1.2f);
                await Wait(.3);
                _game.PlaySay(door, "unlock");
                var touched = _game.PlayTouch(door);
                for (var since = Now; _game.PlayPlace == from && (_game.Travelling || Now - since < 12000) && Now - since < 90000;)
                {
                    Answer();
                    await Frames(1);
                }
                var opened = _game.PlayPlace != from;
                if (opened) await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The door did not open the way");
                Note("door", door.ToString(), opened, $"from {from} touched={touched}");
                Report($"OPENNV_QUEST_DOOR {way} {(opened ? "leads to " + _game.PlayPlace : "does not open")}");
                if (!opened) break;
            }
        for (var since = Now; _game.PlayNode(reference) is null && _game.PlaySamePlace(reference) && Now - since < 4000;)
        {
            Answer();
            await Frames(1);
        }
        if (_game.PlayAway(reference) > FarMetres) await Jump(reference);
        else if (_game.PlayAway(reference) > near + .9f)
        {
            // What stands on a roof or in a yard is reached through the house.
            if (_around < 2 && _game.PlayRoundabout(reference) is { } inside)
            {
                _around++;
                try
                {
                    if (await GoTo(inside, 1.5f))
                    {
                        var from = _game.PlayPlace;
                        _game.PlaySay(inside, "unlock");
                        var touched = _game.PlayTouch(inside);
                        for (var since = Now; _game.PlayPlace == from && (_game.Travelling || Now - since < 12000) && Now - since < 90000;)
                        {
                            Answer();
                            await Frames(1);
                        }
                        if (_game.PlayPlace != from) await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The door did not open the way");
                        Report($"OPENNV_QUEST_AROUND {inside} touched={touched} leads to {_game.PlayPlace}, {_game.PlayAway(reference):f0} m from {reference}");
                    }
                }
                finally { _around--; }
                if (!_game.PlaySamePlace(reference)) return await GoTo(reference, near);
            }
            if (_game.PlayAway(reference) > near + .9f && !await Walk(reference, near)) await Jump(reference);
        }
        return _game.PlayNode(reference) is not null;
    }

    private int _around;
    private async Task Jump(FalloutFormKey reference)
    {
        _game.PlayGo(reference);
        await Frames(4);
        await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The place did not open");
        for (var since = Now; _game.PlayNode(reference) is null && Now - since < 15000;)
        {
            Answer();
            await Frames(1);
        }
    }

    // The scene a new game opens with gives the player their legs back when it is over. It is skipped here, so a word does it, and the log says so.
    private void Unbind()
    {
        if (!_game.PlayModal && _game.HandState.Contains("furniture=0 camera=True", StringComparison.Ordinal)) Report($"OPENNV_QUEST_UNBOUND the opening scene still holds the eyes: {_game.PlaySay(_game.PlayKey(0x14), "player.removescriptpackage")}");
        if (_game.PlayModal || _game.PlayTalk is { Stands.Phase: not "closed" } || _game.PlayMayMove) return;
        Report($"OPENNV_QUEST_UNBOUND movement is switched off: {_game.PlaySay(_game.PlayKey(0x14), "enableplayercontrols")}");
    }

    private async Task<bool> Walk(FalloutFormKey reference, float near)
    {
        if (_game.LiveHarness is not { } legs) return false;
        var from = _game.PlayPlace;
        var leg = $"{from} {_game.PlayCorner} {reference}";
        if (Known("walk", leg) is { Worked: 0, Failed: > 1 }) return false;
        var far = _game.PlayAway(reference);
        var began = Now;
        var limit = 45 + far * 1.5;
        var ended = "too slow";
        var doing = "";
        var held = 0ul;
        var stood = _game.PlayStands;
        var since = began;
        var scrambles = 0;
        var doors = new HashSet<FalloutFormKey>();
        var careful = false;
        var runs = 0;
        var held0 = stood;
        while (Now - began < limit * 1000 && !Late)
        {
            await Wait(.2);
            Unbind();
            // Somebody may stop the player on the way, or a notice may come up. Both are answered, and then the walk goes on.
            if (_game.PlayTalk is { Stands.Phase: not "closed" })
            {
                var spent = Now;
                await EndTalk();
                began += Now - spent;
            }
            if (!_game.PlayModal) held = 0;
            else if (held == 0) held = Now;
            else if (Now - held > 2000)
            {
                Press(Key.Escape);
                held = 0;
            }
            if (!careful)
            {
                if (_game.PlayModal || _game.Travelling) continue;
                doing = "running";
                if (await Run(reference, near, doors))
                {
                    if (_game.PlayAway(reference) <= near + 1.5f)
                    {
                        ended = "";
                        break;
                    }
                    if (_game.PlayPlace != from)
                    {
                        ended = "came to " + _game.PlayPlace;
                        break;
                    }
                    if (runs++ < 12) continue;
                }
                careful = true;
                held0 = stood = _game.PlayStands;
                since = Now;
                legs.Walk(reference.ToString(), "approach", near);
                continue;
            }
            // Past the spot that held the player up it is a run again.
            if (_game.PlayStands.DistanceTo(held0) > 3 && runs++ < 12)
            {
                legs.Halt();
                careful = false;
                continue;
            }
            if (legs.WalkingNow is { Length: > 0 } now0) doing = now0;
            if (_game.PlayAway(reference) <= near + .6f)
            {
                ended = "";
                break;
            }
            if (legs.Walking is not { Active: true } now)
            {
                ended = _game.PlayAway(reference) <= near + 1.5f ? "" : "stopped " + legs.Walking?.Error;
                break;
            }
            if (now.Error is { Length: > 0 } error)
            {
                ended = error;
                break;
            }
            if (_game.PlayPlace != from)
            {
                ended = "came to " + _game.PlayPlace;
                break;
            }
            // Who has not got any further for a while will not get any further by waiting.
            if (_game.PlayModal || _game.PlayStands.DistanceTo(stood) > .7f)
            {
                stood = _game.PlayStands;
                since = Now;
            }
            // A shut door in the way is opened, as anybody would, before the search has tried every way around it.
            else if (Now - since > 1200 && _game.PlayShutDoor(doors) is { } shut)
            {
                doors.Add(shut);
                legs.Halt();
                await Wait(.2);
                _game.PlaySay(shut, "unlock");
                var touched = _game.PlayTouch(shut);
                await Wait(.3);
                for (var asked = Now; !_game.PlayDoorSettled(shut) && Now - asked < 6000;) await Frames(1);
                Report($"OPENNV_QUEST_OPENS {shut} touched={touched}");
                since = Now;
                legs.Walk(reference.ToString(), "approach", near);
            }
            // Down a broken floor or up a heap there is no way that is only walked. A person goes for it, and jumps where it rises.
            else if (scrambles < 8 && Now - since > 6000 && _game.PlayWay is { Length: > 0 } way)
            {
                scrambles++;
                legs.Halt();
                var got = await Scramble(way);
                stood = _game.PlayStands;
                since = got ? Now : since;
                legs.Walk(reference.ToString(), "approach", near);
                if (!got) scrambles = 8;
            }
            else if (Now - since > (_game.PlaySearch.StartsWith("no search", StringComparison.Ordinal) ? 15000u : 40000u))
            {
                ended = "wedged";
                GD.Print("OPENNV_QUEST_SEARCH " + _game.PlaySearch + " trail" + _game.PlayTrail);
                GD.Print("OPENNV_QUEST_GROUND " + _game.PlayGround(6, .25f));
                break;
            }
        }
        legs.Halt();
        // What stands a little off the ground people walk on is gone to as near as that ground reaches, and the rest straight ahead.
        if (near < 9 && _game.PlayPlace == from && (ended.Contains("source destination radius", StringComparison.Ordinal) || ended.Contains("pickable surface", StringComparison.Ordinal)))
        {
            if (!await Walk(reference, near < 4 ? 4.5f : 10) || _game.PlayPlace != from) return _game.PlayPlace != from;
            if (_game.PlayNode(reference) is { } thing) await Scramble([thing.GlobalPosition]);
            return _game.PlayPlace == from && _game.PlayAway(reference) <= near + 6;
        }
        // Three steps short of somebody, a person who is held up by a bush or a table edge goes around it by feel.
        if (ended == "wedged" && _game.PlayPlace == from && _game.PlayAway(reference) < 5 && _game.PlayNode(reference) is { } close)
            for (var tries = 0; tries < 3 && ended.Length != 0; tries++)
            {
                var at = _game.PlayStands;
                var ahead = close.GlobalPosition - at;
                var aside = new Vector3(-ahead.Z, 0, ahead.X).Normalized() * (tries == 0 ? 0 : tries == 1 ? 1.6f : -1.6f);
                await Scramble(tries == 0 ? [close.GlobalPosition] : [at + ahead * .3f + aside, close.GlobalPosition]);
                if (_game.PlayAway(reference) <= near + .6f) ended = "";
            }
        var seconds = (Now - began) / 1000.0;
        var where = _game.PlayWhere;
        if (!doing.Contains("is disabled", StringComparison.Ordinal)) Note("walk", leg, ended.Length == 0, ended.Length == 0 ? "" : $"{ended.Split(". ")[0]} while {doing} at {where}");
        Report($"OPENNV_QUEST_WALK {reference} {far.ToString("f0", CultureInfo.InvariantCulture)} m in {seconds.ToString("f0", CultureInfo.InvariantCulture)} s {(ended.Length == 0 ? "arrived" : $"STUCK {ended} while {doing} at {where}")}");
        return ended.Length == 0;
    }
}
