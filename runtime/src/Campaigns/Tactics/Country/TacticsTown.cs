using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>A mission as it stands in the land, with its ground, its houses and all that goes on in it. It stays the same town whatever becomes of its doors.</summary>
/// <param name="shift">Where in the land the beginning of the mission's own space lies, in whole units, so that the squares of both agree.</param>
internal sealed class TacticsTown(TacticsDistrict district, TacticsMissionSetup setup, TacticsRim rim, TacticsPoint shift)
{
    internal TacticsDistrict District { get; } = district;
    internal TacticsMissionSetup Setup { get; } = setup;
    internal TacticsRim Rim { get; } = rim;
    internal TacticsPoint Shift { get; } = shift;

    /// <param name="corner">Where the land begins, in metres of the scene.</param>
    internal static TacticsTown Of(TacticsDistrict district, TacticsMissionSetup setup, Vector2 corner)
    {
        var land = setup.World.Scenery?.Land ?? throw new InvalidDataException($"{district.Node.File} has no ground of its own.");
        var beginning = district.World(default);
        return new(district, setup, new(land, setup.Mission.File.Map), ShiftOf(new(beginning.X - corner.X, beginning.Y - TacticsCountryGround.Lowered, beginning.Z - corner.Y)));
    }

    private static TacticsPoint ShiftOf(Vector3 metres)
    {
        var units = (metres / TacticsPoint.Metres).Round();
        return new((int)units.X, (int)units.Y, -(int)units.Z);
    }

    private TacticsMap Map => Setup.Mission.File.Map;

    internal Vector3 Metres => new Vector3(Shift.X, Shift.Y, -Shift.Z) * TacticsPoint.Metres;

    /// <summary>The ground of the mission in the land, seen from above, in metres.</summary>
    internal Rect2 Field
    {
        get
        {
            var (least, most) = ((Vector2)Rim.Bounds.Position * TacticsRim.StepMetres, (Vector2)Rim.Bounds.End * TacticsRim.StepMetres);
            return new(Metres.X + least.X, Metres.Z - most.Y, most.X - least.X, most.Y - least.Y);
        }
    }

    /// <summary>How far a spot of the land lies outside of that ground, in metres.</summary>
    internal float Distance(Vector2 ground)
    {
        var field = Field;
        return ground.DistanceTo(ground.Clamp(field.Position, field.End));
    }

    /// <summary>The spot of the rim nearest to one of the land.</summary>
    internal Vector2 OnRim(Vector2 ground) => Rim.Nearest(new Vector2(ground.X - Metres.X, Metres.Z - ground.Y) / TacticsRim.StepMetres);

    /// <summary>Whether somebody stands in the part of the mission that is played in.</summary>
    /// <param name="deep">How many units they have to be within its edges.</param>
    internal bool Holds(TacticsSpot spot, int deep = 0)
    {
        var (x, z) = (spot.X - Shift.X, spot.Z - Shift.Z);
        return x >= Map.From.X + deep && x <= Map.To.X - deep && z >= Map.From.Z + deep && z <= Map.To.Z - deep;
    }

    /// <summary>The spot in that part which is nearest to one, both in the mission's own units.</summary>
    internal TacticsSpot Inside(TacticsSpot spot, int deep) =>
        spot with { X = Math.Clamp(spot.X, Map.From.X + deep, Map.To.X - deep), Z = Math.Clamp(spot.Z, Map.From.Z + deep, Map.To.Z - deep) };

    /// <summary>How many metres somebody has to go to get into it.</summary>
    internal float MetresTo(TacticsSpot spot)
    {
        var (x, z) = (spot.X - Shift.X, spot.Z - Shift.Z);
        return new Vector2(x - Math.Clamp(x, Map.From.X, Map.To.X), z - Math.Clamp(z, Map.From.Z, Map.To.Z)).Length() * TacticsPoint.Metres;
    }

    private TacticsSolids? _solids;

    /// <summary>Everything solid in it as it stands in the land, to where its ground ends.</summary>
    internal TacticsSolids Solids => _solids ??= SolidsWith(TacticsGate.All(Setup.Content.Install, Setup.Mission.File.Entities));

    /// <summary>The squad has been here, and leaves the doors as they are now.</summary>
    internal void Leave(IEnumerable<TacticsGate> doors) => _solids = SolidsWith(doors);

    private TacticsSolids SolidsWith(IEnumerable<TacticsGate> doors)
    {
        var (least, most) = (Rim.Bounds.Position * TacticsRim.Step, Rim.Bounds.End * TacticsRim.Step);
        return new(Map, new(least.X, 0, least.Y), new(most.X, 0, most.Y), Shift, doors.Where(door => !door.IsOpen).Select(door => door.Box).Concat(Rim.Fillings()));
    }
}
