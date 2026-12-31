using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>Somebody goes to look what they heard: whose noise it was, where, how long they have been on the way and how long they have looked round. Places are in metres.</summary>
internal sealed record FalloutInvestigation(FalloutFormKey Maker, IReadOnlyList<float> Place, double Seconds = 0, double OnTheWay = 0, double Looking = 0,
    IReadOnlyList<float>? Position = null, IReadOnlyList<float>? Rotation = null)
{
    internal void Validate()
    {
        static bool Wrong(IReadOnlyList<float>? values, int count) => values is null || values.Count != count || values.Any(value => !float.IsFinite(value));
        static bool Backwards(double seconds) => !double.IsFinite(seconds) || seconds < 0;
        if (string.IsNullOrWhiteSpace(Maker.OwnerPlugin) || Maker.ObjectId == 0 || Wrong(Place, 3) || Backwards(Seconds) || Backwards(OnTheWay) || Backwards(Looking) ||
            (Position is null) != (Rotation is null) || Position is not null && (Wrong(Position, 3) || Wrong(Rotation, 4) || MathF.Abs(Rotation!.Sum(value => value * value) - 1) > .001f))
            throw new InvalidDataException("Saved search for the cause of a noise is invalid.");
    }

    /// <summary>Another noise by somebody else or elsewhere: the way starts over from here.</summary>
    internal FalloutInvestigation Turns(FalloutFormKey maker, IReadOnlyList<float> place) => this with { Maker = maker, Place = place, OnTheWay = 0, Looking = 0 };

    /// <summary>Goes on walking, or looks round once there. It is over when nothing turned up, or when the way was too long.</summary>
    internal (FalloutInvestigation State, bool Over) Advance(double delta, bool there, FalloutSearchPatience patience)
    {
        if (!double.IsFinite(delta) || delta < 0) throw new InvalidDataException("A search goes forward in time.");
        var next = there || Looking > 0 ? this with { Seconds = Seconds + delta, Looking = Looking + delta } : this with { Seconds = Seconds + delta, OnTheWay = OnTheWay + delta };
        return (next, next.Looking >= patience.NeverSeen || next.OnTheWay >= patience.Away);
    }
}
