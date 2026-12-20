using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

// Geometry and light are isolated from the campaign. A resting control deck
// reuses its last frame, while the dials and text remain live canvas controls.
internal sealed partial class NativeTacticalHardware : SubViewport
{
    private readonly Dictionary<TacticalAction, MeshInstance3D> _keys = [];
    private readonly Shader _finish = new() { Code = Surface };
    private TacticalAction? _focus, _down;
    private bool _painted;
    private TacticalAction? _held;
    private ulong _contactUntil;
    internal NativeTacticalHardware(bool amber)
    {
        Name = "MechanicalDeck";
        OwnWorld3D = true;
        TransparentBg = true;
        HandleInputLocally = false;
        GuiDisableInput = true;
        Size = new(1920, 300);
        Msaa3D = Msaa.Msaa2X;
        RenderTargetUpdateMode = UpdateMode.Disabled;
        var geometry = GD.Load<PackedScene>($"res://assets/interface/{(amber ? "mojave" : "capital")}.glb").Instantiate<Node3D>();
        AddChild(geometry);
        var finishes = new Dictionary<Material, Material>();
        foreach (var mesh in geometry.FindChildren("*", "MeshInstance3D", true, false).Cast<MeshInstance3D>())
        {
            if (Enum.TryParse<TacticalAction>(mesh.Name.ToString(), out var key))
                _keys.Add(key, mesh);
            for (var i = 0; i < mesh.Mesh.GetSurfaceCount(); ++i)
            {
                if (mesh.Mesh.SurfaceGetMaterial(i) is not StandardMaterial3D original) continue;
                if (!finishes.TryGetValue(original, out var painted))
                {
                    var material = new ShaderMaterial { Shader = _finish };
                    material.SetShaderParameter("paint", original.AlbedoColor);
                    material.SetShaderParameter("matte", original.Roughness);
                    material.SetShaderParameter("metal", original.Metallic);
                    material.SetShaderParameter("glass", original.ResourceName.Contains("glass", StringComparison.OrdinalIgnoreCase));
                    finishes.Add(original, painted = material);
                }
                mesh.SetSurfaceOverrideMaterial(i, painted);
            }
        }
        foreach (var key in Enum.GetValues<TacticalAction>())
            if (!_keys.ContainsKey(key)) throw new InvalidDataException($"Deck is missing the {key} switch.");
        AddChild(new WorldEnvironment
        {
            Environment = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = Colors.Transparent,
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightColor = new Color(.76f, .80f, .85f),
                AmbientLightEnergy = .22f,
            }
        });
        AddChild(new DirectionalLight3D
        {
            Transform = Transform3D.Identity.LookingAt(new(.53f, -.76f, .86f), Vector3.Up),
            LightColor = new Color(1, .94f, .84f),
            LightEnergy = 1.29f,
            ShadowEnabled = true,
            ShadowBias = .02f,
            ShadowNormalBias = .85f,
            ShadowBlur = .65f,
            DirectionalShadowMode = DirectionalLight3D.ShadowMode.Orthogonal,
            DirectionalShadowMaxDistance = 8
        });
        AddChild(new DirectionalLight3D
        {
            RotationDegrees = new(-23, 26, 0),
            LightColor = new Color(.72f, .83f, 1),
            LightEnergy = .23f
        });
        AddChild(new Camera3D
        {
            Position = new(6.4f, 4, 1),
            RotationDegrees = new(-90, 0, 0),
            Projection = Camera3D.ProjectionType.Orthogonal,
            Size = 2,
            KeepAspect = Camera3D.KeepAspectEnum.Height,
            Near = .05f,
            Far = 6,
            Current = true
        });
    }

    internal void Press(TacticalAction? focus, TacticalAction? down)
    {
        if (_painted && _focus == focus && _down == down) return;
        _focus = focus;
        _down = down;
        _painted = true;
        if (down is not null)
        {
            _held = down;
            _contactUntil = Time.GetTicksMsec() + 88;
        }
        SetProcess(true);
        Travel(1.0 / 120);
    }

    public override void _Ready() => SetProcess(false);
    public override void _Process(double delta) => Travel(delta);
    private void Travel(double delta)
    {
        if (_down is null && Time.GetTicksMsec() >= _contactUntil) _held = null;
        bool moving = false;
        foreach (var (id, model) in _keys)
        {
            var goal = id == _held ? -.061f : id == _focus ? .012f : 0;
            float position = Mathf.MoveToward(model.Position.Y, goal, (float)delta * (id == _held ? 2.6f : .98f));
            moving |= position != goal;
            model.Position = Vector3.Up * position;
        }
        RenderTargetUpdateMode = UpdateMode.Once;
        SetProcess(moving || _held != _down);
    }

    private const string Surface = """
        shader_type spatial;
        uniform vec4 paint : source_color;
        uniform float matte;
        uniform float metal;
        uniform bool glass;
        varying vec3 part;
        varying vec3 n;
        float speck(vec2 p) {
            vec3 a = fract(p.xyx * vec3(.1031,.1030,.0973));
            a += dot(a,a.yzx + 33.33);
            return fract((a.x+a.y)*a.z);
        }
        float stain(vec2 p) {
            vec2 i = floor(p), f = smoothstep(vec2(0.),vec2(1.),fract(p));
            return mix(mix(speck(i),speck(i+vec2(1,0)),f.x),
                mix(speck(i+vec2(0,1)),speck(i+1.),f.x),f.y);
        }
        void vertex() {
            part = VERTEX;
            n = NORMAL;
        }
        void fragment() {
            vec2 p = part.xz;
            float rubbed = clamp(1. - abs(n.y), 0., 1.);
            float patina = stain(p * 4.) * .48 + stain(p * 19.) * .34 + stain(p * 66.) * .18;
            float grain = speck(floor(p * 134.));
            float scratches = smoothstep(.8,.96,stain(p * vec2(8.,140.) + n.xz));
            vec3 base = paint.rgb;
            float r = matte;
            if (!glass) {
                base *= .22 + .92 * patina + .42 * grain;
                base = mix(base,vec3(.052,.025,.012),smoothstep(.69,.9,patina) * .58);
                base += (scratches * .035 + .08 * rubbed * grain) * metal;
                r += .19*(grain - .4) - rubbed*.18;
            } else {
                vec2 q = (p - vec2(2.14,1.0)) / vec2(1.8,.62);
                base *= 1.55 - .7 * dot(q,q);
                base += .015 * vec3(.72,.86,.75) * (1. - smoothstep(.1,.62,length(q - vec2(-.4,.55))));
                r = .9;
            }
            ALBEDO = max(vec3(.0),base);
            ROUGHNESS = clamp(r,.18,.95);
            SPECULAR = glass ? .07 : (.30 + metal * .32);
            METALLIC = metal * .62;
        }
        """;
}
