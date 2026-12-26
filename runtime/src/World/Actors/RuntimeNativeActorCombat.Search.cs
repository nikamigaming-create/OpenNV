using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>What somebody in a fight does who no longer notices their foe: goes where they last saw them, looks about there, and in the end gives up.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private const double LookEvery = .2;
    // Near enough to a spot, in metres, to have looked at it.
    private const float AtTheSpot = 2.5f;
    private double _sinceLooked = LookEvery, _spotSeconds, _spotLooked;
    private int _spotsSeen;
    private Vector3 _spot;
    private Vector3? _spotSource;
    private long _heard;
    private bool _gaveUp;
    // Whoever struck this one since they last looked about. A hit is never answered from within the hit itself.
    private FalloutFormKey? _struckBy;

    private static float[] Place(Vector3 point) => [point.X, point.Y, point.Z];
    private static Vector3 Place(IReadOnlyList<float> point) => new(point[0], point[1], point[2]);

    // Whoever follows the player, and whoever was ordered to a fight, knows where to go as long as there is somewhere to go.
    private bool Steadfast => _state.PlayerTeammate || _state.Engagement?.Search is { Ordered: true };

    /// <summary>After somebody without knowing where they are.</summary>
    private bool Astray => _state.Engagement?.Search is { Lost: true } && !Steadfast;

    /// <summary>Looks for the foe a few times a second. True when this fight is over, given up or left for another one.</summary>
    private bool AdvanceSearch(RuntimeNativePlayer? player, double delta)
    {
        var state = _state.Engagement!;
        var search = state.Search ?? new();
        _sinceLooked += delta;
        if (Steadfast)
        {
            _struckBy = null;
            if (search.Lost) _state.Engagement = state with { Search = search.Finds() };
            return false;
        }
        if (state.Search is not null && _sinceLooked < LookEvery)
        {
            if (Astray) AdvanceSpot(search, delta);
            return false;
        }
        var elapsed = state.Search is null ? 0 : _sinceLooked;
        _sinceLooked = 0;
        _gaveUp = false;
        var struck = _struckBy;
        _struckBy = null;
        if (Perceives(_opponent, player))
        {
            if (search is { Lost: true, Found: true }) Cry("LostToCombat", state.Target, 2);
            _heard = _world.Noises.Order;
            _spotSource = null;
            if (!search.Found || search.Lost) _state.Engagement = state with { Search = search.Finds() };
            return false;
        }
        var actual = ActualTargetPosition(player);
        foreach (var noise in _world.Noises.Since(_heard)) if (noise.Maker == state.Target && Hears(noise))
        {
            search = search.Hears(Place(NoisePlace(noise)));
            break;
        }
        _heard = _world.Noises.Order;
        if (struck is { } by && by != state.Target && search.Lost && state.Action is "pursue" or "idle" or "flee")
        {
            // Another one is at hand while the first is not to be found.
            _state.Engagement = state with { Target = by, Search = null };
            _spotSource = null;
            return true;
        }
        // A blow out of nowhere tells which way it came, not from how far.
        if (struck == state.Target)
        {
            var way = actual - _actor.GlobalPosition;
            var most = SearchRadius(1);
            search = search.Hears(Place(_actor.GlobalPosition + way.LimitLength(most)));
        }
        var lost = search is { Lost: false, Found: true };
        var (next, givesUp) = search.Misses(elapsed, Place(search.Found ? actual : _actor.GlobalPosition), true, FalloutSearchPatience.Read(_records), Moods.Randf);
        _state.Engagement = state with { Search = next };
        if (givesUp)
        {
            GiveUp();
            return true;
        }
        if (lost) Cry("CombatToLost", state.Target, 2);
        AdvanceSpot(next, elapsed);
        return false;
    }

    /// <summary>The foe is not even here any more: another place, or not yet all of this one.</summary>
    private void AdvanceAbsence(double delta)
    {
        var state = _state.Engagement!;
        var search = state.Search ?? new(Found: true);
        var (next, givesUp) = (search with { Ordered = search.Ordered || _state.PlayerTeammate }).Misses(delta, Place(_actor.GlobalPosition), false, FalloutSearchPatience.Read(_records), Moods.Randf);
        _state.Engagement = state with { Search = next with { Ordered = search.Ordered } };
        if (givesUp) GiveUp();
    }

    private void GiveUp()
    {
        GD.Print($"OPENNV_COMBAT_GIVEN_UP reference={_state.Reference} target={_state.Engagement!.Target} found={_state.Engagement.Search?.Found} seconds={_state.Engagement.Search?.UnseenSeconds:0.0}");
        _gaveUp = true;
        _spotSource = null;
        _struckBy = null;
        StopCombat();
    }

    private float SearchRadius(int round) => _records.NumericSettings.Float("fCombatSearch" + (_context?.Player()?.Outdoors == true ? "Exterior" : "Interior") +
        (round switch { 0 => "Min", 1 => "Medium", _ => "Max" }) + "Radius") * _skeleton.UnitsToMetres;

    // First the place itself, then others round it, each time a little farther out.
    private void AdvanceSpot(FalloutTargetSearch search, double delta)
    {
        var source = search.Believed is { } believed ? Place(believed) : _actor.GlobalPosition;
        if (_spotSource != source)
        {
            _spotSource = source;
            _spot = source;
            _spotSeconds = _spotLooked = 0;
            _spotsSeen = 0;
            return;
        }
        if (_state.Engagement!.Action == "flee") return;
        _spotSeconds += delta;
        if (_actor.GlobalPosition.DistanceTo(_spot) <= AtTheSpot) _spotLooked += delta;
        var given = _spotSeconds >= _records.NumericSettings.Float("fCombatSearchAreaUpdateTime");
        if (_spotLooked < _records.NumericSettings.Float("fCombatSearchLookTime") && !(given && (_spotsSeen > 0 || _routeError is not null))) return;
        _spot = SpotAround(source, SearchRadius(_spotsSeen++));
        _spotSeconds = _spotLooked = 0;
    }

    private Vector3 SpotAround(Vector3 center, float radius)
    {
        var turn = Mathf.Tau * Moods.Randf();
        var away = radius * MathF.Sqrt(Moods.Randf());
        return Floor(center + new Vector3(MathF.Cos(turn), 0, MathF.Sin(turn)) * away) ?? center;
    }

    private Vector3? Floor(Vector3 point)
    {
        try { return ProjectPackageDestination(point); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException) { return null; }
    }
}
