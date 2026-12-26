using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

public partial class NativePlayerBodyAudit
{
    private async Task InspectFit(RuntimeNativePlayerActor body, bool female, string destination)
    {
        var lights = new Node3D();
        AddChild(lights);
        try
        {
            lights.AddChild(new WorldEnvironment
            {
                Environment = new Godot.Environment
                {
                    BackgroundMode = Godot.Environment.BGMode.Color,
                    BackgroundColor = new Color(.24f, .27f, .29f),
                    AmbientLightSource = Godot.Environment.AmbientSource.Color,
                    AmbientLightColor = Colors.White,
                    AmbientLightEnergy = .47f
                }
            });
            lights.AddChild(new DirectionalLight3D { RotationDegrees = new(-31, 154, 0), LightEnergy = 1.23f, ShadowEnabled = true });
            lights.AddChild(new DirectionalLight3D { RotationDegrees = new(-8, -17, 0), LightEnergy = .64f });
            var camera = new Camera3D { Fov = 34, Current = true };
            lights.AddChild(camera);
            body.SetViewPolicy(true, true);
            var poses = new[] { new Vector3(.56f, 1.06f, -3.81f), new(2.84f, 1.76f, -2.49f), new(-.53f, 3.29f, 3.02f) };
            for (int i = 0; i < poses.Length; ++i)
            {
                camera.LookAtFromPosition(poses[i], new(0, .957f, 0));
                if (i > 0)
                    for (int frame = 0; frame < 21; frame++)
                        body.Advance(1.0 / 90, Vector3.Forward * 1.6f, true, false);
                for (int frame = 0; frame < 6; frame++)
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var image = GetViewport().GetTexture().GetImage();
                if (image.SavePng(Path.Combine(destination, $"fit-{(female ? 1 : 0)}-{i}.png")) != Error.Ok)
                    throw new IOException("Could not export inspection still.");
            }
        }
        finally
        {
            RemoveChild(lights);
            lights.Free();
        }
    }

    private async Task CheckGrowth(string root, string campaign)
    {
        RuntimeLiveContentSource.Configure(root, campaign, activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root),
            includeImplicitPlugins: false);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var key = records.RuntimeFormKey(7);
        var baseAppearance = FalloutNpcAppearanceResolver.Resolve(records, key, equippedArmor: []);
        foreach (var female in new[] { false, true })
        {
            var player = new FalloutActorAppearanceState(female, baseAppearance.Race, baseAppearance.Hair, baseAppearance.Eyes,
                baseAppearance.FaceGen, baseAppearance.HairColorBytes);
            var visual = FalloutPlayerAge.Toddler(records, player);
            var appearance = FalloutNpcAppearanceResolver.Resolve(records, key, equippedArmor: [], appearanceState: visual);
            if (player.Race != baseAppearance.Race || !FalloutRaceProperties.IsChild(records.GetEffective(appearance.Race)) ||
                !appearance.CanConstruct || appearance.EquippedArmor.Count != 0)
                throw new InvalidDataException("Toddler selection modified gameplay or is missing a child variant.");
            GD.Print($"OPENNV_GROWTH sex={female} creature={appearance.Race} scale={appearance.Height} " +
                $"models={string.Join(' ', appearance.Models.Select(p => p.Role + '=' + Path.GetFileName(p.ModelPath)))}");
            var body = new RuntimeNativePlayerActor(records, content, appearance, null, false, .0142875f, new Color(.29f, .29f, .29f), toddler: true);
            try
            {
                AddChild(body);
                body.ConfigureBodyContacts(2);
                body.Advance(.1, Vector3.Zero, true, false);
                if (body.Error is not null) throw new InvalidDataException(body.Error);
                var rig = body.Skeleton.Node;
                var garment = body.PlaySuit?.Garment ?? throw new InvalidDataException("No fitted garment.");
                if (garment.Skin.GetBindCount() != 16 || garment.Mesh.GetSurfaceCount() != 7 || body.BodyContacts.Count == 0)
                    throw new InvalidDataException("Incomplete play suit or body contacts.");
                var skin = garment.Skin;
                for (var i = 0; i < skin.GetBindCount(); i++)
                    if (skin.GetBindBone(i) < 0 || !skin.GetBindPose(i).IsFinite())
                        throw new InvalidDataException("Invalid play suit binding.");
                Vector3 Point(string name) => rig.GetBoneGlobalPose(body.Skeleton.BoneIndex("Bip01 " + name)).Origin;
                var fit = Point("Head").Y - Point("Pelvis").Y;
                if (fit is < .70f or > .93f || Point("Pelvis").Y > .8f)
                    throw new InvalidDataException("Age-specific proportions did not reach the live contact rig.");
                var destination = OS.GetEnvironment("OPENNV_GROWTH_STILLS");
                if (destination.Length > 0) await InspectFit(body, female, destination);
                int leftStance = 0, rightStance = 0;
                float highest = 0;
                foreach (var direction in new[] { Vector3.Forward, Vector3.Back, Vector3.Left, Vector3.Right })
                    for (int frame = 0; frame < 90; frame++)
                    {
                        body.Advance(1.0 / 90, direction * 1.6f, true, false);
                        var left = Point("L Foot");
                        var right = Point("R Foot");
                        if (body.Error is not null || !left.IsFinite() || !right.IsFinite() ||
                            Math.Min(left.Y, right.Y) is < .098f or > .115f)
                            throw new InvalidDataException($"Lost stance: {left.Y}, {right.Y}, {body.Error}");
                        if (left.Y < .106f) leftStance++;
                        if (right.Y < .106f) rightStance++;
                        highest = Math.Max(highest, Math.Max(left.Y, right.Y));
                    }
                if (highest < .19f || Math.Min(leftStance, rightStance) < 120)
                    throw new InvalidDataException("Incomplete walking cycles.");
                GD.Print($"OPENNV_FIT live=true hipToHead={fit:F3} left={leftStance} right={rightStance} highest={highest:F3} samples=360");
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            }
            finally
            {
                RemoveChild(body);
                body.Free();
            }
        }
        GD.Print($"OPENNV_GROWTH_PASS game={campaign}");
    }
}
