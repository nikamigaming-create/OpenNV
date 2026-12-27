using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>The part of a game that is spent in open land: from one mission into the next on foot, without anything that hides the change.</summary>
internal sealed partial class TacticsTour
{
    // Whoever comes this near to a town will soon want to see its people, in metres.
    private const float Soon = 250;
    // So many units inside of it the foremost of the squad may be before the mission begins, if the others are still outside.
    private const int Deep = 48, Inside = 3;
    // While the squad walks, only little time of each picture may be taken for what is to come.
    private const ulong MillisecondsOnTheWay = 2;

    /// <summary>A town whose mission is made ready while the squad walks towards it.</summary>
    private sealed record Coming(TacticsTown Town, TacticsScene Scene)
    {
        internal Task Work { get; set; } = Task.CompletedTask;
        internal bool IsForgotten { get; set; }
    }

    private TacticsCountryView? _country;
    private TacticsAfieldSetup? _afield;
    private Coming? _next;

    /// <summary>The stretch that a mission lies in or that goes by this name, if it can be shown: only the later game has what it is made of.</summary>
    private TacticsStretch? Stretch(string mission) => _scenery is null ? null : TacticsStretch.Named(mission) ?? TacticsStretch.With(mission);

    /// <summary>Whether the squad is in the land when it is there, and in which of its towns.</summary>
    private bool InCountry(string mission, out TacticsTown? town)
    {
        town = _country?.Side.TownOf(mission);
        return town is not null || _country?.Side.Stretch.Name == mission;
    }

    private TacticsSetup SetupOf(TacticsTown? town) => town is null ? _afield! : town.Setup;

    /// <summary>Builds the land round a mission, unless it stands already. What lies beneath the land is entered by itself.</summary>
    private async Task Raise(string mission)
    {
        var stretch = Stretch(mission);
        if (stretch is null && TacticsStretch.Named(mission) is not null) throw new InvalidDataException("Open land can only be shown with the data of the later game.");
        if (_country is not null && _country.Side.Stretch != stretch)
        {
            _country.Free();
            _country = null;
        }
        if (stretch is null) return;
        if (stretch.HasDoor(mission))
        {
            PutAway();
            return;
        }
        if (_country is null)
        {
            var roads = await Roads();
            var side = await Task.Run(() =>
            {
                using var painting = TacticsAtlas.Paint(_content.Install, _content.Campaign.File);
                return TacticsCountryside.Read(_content, roads, stretch, _scenery!, (corner, length) =>
                {
                    using var piece = painting.GetRegion(new(corner, Vector2I.One * length));
                    return piece.GetData();
                });
            });
            _afield = await Task.Run(() => TacticsAfieldSetup.Read(_content, side));
            AddChild(_country = new(side));
            await Carry(_country.Furnish(_maker, _maker.Assets!), MillisecondsBehindCurtain);
        }
        else if (!_country.IsInsideTree()) AddChild(_country);
        _country.StandAt(_country.Side.TownOf(mission));
    }

    /// <summary>Takes the land out of sight while the squad is elsewhere. It is as it was when they come back.</summary>
    private void PutAway()
    {
        if (_country?.IsInsideTree() == true) RemoveChild(_country);
    }

    public override void _ExitTree()
    {
        if (_country?.IsInsideTree() == false) _country.Free();
    }

    private void SettleCountry(TacticsScene scene)
    {
        if (InCountry(scene.Setup.Name, out var town) && scene.Play!.Command.Members is [var first, ..]) _country!.Settle(first.Spot.Metres() + (town?.Metres ?? Vector3.Zero));
    }

    private void Locate(TacticsScene afield)
    {
        if (Foremost(afield) is { } first) _journey.MoveTo(_country!.Side.Located(first.Spot));
    }

    private static TacticsSoldier? Foremost(TacticsScene scene) => scene.Play!.Command.Chosen.FirstOrDefault() ?? scene.Play.Command.Members.FirstOrDefault(soldier => soldier.IsHere);

    /// <summary>The squad leaves the land by where it ends, or looks at the world map.</summary>
    private Task LeaveCountry(TacticsScene afield)
    {
        Locate(afield);
        _journey.Return(afield.Play!, afield.Setup.Name);
        return ShowMap();
    }

    /// <summary>The mission is over, and the squad goes on in the land it lies in.</summary>
    private async Task WalkOn(TacticsScene before, TacticsStretch stretch)
    {
        if (_country?.Side.TownOf(before.Setup.Name) is not { } town)
        {
            await Enter(stretch.Name, null, BeforeDoor(before.Setup.Name, await Side(stretch)));
            return;
        }
        var doors = before.Play!.Board.Gates;
        await Task.Run(() => town.Leave(doors));
        var afield = Stage(_afield! with { Squad = [.. _journey.Squad] }, _country.Around(null));
        await Change(before, afield, null, town.Metres);
    }

    private async Task<TacticsCountryside> Side(TacticsStretch stretch)
    {
        _curtain.Begin();
        await Raise(stretch.Name);
        return _country!.Side;
    }

    private static TacticsArrival[] BeforeDoor(string mission, TacticsCountryside side) => [new(side.Before(mission), side.AwayFrom(mission), TacticsStance.Stand)];

