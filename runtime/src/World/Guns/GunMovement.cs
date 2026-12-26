using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Guns;

/// <summary>
/// How a gun is loaded by hand, taken from its own loading movement: what the free hand carries into it is what goes in, and the part that
/// goes back and forth for it is what is worked. All times are seconds of that movement.
/// </summary>
/// <param name="Feed">What is carried in, the held piece first and then whatever travels with it.</param>
/// <param name="Out">When what was in the gun leaves it, or nothing where the movement starts with the hand already away.</param>
/// <param name="Near">When what goes in is at the mouth, and <paramref name="In"/> when it is home.</param>
/// <param name="Work">The part that is worked: <paramref name="From"/> it starts, by <paramref name="Peak"/> it is all the way, <paramref name="Back"/> it starts home and <paramref name="End"/> it is there.</param>
/// <param name="Lies">What goes in stays to be seen in the gun, as a magazine does and a speed loader does not.</param>
/// <param name="FeedHeld">When the hand has what goes in the way it carries it, and <paramref name="WorkHeld"/> when it has the worked part, if it ever does.</param>
internal sealed record GunMovement(GunHandling How, int[] Feed, float? Out, float Near, float In, int? Work, float From, float Peak, float Back, float End, bool Lies, float? FeedHeld, float? WorkHeld)
{
    private const float Mouth = .11f;

    internal const string FirstPerson = "meshes/characters/_1stperson";

    /// <summary>The movement that loads a weapon, as somebody seeing through their own eyes makes it, and what it says about loading it by hand.</summary>
    internal static (GunMotion Motion, GunMovement? Movement, string Why)? For(FalloutWeaponPresentation weapon, RuntimeLiveContentSource content, float units)
    {
        const string first = FirstPerson;
        var clips = content.ActorAnimations;
        if (weapon.ReloadAnimation == 255 || weapon.Model?.ModelPath is not { } model || weapon.FindReload(clips, first, weapon.ReloadGroup) is not { } loading || clips.Find(first, weapon.AnimationGroup + "aim") is not { } hold) return null;
        FalloutNifFile Open(string path) => content.TryRead(path, null, out var bytes, out _) ? FalloutNifFile.Read(bytes) : throw new FileNotFoundException(path);
        var skeleton = Open(first + "/skeleton.nif");
        var gun = Open(model);
        var pose = Open(hold);
        var motion = GunMotion.Read(skeleton, gun, pose, Open(loading), units);
        var firing = clips.Variants(first, weapon.AnimationGroup + weapon.AttackGroup).FirstOrDefault();
        var movement = Read(motion, firing is null ? null : GunMotion.Read(skeleton, gun, pose, Open(firing), units), weapon.ReloadAnimation is >= 19 and <= 22 ? 1 : 0, out var why);
        movement?.How.Validate(weapon.Form.ToString());
        return (motion, movement, why);
    }

    /// <summary>The time in the movement at which the worked part is so far from home.</summary>
    internal float TimeAt(GunMotion motion, float share)
    {
        if (Work is not { } piece || share <= 0) return From;
        var moments = motion.Moments;
        var opening = Peak - From > .02f;
        var (start, stop) = opening ? (From, Peak) : (Back, End);
        var home = motion.At(opening ? From : End)[piece];
        float Away(Transform3D place) => (home * motion.Middles[piece]).DistanceTo(place * motion.Middles[piece]) + .05f * Turn(home, place);
        var span = moments.Where(moment => moment.Time >= start - .0001f && moment.Time <= stop + .0001f).ToArray();
        if (!opening) Array.Reverse(span);
        var most = span.Max(moment => Away(moment.Pieces[piece]));
        var last = span[0];
        foreach (var moment in span)
        {
            float before = Away(last.Pieces[piece]) / most, now = Away(moment.Pieces[piece]) / most;
            if (now >= share * .999f) return now - before < .0001f ? moment.Time : Mathf.Lerp(last.Time, moment.Time, Math.Clamp((share - before) / (now - before), 0, 1));
            last = moment;
        }
        return last.Time;
    }

