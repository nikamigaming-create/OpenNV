namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>People who stand in somebody's way, looked up by where they stand.</summary>
internal sealed class TacticsCrowd
{
    // Two people beside each other are at least this far apart, from middle to middle.
    private const int Apart = 3;

    private readonly ILookup<(int X, int Z), TacticsBox> _bodies;

    internal TacticsCrowd(IEnumerable<TacticsSoldier> people) =>
        _bodies = people.SelectMany(body => Around(body.Foothold), (body, column) => (Column: column, body.Body)).ToLookup(one => one.Column, one => one.Body);

    /// <summary>Whether somebody already stands where a body would be.</summary>
    internal bool Takes(TacticsFoothold place, TacticsBox body)
    {
        foreach (var other in _bodies[(place.X, place.Z)])
            if (other.Touches(body)) return true;
        return false;
    }

    /// <summary>The columns in which nobody else can stand upright.</summary>
    private static IEnumerable<(int X, int Z)> Around(TacticsFoothold place)
    {
        for (var z = place.Z - Apart; z <= place.Z + Apart; z++)
            for (var x = place.X - Apart; x <= place.X + Apart; x++) yield return (x, z);
    }
}