    /// <summary>Those who are still on their feet, with how each of them stands and where they go.</summary>
    private static (TacticsTraveller[] Squad, TacticsArrival[] Arrivals) Travelling(TacticsScene scene)
    {
        var here = scene.Play!.Command.Members.Where(soldier => soldier.IsHere).ToArray();
        return (Array.ConvertAll(here, TacticsTraveller.Of), Array.ConvertAll(here, TacticsArrival.Of));
    }

    /// <summary>
    /// Lets the squad go on in another scene of the same land. Everything it takes is made while they still walk in the old one, so that from
    /// one picture to the next only the numbers change by which places are counted.
    /// </summary>
    /// <param name="moved">Where the beginning of the old space lies in the new one.</param>
    private async Task Change(TacticsScene before, TacticsScene next, TacticsTown? town, Vector3 moved)
    {
        var by = moved.Units();
        TacticsTraveller[] squad;
        TacticsPlay play;
        do
        {
            squad = Travelling(before).Squad;
            var setup = next.Setup with { Squad = squad, Arrivals = [.. Travelling(before).Arrivals.Select(arrival => Within(town, arrival.Moved(by)))] };
            play = await Task.Run(() => next.NewPlay(setup));
            if (next.People.IsEmpty) await Carry(next.Embody(_maker, play), MillisecondsOnTheWay);
            // Should they have changed once more meanwhile, they wait for the next try.
            before.IsHeld = !TacticsGameSave.AreSame(squad, Travelling(before).Squad);
        } while (before.IsHeld);
        var arrivals = Travelling(before).Arrivals.Select(arrival => Within(town, arrival.Moved(by))).ToArray();
        TacticsAfield.Bring(play, squad.Length, arrivals);
        if (before.Setup is TacticsAfieldSetup) _journey.Return(before.Play!, before.Setup.Name);
        if (town?.District.Node.Place is { } place) _journey.MoveTo(place);
        _before = _journey.Save();
        next.Position = Vector3.Zero;
        _country!.StandAt(town);
        next.ComeIn(next.Setup with { Squad = squad, Arrivals = arrivals }, play, before, moved);
        (before.ProcessMode, before.Visible) = (ProcessModeEnum.Disabled, false);
        before.QueueFree();
        Scene = next;
    }

    /// <summary>In a mission nobody can stand outside of the part that is played in.</summary>
    private static TacticsArrival Within(TacticsTown? town, TacticsArrival arrival) => town is null ? arrival : arrival with { Spot = town.Inside(arrival.Spot, Inside) };

    public override void _Process(double delta)
    {
        if (_changes || Scene is not { Setup: TacticsAfieldSetup, Play: { } play } scene || _country is null || Foremost(scene) is not { } first) return;
        _next?.Scene.AdvanceWaiting(delta, scene.Hand);
        if (_next?.Work.IsFaulted == true) Do(() => _next.Work);
        else if (TacticsCountryside.IsAtEnd(first.Spot)) Do(() => LeaveCountry(scene));
        else if (_country.Side.DoorAt(first.Spot) is { } door && IsOpen(door)) Do(() => GoBelow(scene, door.Node.File));
        else if (_country.Side.Towns.Where(town => IsOpen(town.District)).MinBy(town => town.MetresTo(first.Spot)) is { } town) Near(scene, town, first, play);
    }

    private bool IsOpen(Content.TacticsDistrict place) => _journey.Open.Any(open => open.File == place.Node.File);

    private Task GoBelow(TacticsScene afield, string mission)
    {
        Locate(afield);
        _journey.Return(afield.Play!, afield.Setup.Name);
        return Enter(mission, null);
    }

    private void Near(TacticsScene scene, TacticsTown town, TacticsSoldier first, TacticsPlay play)
    {
        if (town.MetresTo(first.Spot) > Soon) return;
        var isIn = town.Holds(first.Spot, Deep) || play.Command.Members.Where(soldier => soldier.IsHere).All(soldier => town.Holds(soldier.Spot, Inside));
        if (_next is null) Prepare(scene, town);
        else if (isIn && _next.Town != town)
        {
            ForgetNext();
            Prepare(scene, town);
        }
        if (isIn) Do(() => CrossInto(scene, _next!));
    }

    private async Task CrossInto(TacticsScene scene, Coming coming)
    {
        await coming.Work;
        _next = null;
        await Change(scene, coming.Scene, coming.Town, -coming.Town.Metres);
    }

    /// <summary>Lets the people of a town take their places while the squad is still on its way there.</summary>
    private void Prepare(TacticsScene afield, TacticsTown town)
    {
        var scene = Stage(town.Setup with { Squad = Travelling(afield).Squad }, _country!.Around(town));
        scene.Position = town.Metres;
        _next = new(town, scene);
        _next.Work = Fill(_next);
    }

    private async Task Fill(Coming coming)
    {
        var play = await Task.Run(coming.Scene.NewPlay);
        await Carry(coming.Scene.Embody(_maker, play).TakeWhile(_ => !coming.IsForgotten), MillisecondsOnTheWay);
        if (coming.IsForgotten) coming.Scene.QueueFree();
        else coming.Scene.Await(play);
    }

    private void ForgetNext()
    {
        if (_next is not { } coming) return;
        coming.IsForgotten = true;
        if (coming.Work.IsCompleted) coming.Scene.QueueFree();
        _next = null;
    }
}
