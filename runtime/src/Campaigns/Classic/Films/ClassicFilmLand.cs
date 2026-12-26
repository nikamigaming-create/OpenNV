using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The open land of the game, lent to a film for as long as it plays.</summary>
internal sealed class ClassicFilmLand
{
    private readonly ClassicCountry _country;
    private readonly (Node Parent, Vector3 Position, bool Visible) _home;

    /// <param name="spot">Which spot of the world map lies in the middle of the film's scene.</param>
    internal ClassicFilmLand(ClassicCountry country, Node3D film, Vector2 spot)
    {
        _country = country;
        _home = (country.GetParent(), country.Position, country.Visible);
        country.MoveTo(film);
        country.Visible = true;
        country.Anchor(spot, Vector3.Zero);
        country.Look(Vector3.Zero);
        country.Finish();
    }

    internal bool Seen { set => _country.Visible = value; }

    /// <summary>Whether anything grows on it. A film that brings its own foreground does without.</summary>
    internal bool Grown { set => _country.Growth.Visible = value; }

    /// <summary>The ground below or above a place of the scene.</summary>
    internal Vector3 Foot(Vector3 at) => _country.Foot(at);

    internal void Return()
    {
        _country.MoveTo(_home.Parent);
        _country.StandAt(_home.Position);
        _country.Visible = _home.Visible;
        _country.Growth.Visible = true;
    }
}
