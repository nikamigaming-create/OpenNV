using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The quay she has lain at for eighty years. Her ropes tear one after the other, and she slides out past the cranes.</summary>
internal sealed partial class ClassicTankerFilm
{
    /// <summary>Where she lies, with her bow to the harbour's mouth.</summary>
    private static readonly Vector3 Berth = new(-14.4f, 0, 0);
    /// <summary>The ropes that hold her: how far each reaches to her rail, and when it tears.</summary>
    private static readonly (float Reach, float Tears)[] Moorings = [(12.5f, 2.1f), (25, 3.0f), (7.9f, 4.6f), (19.1f, 5.2f)];

    private readonly ClassicFilmSea _harbour = new(swell: .12f, new Color("16211f"));
    /// <summary>The evening sun is too low to reach the deck between ship and cranes, so the picture from above has a light of its own.</summary>
    private readonly DirectionalLight3D _slanting = new() { LightColor = new("ffc27a"), LightEnergy = 1.5f, ShadowEnabled = true, DirectionalShadowMaxDistance = 160 };
    private readonly (Node3D Whole, Node3D Torn, Basis Taut)[] _ropes = new (Node3D, Node3D, Basis)[Moorings.Length];
    private Node3D _leaving = null!, _jib = null!, _hook = null!;

    private void Alongshore()
    {
        var scene = AtSundown(Quay);
        scene.AddChild(_harbour);
        _slanting.LookAtFromPosition(new Vector3(-.75f, .8f, -.9f), Vector3.Zero);
        scene.AddChild(_slanting);
        var quay = Stand(scene, "film_quay", Vector3.Zero, turn: 0);
        (_jib, _hook) = (quay.GetNode<Node3D>("crane_jib"), quay.GetNode<Node3D>("crane_jib/crane_hook"));
        for (var number = 0; number < _ropes.Length; number++)
        {
            var whole = quay.GetNode<Node3D>($"rope_{number + 1}");
            _ropes[number] = (whole, quay.GetNode<Node3D>($"rope_{number + 1}_torn"), whole.Basis);
        }
        _leaving = Stand(scene, "film_tanker", Berth, Mathf.Pi);
        // The ships of the other scenes are copies of this one as it came.
        _ship = (Node3D)_leaving.Duplicate();
    }

    private void CastOff(float since)
    {
        _harbour.Show(since, Camera.Position);
        _slanting.Visible = since > Above - Leaves;
        const float moves = 1.6f, pull = .22f;
        var gone = Math.Max(0, since - moves);
        var slid = new Vector3(-.02f * gone * gone, 0, -pull * gone * gone);
        _leaving.Position = Berth + slid;
        for (var number = 0; number < _ropes.Length; number++)
        {
            var (whole, torn, taut) = _ropes[number];
            var left = Moorings[number].Tears - since;
            (whole.Visible, torn.Visible) = (left > 0, left <= 0);
            // A rope stretches after her and hums before it tears, and its end whips when it has torn.
            if (left > 0) whole.Basis = Stretched(taut, taut.X * Moorings[number].Reach, slid) * new Basis(Vector3.Back, .006f * Mathf.Sin(since * 60) * Mathf.Clamp(2 - left, 0, 1));
            else torn.Rotation = new(0, 0, 1.1f * MathF.Exp(left * 2.6f) * Mathf.Cos(left * 9));
        }
        // One crane still turns in the wind, and its hook swings after it.
        _jib.Rotation = new(0, -.18f - .022f * since, 0);
        _hook.Rotation = new(.05f * Mathf.Sin(since * .9f), 0, .04f * Mathf.Sin(since * .7f));
    }

    /// <summary>A rope whose far end has been drawn on by <paramref name="slid"/>.</summary>
    private static Basis Stretched(Basis taut, Vector3 reach, Vector3 slid)
    {
        var now = reach + slid;
        return new Basis(new Quaternion(reach.Normalized(), now.Normalized())) * taut.ScaledLocal(new(now.Length() / reach.Length(), 1, 1));
    }
}