    /// <summary>Nothing for a gun whose movement shows nothing going into it.</summary>
    /// <param name="firing">Its movement when fired, which tells a slide that goes back by itself from a bolt the hand has to work.</param>
    /// <param name="each">How many rounds one go puts in, or 0 when it fills the gun.</param>
    internal static GunMovement? Read(GunMotion motion, GunMotion? firing, int each, out string why)
    {
        why = "";
        var moments = motion.Moments;
        var last = moments.Length - 1;
        var pieces = Enumerable.Range(0, motion.Names.Length).ToArray();
        if (pieces.Length == 0)
        {
            why = "nothing on the gun moves";
            return null;
        }
        Vector3 At(int piece, int k) => moments[k].Pieces[piece] * motion.Middles[piece];
        // A turn counts as far as a thing the size of a lever moves by it.
        float Moved(int piece, Transform3D from, int k) => (from * motion.Middles[piece]).DistanceTo(At(piece, k)) + .05f * Turn(from, moments[k].Pieces[piece]);
        // With some guns the original's right hand leaves the grip to do it. Here the free hand always does.
        bool Rides(int piece, int k, bool other)
        {
            var step = At(piece, k).DistanceTo(At(piece, k + 1));
            if (step < .0008f) return false;
            var (now, then) = other ? (moments[k].Right, moments[k + 1].Right) : (moments[k].Hand, moments[k + 1].Hand);
            return (then * now.AffineInverse() * At(piece, k)).DistanceTo(At(piece, k + 1)) < step * .3f + .0003f;
        }
        bool Held(int piece, int k) => Rides(piece, k, false);
        // Fingers push a round in as well as carry it, so what counts is how much less it moves in the hand than on the gun.
        float With(int piece, int k, bool other)
        {
            var (now, then) = other ? (moments[k].Right, moments[k + 1].Right) : (moments[k].Hand, moments[k + 1].Hand);
            return At(piece, k).DistanceTo(At(piece, k + 1)) - (then * now.AffineInverse() * At(piece, k)).DistanceTo(At(piece, k + 1));
        }
        var carried = pieces.Select(piece => Enumerable.Range(0, last).Where(k => moments[k].Shown[piece]).Sum(k => MathF.Max(0, MathF.Max(With(piece, k, false), With(piece, k, true))))).ToArray();
        var far = pieces.Select(piece => Enumerable.Range(0, last + 1).Max(k => At(piece, k).DistanceTo(motion.Rest[piece] * motion.Middles[piece]))).ToArray();
        // Of what is carried together the biggest is what the hand has hold of: the magazine and not the round on top of it. A single round is what
        // comes in from afar in plain sight, which neither a lever nor an empty case does.
        bool Comes(int piece)
        {
            // An empty case lies in the gun to begin with. A round that goes in is out of sight from then on.
            if (moments[0].Shown[piece] && At(piece, 0).DistanceTo(motion.Rest[piece] * motion.Middles[piece]) < .03f) return false;
            return Enumerable.Range(0, last).Where(k => moments[k].Shown[piece]).Sum(k => At(piece, k).DistanceTo(At(piece, k + 1))) > .05f;
        }
        var single = each > 0 ? pieces.Where(piece => far[piece] > .09f && Comes(piece)).ToArray() : [];
        var top = carried.Max();
        var feed = single.Length > 0 ? single.MaxBy(piece => carried[piece] + far[piece]) : pieces.Where(piece => carried[piece] >= top * .7f && far[piece] > .1f).DefaultIfEmpty(Array.IndexOf(carried, top)).MaxBy(piece => motion.Sizes[piece]);
        if (single.Length == 0 && (carried[feed] < .12f || far[feed] < .12f))
        {
            why = "the hand carries nothing in: " + string.Join(", ", pieces.OrderByDescending(piece => far[piece]).Take(6).Select(piece => $"{motion.Names[piece]} {carried[piece] * 100:0}/{far[piece] * 100:0} cm"));
            return null;
        }

        // Home is where it rests in the gun. What only brings the rounds, and is thrown away, is home where the hand stops with it longest.
        // A round laid in a tray is home even while the tray is still open, so its place is taken from the piece it rides on.
        var under = motion.Riding[feed];
        Transform3D On(int k) => under < 0 ? moments[k].Pieces[feed] : moments[k].Pieces[under].AffineInverse() * moments[k].Pieces[feed];
        var rest = under < 0 ? motion.Rest[feed] : motion.Rest[under].AffineInverse() * motion.Rest[feed];
        float Away(int k) => (On(k) * motion.Middles[feed]).DistanceTo(rest * motion.Middles[feed]);
        Transform3D home;
        var visits = Enumerable.Range(0, last + 1).Where(k => Away(k) < .012f && Turn(rest, On(k)) < .3f).ToArray();
        int arrive;
        var gone = visits.Length == 0 ? -1 : Enumerable.Range(0, visits[^1]).LastOrDefault(k => Away(k) > .05f, -1);
        if (gone >= 0 && (single.Length == 0 || moments[visits.First(k => k > gone)].Shown[feed]))
        {
            // Once it is all but home and lies still, it is home. A lid may still settle on it.
            var settled = Enumerable.Range(gone + 1, last - gone).FirstOrDefault(k => Away(k) < .03f && Enumerable.Range(k, Math.Min(12, last - k) + 1).All(n => At(feed, n).DistanceTo(At(feed, k)) < .003f), last);
            arrive = Math.Min(settled, visits.First(k => k > gone));
            home = moments[arrive].Pieces[feed];
        }
        else if (single.Length > 0)
        {
            var seen = Enumerable.Range(0, last + 1).First(k => moments[k].Shown[feed]);
            var lost = Enumerable.Range(seen, last + 1 - seen).TakeWhile(k => moments[k].Shown[feed]).Last();
            var stays = At(feed, lost);
            arrive = Enumerable.Range(seen, lost - seen + 1).First(k => Enumerable.Range(k, lost - k + 1).All(n => At(feed, n).DistanceTo(stays) < .004f));
            home = moments[arrive].Pieces[feed];
        }
        else
        {
            var picked = Enumerable.Range(0, last).FirstOrDefault(k => At(feed, k).DistanceTo(At(feed, 0)) > .12f, -1);
            if (picked < 0)
            {
                why = "what is carried never comes near";
                return null;
            }
            // It comes nearest to what stands open for it.
            var open = pieces.Where(piece => piece != feed && carried[piece] < .3f && far[piece] < .22f).DefaultIfEmpty(-1).MaxBy(piece => piece < 0 ? 0 : Enumerable.Range(0, last + 1).Sum(k => Moved(piece, motion.Rest[piece], k)) * motion.Sizes[piece]);
            var shown = Enumerable.Range(picked, last - picked - 3).Where(k => moments[k].Shown[feed] && At(feed, k).Length() < .5f).ToArray();
            if (shown.Length == 0)
            {
                why = "what is carried never comes near";
                return null;
            }
            var stands = open < 0 ? [] : shown.Where(k => Moved(open, motion.Rest[open], k) > .02f).ToArray();
            arrive = stands.Length > 0 ? stands.MinBy(k => At(feed, k).DistanceTo(At(open, k))) : shown.MinBy(k => Enumerable.Range(k, 4).Sum(n => At(feed, n).DistanceTo(At(feed, n + 1))));
            // What is held still far beside the gun is only looked at there. It goes in where it comes nearest to it.
            if (stands.Length == 0 && MathF.Abs(At(feed, arrive).Z) > .25f) arrive = shown.MinBy(k => At(feed, k).DistanceTo(motion.Rest[feed] * motion.Middles[feed]));
            home = moments[arrive].Pieces[feed];
        }
        var lies = each == 0 && gone >= 0;
        var goal = home * motion.Middles[feed];
        var near = Enumerable.Range(0, arrive).LastOrDefault(k => At(feed, k).DistanceTo(goal) >= Mouth, -1);
        if (goal.X < -.55f)
        {
            why = "it goes in behind the shoulder, where the free hand does not reach";
            return null;
        }
        if (near < 0) near = Enumerable.Range(0, arrive).DefaultIfEmpty(0).MaxBy(k => At(feed, k).DistanceTo(goal));
        var way = At(feed, near) - goal;
        if (way.Length() < .02f)
        {
            why = "what is carried has no way in";
            return null;
        }
        int? leaves = Away(0) < .01f ? Enumerable.Range(0, last + 1).FirstOrDefault(k => Away(k) > .01f, 0) : null;
        var with = pieces.Where(piece => piece != feed && moments[near].Shown[piece] && Enumerable.Range(near, arrive - near).All(k =>
            (moments[k + 1].Pieces[feed] * moments[k].Pieces[feed].AffineInverse() * At(piece, k)).DistanceTo(At(piece, k + 1)) < .002f) && At(piece, near).DistanceTo(At(piece, arrive)) > way.Length() * .5f).ToArray();

        // The part that is worked: one that goes there and back once the gun is loaded, or else one that stood open for it.
        // Nobody cocks a hammer or pulls a trigger with the other hand, and dials turn by themselves.
        bool Small(int piece) => Idle.Any(word => motion.Names[piece].Contains(word, StringComparison.OrdinalIgnoreCase));
        var others = pieces.Where(piece => !Small(piece) && piece != feed && !with.Contains(piece) && !(far[piece] > .22f && carried[piece] < far[piece])).ToArray();
        var ends = others.ToDictionary(piece => piece, piece => MathF.Min(Moved(piece, motion.Rest[piece], 0), Moved(piece, motion.Rest[piece], last)) < .004f ? motion.Rest[piece] : moments[last].Pieces[piece]);
        var most = others.ToDictionary(piece => piece, piece => Enumerable.Range(arrive, last - arrive + 1).Max(k => Moved(piece, ends[piece], k)));
        const float Least = .014f;
        int? work = null;
        int from = 0, peak = 0, back = 0, end = 0;
        var opens = false;
        float Pulled(int piece) => Enumerable.Range(arrive, last - arrive).Any(k => Held(piece, k) && Moved(piece, ends[piece], k) > Least * .5f) ? 1 : 0;
        var strokes = others.Where(piece => most[piece] >= Least && Moved(piece, ends[piece], arrive) < most[piece] * .3f).ToArray();
        var stood = others.Where(piece => most[piece] >= Least && Moved(piece, ends[piece], arrive) >= most[piece] * .3f).ToArray();
        float Matters(int piece) => Pulled(piece) * .02f + MathF.Min(most[piece], .1f) * MathF.Min(motion.Sizes[piece], .3f);
        // Bringing up the first round is the thing to do by hand, unless what does it is a mere trifle beside what stands open.
        if (strokes.Length > 0 && strokes.Max(Matters) * 2 >= stood.Select(Matters).DefaultIfEmpty(0).Max())
        {
            var piece = strokes.MaxBy(Matters);
            work = piece;
            peak = Enumerable.Range(arrive, last - arrive + 1).First(k => Moved(piece, ends[piece], k) > most[piece] * .97f);
            from = Enumerable.Range(arrive, peak - arrive + 1).Last(k => Moved(piece, ends[piece], k) < most[piece] * .04f || k == arrive);
        }
        else if (stood.Length > 0)
        {
            var piece = stood.MaxBy(Matters);
            work = piece;
            opens = true;
            peak = Enumerable.Range(0, arrive + 1).First(k => Moved(piece, ends[piece], k) > most[piece] * .97f || k == arrive);
            from = Enumerable.Range(0, peak + 1).Last(k => Moved(piece, ends[piece], k) < most[piece] * .04f || k == 0);
        }
        GunWork? how = null;
        int? pulls = null;
        if (work is { } moving)
        {
            back = Enumerable.Range(Math.Max(peak, opens ? arrive : peak), last + 1 - Math.Max(peak, opens ? arrive : peak)).Last(k => Moved(moving, ends[moving], k) > most[moving] * .97f || k == Math.Max(peak, opens ? arrive : peak));
            end = Enumerable.Range(back, last - back + 1).First(k => Moved(moving, ends[moving], k) < most[moving] * .04f || k == last);
            var shut = ends[moving];
            var turned = Turn(shut, moments[peak].Pieces[moving]);
            var slid = moments[peak].Pieces[moving].Origin - shut.Origin;
            // What the shot itself throws back springs home. What moves only afterwards, or not at all, is the hand's to move.
            var itself = firing is null ? -1 : Array.IndexOf(firing.Names, motion.Names[moving]);
            var springs = false;
            var cycles = false;
            if (itself >= 0)
            {
                var shots = firing!.Moments;
                float Shot(int k) => (shots[k].Pieces[itself] * firing.Middles[itself]).DistanceTo(shots[^1].Pieces[itself] * firing.Middles[itself]) + .05f * Turn(shots[k].Pieces[itself], shots[^1].Pieces[itself]);
                var throws = Enumerable.Range(0, shots.Length).Max(Shot);
                cycles = throws >= Least * .6f;
                springs = cycles && shots[Enumerable.Range(0, shots.Length).First(k => Shot(k) > throws * .6f)].Time < .2f;
            }
            var slides = turned < .35f && slid.Length() > .012f;
            if (itself < 0 && slides && !opens) springs = true;
            var held = Enumerable.Range(from, end - from).Where(k => Held(moving, k)).ToArray();
            if (held.Length > 0) pulls = held[held.Length / 2];
            // The hand's own road where it had hold of the part, else that of the part's middle.
            var chambers = !opens || cycles;
            Vector3 grab, road;
            if (pulls is { } had)
            {
                var grip = moments[had].Pieces[moving].AffineInverse() * (moments[had].Hand * new Vector3(0, 0, 0));
                grab = shut * grip;
                road = moments[peak].Pieces[moving] * grip - grab;
            }
            else
            {
                grab = shut * motion.Middles[moving];
                road = At(moving, peak) - grab;
            }
            if (road.Length() < .02f) road = road.LengthSquared() < .000001f ? new Vector3(-.03f, 0, 0) : road.Normalized() * .03f;
            how = new(motion.Names[moving], Row(road.LimitLength(.3f)), Row(grab), springs, springs && opens, chambers, Name: slides ? springs ? "slide" : "bolt" : chambers ? "lever" : "cover");
        }
        var takes = Enumerable.Range(near, arrive - near).Where(k => Held(feed, k)).ToArray();
        var handling = new GunHandling(new(each > 0 ? "rounds" : "magazine", motion.Names[feed], Row(way), Row(goal), Open: opens && how is { Springs: false, Chambers: false }, Each: Math.Max(1, each)), how);
        return new(handling, [feed, .. with], leaves is { } k0 ? moments[k0].Time : null, moments[near].Time, moments[arrive].Time, work, moments[from].Time, moments[peak].Time, moments[back].Time, moments[end].Time, lies,
            takes.Length > 0 ? moments[takes[takes.Length / 2]].Time : null, pulls is { } p ? moments[p].Time : null);
    }

    private static readonly string[] Idle = ["hammer", "trigger", "needle", "indicator", "switch", "shell", "bullet", "cylinder"];
    private static float[] Row(Vector3 at) => [at.X, at.Y, at.Z];
    private static float Turn(Transform3D a, Transform3D b) => a.Basis.Orthonormalized().GetRotationQuaternion().AngleTo(b.Basis.Orthonormalized().GetRotationQuaternion());
}
