using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The quay she has lain at for eighty years. Her ropes tear one after the other, and she slides out past the cranes.</summary>
internal sealed partial class ClassicTankerFilm
{
    /// <summary>Where she lies, with her bow to the harbour's mouth.</summary>
    private static readonly Vector3 Berth = new(-14.4f, 0, 0);
    /// <summary>How high the quay lies over the water.</summary>
    private const float Paving = 4.5f;
    /// <summary>The ropes that hold her: how far each reaches to her rail, and when it tears.</summary>
    private static readonly (float Reach, float Tears)[] Moorings = [(12.5f, 2.1f), (25, 3.0f), (7.9f, 4.6f), (19.1f, 5.2f)];

    private readonly ClassicFilmSea _harbour = new(swell: .12f, new Color("16211f"));
    /// <summary>The evening sun is too low to reach the deck between ship and cranes. The picture from above has a hard, pale light of its own instead.</summary>
    private readonly DirectionalLight3D _slanting = new() { LightColor = new("fff0cf"), LightEnergy = 3.6f, ShadowEnabled = true, DirectionalShadowMaxDistance = 160 };
    private static readonly Color Warm = new("c58a52"), Cold = new("6d7f9e"), Overcast = new("8898b4");
    private Godot.Environment _air = null!;
    private DirectionalLight3D _setting = null!;
    private readonly (Node3D Whole, Node3D Torn, Basis Taut)[] _ropes = new (Node3D, Node3D, Basis)[Moorings.Length];
    private Node3D _leaving = null!, _jib = null!, _hook = null!;

    private void Alongshore()
    {
        (var scene, _air, _setting) = AtSundown(Quay, new Vector3(.035f, .05f, -1).Normalized());
        _air.AmbientLightSource = Godot.Environment.AmbientSource.Color;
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
        // Barrels left standing where the camera passes: one close against the light, the others along her side.
        Stand(scene, "drum_yellow", new(11.0f, Paving, -25.25f), turn: 1.7f);
        foreach (var (at, turn) in new[] { (new Vector3(9.6f, Paving, -23.6f), .2f), (new Vector3(1.4f, Paving, -33.8f), .7f), (new Vector3(2.1f, Paving, -34.5f), 2.4f), (new Vector3(3.9f, Paving, -35.2f), 1.7f) })
            Stand(scene, "drum_open", at, turn);
        scene.AddChild(new OmniLight3D { Position = new(12.4f, 6.7f, -24), OmniRange = 7, LightColor = new("ffdc8a"), LightEnergy = 7 });
        // The ships of the other scenes are copies of this one as it came.
        _ship = (Node3D)_leaving.Duplicate();
    }

    private void CastOff(float since)
    {
        _harbour.Show(since, Camera.Position);
        var fromAbove = since >= Above - Leaves;
        (_slanting.Visible, _setting.Visible) = (fromAbove, !fromAbove);
        (_air.AmbientLightColor, _air.AmbientLightEnergy, _air.TonemapExposure) = fromAbove ? (Cold, .20f, .8f) : since < Along - Leaves ? (Overcast, .75f, .8f) : (Warm, .16f, .62f);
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
